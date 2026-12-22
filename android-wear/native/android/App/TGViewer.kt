// 4.0 phase 3a: the photo and video viewer, as presentGallery() in media_gallery.js (and
// native/ios/App/TGViewer.swift): the pictures and videos of a chat (or of its shared media) one per
// page, from the one tapped. Swipe or ‹ › for the others (older pages load at the start), pinch or
// double tap to zoom, a tap hides the bars, drag down to close; videos play in place. Save and share
// fetch the file through the downloads.
package org.tgas.nativeui

import android.content.Context
import android.graphics.SurfaceTexture
import android.media.MediaPlayer
import android.net.Uri
import android.os.Handler
import android.os.HandlerThread
import android.os.Looper
import android.util.LruCache
import android.view.Gravity
import android.view.MotionEvent
import android.view.Surface
import android.view.TextureView
import android.widget.FrameLayout
import android.widget.MediaController
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.core.animate
import androidx.compose.animation.core.Spring
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.spring
import androidx.compose.animation.core.tween
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.Orientation
import androidx.compose.foundation.gestures.awaitEachGesture
import androidx.compose.foundation.gestures.awaitFirstDown
import androidx.compose.foundation.gestures.calculateCentroid
import androidx.compose.foundation.gestures.calculatePan
import androidx.compose.foundation.gestures.calculateZoom
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.gestures.draggable
import androidx.compose.foundation.gestures.rememberDraggableState
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.defaultMinSize
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.pager.HorizontalPager
import androidx.compose.foundation.pager.rememberPagerState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.KeyboardArrowLeft
import androidx.compose.material.icons.automirrored.filled.KeyboardArrowRight
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.Edit
import androidx.compose.material.icons.filled.Share
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.Icon
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.TextButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.derivedStateOf
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.key
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableLongStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.produceState
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.runtime.snapshotFlow
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.clipToBounds
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.asAndroidBitmap
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.input.pointer.positionChanged
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import androidx.compose.ui.window.DialogWindowProvider
import androidx.core.view.WindowCompat
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import androidx.lifecycle.findViewTreeLifecycleOwner
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.CoroutineStart
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.launch
import kotlinx.coroutines.withTimeoutOrNull
import org.json.JSONObject
import kotlin.math.abs
import kotlin.math.max
import kotlin.math.min

/** What conversation to show for a message picked from the shared-media grid. */
internal data class TGGalleryTarget(
    val peer: Long,
    val chat: TGChat,
    val id: Long,
    val topic: TGForumTopic? = null,
    val post: Long? = null,
) {
    val classicRoute: TGRoute get() = when {
        post != null -> TGRoute.Comments(chat, post)
        topic != null -> TGRoute.Topic(chat, topic)
        else -> TGRoute.Chat(chat)
    }
    val modernRoute: TGModernRoute get() = when {
        post != null -> TGModernRoute.Comments(chat, post)
        topic != null -> TGModernRoute.Topic(chat, topic)
        else -> TGModernRoute.Chat(chat)
    }

    suspend fun reveal(store: TGStore, revision: Int) {
        jumpFromGallery(store, revision, peer, chat.id, topic?.id, post, id)
    }
}

internal val LocalTGGalleryNavigation = staticCompositionLocalOf<((TGGalleryTarget) -> Unit)?> { null }

private suspend fun galleryTarget(store: TGStore, request: TGViewerRequest, message: TGMessage, account: String): TGGalleryTarget {
    val peer = request.peer
    val chat = store.chats.state.value.chat(peer) ?: TGChat(peer, request.title)
    var topic = message.topicId
    if (topic == null && (store.forums.state.value.isForum(chat) || chat.kind.isEmpty() ||
                        (chat.kind == "group" && (message.threadRoot != null || message.forwarded != null)))) {
        if (store.state.value.connection == "offline") {
            throw TGClientError.Core(store.t("Connect to go to the message."))
        }
        val origin = store.client.api.galleryOrigin(peer, message.id, account) as JSONObject
        val source = origin.optLong("source")
        val post = origin.optLong("post")
        if (source != 0L && post != 0L) {
            val channel = store.chats.state.value.chat(source)
                ?: TGChat(source, origin.optString("source_name").ifEmpty { "$source" }, kind = "channel")
            return TGGalleryTarget(peer, channel, message.id, post = post)
        }
        topic = origin.optLong("topic").takeIf { it != 0L }
    }
    return TGGalleryTarget(peer, chat, message.id, topic = topic?.let { TGForumTopic(it, "") })
}

internal suspend fun jumpFromGallery(store: TGStore, revision: Int, peer: Long, source: Long,
                                     topic: Long?, post: Long?, id: Long) {
    val result = withTimeoutOrNull(20_000) {
        combine(store.state, store.conversation.state) { shell, chat -> shell to chat }.first { (shell, chat) ->
            shell.revision != revision || (chat.peer == peer && !chat.loading && chat.topic?.id == topic &&
                if (post == null) chat.discussion == null else chat.discussion?.let { it.source == source && it.post == post } == true)
        }
    }
    if (store.state.value.revision != revision) return
    if (result == null) store.showToast(store.t("This message is no longer available in this chat."))
    else store.conversation.jump(id)
}

/** What the viewer opens: the photos and videos a chat or a shared media list knows, at one of them. */
class TGViewerRequest(
    val peer: Long,
    /** Shown while a picture has no sender (the chat's name). */
    val title: String,
    val selected: TGMessage,
    /** Everything known now; only photos, videos and GIFs are kept. */
    val items: () -> List<TGMessage>,
    /** Loads the page before the oldest; false when there is nothing more. */
    val more: (suspend () -> Boolean)? = null,
    val profilePhotos: TGProfileGallery? = null,
    /** 4.3: answers the picture shown (one photo of an album, say), as Telegram's viewer does; null where one cannot write. */
    val reply: ((TGMessage) -> Unit)? = null,
)

/** A picture or a video the viewer can show (stickers and round videos stay in the chat). */
val TGMessage.viewable: Boolean get() = visual && (kind == "image" || kind == "video" || kind == "gif")

/** Reuse full pictures when paging back. Count decoded bytes and let them go with the viewer.
 *  5.1: 24 MiB with photos decoded up to 2048 px held about one picture, so paging back flashed the thumbnail
 *  and a spinner. Pictures are now decoded at the screen's size and the cache is an eighth of the app's heap. */
private class TGViewerPictures : LruCache<String, ImageBitmap>(
    (Runtime.getRuntime().maxMemory() / 8).coerceIn(24L * 1024 * 1024, 128L * 1024 * 1024).toInt()) {
    override fun sizeOf(key: String, value: ImageBitmap) = value.asAndroidBitmap().allocationByteCount
}

/** 5.1: what the viewer needs of the shell. Collecting all of it recomposed every page on any change (a toast,
 *  the connection, a chat's unread count). */
private data class TGViewerShell(val revision: Int, val account: String?, val inlineMedia: Boolean, val locked: Boolean)

@Composable
private fun viewerThumb(url: String): ImageBitmap? = key(url) {
    produceState(mediaCache.get(url), url) {
        if (value == null) value = fetchImage(url)?.also { mediaCache.put(url, it) }
    }.value
}

@Composable
fun TGViewer(store: TGStore, request: TGViewerRequest, modern: Boolean, jumpInChat: ((Long) -> Unit)? = null,
             close: () -> Unit) {
    val restricted = request.selected.protected || store.chats.state.value.chat(request.peer)?.protected == true ||
        request.items().any { it.protected }
    var leaving by remember(request) { mutableStateOf(false) }
    val startLeaving = {
        val started = !leaving
        leaving = true
        started
    }
    Dialog(
        onDismissRequest = { startLeaving() },
        properties = DialogProperties(usePlatformDefaultWidth = false, decorFitsSystemWindows = false, dismissOnClickOutside = false,
            securePolicy = if (restricted) androidx.compose.ui.window.SecureFlagPolicy.SecureOn else androidx.compose.ui.window.SecureFlagPolicy.Inherit),
    ) {
        // The viewer draws its own black under the system bars, with light icons over it.
        val view = LocalView.current
        LaunchedEffect(view) {
            (view.parent as? DialogWindowProvider)?.window?.let { window ->
                window.setDimAmount(0f)
                WindowCompat.getInsetsController(window, view).apply {
                    isAppearanceLightStatusBars = false
                    isAppearanceLightNavigationBars = false
                }
            }
        }
        TGViewerContent(store, request, modern, leaving, startLeaving, jumpInChat, close)
    }
}

@Composable
private fun TGViewerContent(store: TGStore, request: TGViewerRequest, modern: Boolean, leaving: Boolean, leave: () -> Boolean,
                            jumpInChat: ((Long) -> Unit)?, close: () -> Unit) {
    val theme = LocalTGTheme.current
    val density = LocalDensity.current
    val scope = rememberCoroutineScope()
    val shell by remember(store) {
        store.state.map { TGViewerShell(it.revision, it.account, it.inlineMedia, it.locked) }.distinctUntilChanged()
    }.collectAsState(store.state.value.let { TGViewerShell(it.revision, it.account, it.inlineMedia, it.locked) })
    val revision = remember(request) { shell.revision }
    val mediaClient = remember(request, store.client) { shell.account?.let(store.client::forAccount) ?: store.client }
    val navigate = LocalTGGalleryNavigation.current
    fun gather(known: List<TGMessage>): List<TGMessage> {
        if (request.profilePhotos != null) return request.items()
        val all = known.associateByTo(LinkedHashMap()) { it.id }
        all.putIfAbsent(request.selected.id, request.selected)
        request.items().forEach { if (it.viewable) all[it.id] = it }
        return all.values.sortedBy { it.id }
    }
    var entries by remember { mutableStateOf(gather(emptyList())) }
    var current by remember { mutableLongStateOf(request.selected.id) }
    var chrome by remember { mutableStateOf(true) }
    var zoomed by remember { mutableStateOf(false) }
    var drag by remember { mutableFloatStateOf(0f) }
    /** The speed the finger let go at, so closing carries on from it. */
    var release by remember { mutableFloatStateOf(0f) }
    var shown by remember { mutableStateOf(false) }
    var loading by remember { mutableStateOf(false) }
    var exhausted by remember { mutableStateOf(false) }
    var saving by remember { mutableStateOf(false) }
    /** 4.0.2: the photo open in the editor, to send again edited. */
    var editing by remember { mutableStateOf<TGMessage?>(null) }
    // 4.0.2: one's own photo asks first whether the edit replaces it in its message or goes as a new one.
    var asking by remember { mutableStateOf(false) }
    var replacing by remember { mutableStateOf(false) }
    var resolving by remember { mutableStateOf<Job?>(null) }
    var jumpNotice by remember { mutableStateOf<String?>(null) }
    var afterClose by remember { mutableStateOf<(() -> Unit)?>(null) }
    // One video stream for this viewer (the core keeps reading ahead for it).
    val stream = remember { java.util.UUID.randomUUID().toString() }
    val pictures = remember(request) { TGViewerPictures() }
    val index = remember(entries, current) { entries.indexOfFirst { it.id == current }.takeIf { it >= 0 } }
    val pager = rememberPagerState(index ?: 0) { entries.size }
    val item = index?.let { entries[it] }
    val appear by animateFloatAsState(if (shown && !leaving) 1f else 0f, tween(if (theme.reduceMotion) 0 else 200), label = "viewer")
    val travel = with(density) { 400.dp.toPx() }
    val dragging by remember { derivedStateOf { drag != 0f } }

    fun media(message: TGMessage, thumb: Boolean): String {
        request.profilePhotos?.let { return it.url(message.id, thumb) }
        val query = mutableMapOf("peer" to request.peer.toString(), "id" to message.id.toString(), "thumb" to if (thumb) "1" else "0")
        // 4.0.2: a photo replaced in its message is another picture, not the one kept under the old address.
        message.editedAt?.let { query["v"] = it.toString() }
        if (!thumb) {
            query["quality"] = "display"
            if (message.kind == "video" || message.kind == "gif") query["stream"] = stream
        }
        return mediaClient.resource("/media", query)
    }

    fun prefetch() {
        val more = request.more ?: return
        if (loading || exhausted) return
        loading = true
        scope.launch {
            // 5.1: a page that failed to load (or a cancelled one) left the viewer «loading» for good, and an error
            // thrown here would have closed the app; it can be asked for again from the first picture.
            try {
                val found = more()
                entries = gather(entries)
                if (!found) exhausted = true
            } catch (error: CancellationException) {
                throw error
            } catch (_: Exception) {
            } finally {
                loading = false
            }
        }
    }

    fun go(step: Int) {
        val at = index ?: return
        val target = at + step
        if (target in entries.indices) scope.launch {
            if (theme.reduceMotion) pager.scrollToPage(target) else pager.animateScrollToPage(target)
        } else if (if (request.profilePhotos == null) step < 0 else step > 0) prefetch()
    }

    fun export(action: String) {
        val message = item ?: return
        scope.launch {
            if (request.profilePhotos != null) request.profilePhotos.export(message.id, action)
            else store.downloads.start(request.peer, message, action, panel = false)
        }
    }

    fun reveal() {
        val message = item ?: return
        val account = shell.account ?: return
        if (leaving || resolving != null || shell.revision != revision) return
        jumpNotice = null
        if (jumpInChat != null) {
            if (leave()) afterClose = { jumpInChat(message.id) }
        } else if (navigate != null) {
            val lookup = scope.launch(start = CoroutineStart.LAZY) {
                try {
                    val target = galleryTarget(store, request, message, account)
                    if (store.state.value.revision != revision || entries.getOrNull(pager.currentPage)?.id != message.id) return@launch
                    if (leave()) {
                        afterClose = {
                            navigate(target)
                            store.launch { target.reveal(store, revision) }
                        }
                    }
                } catch (error: CancellationException) {
                    throw error
                } catch (error: Exception) {
                    if (store.state.value.revision == revision) {
                        jumpNotice = (error as? TGClientError.Core)?.message?.takeIf { it.isNotBlank() } ?: store.t("Media unavailable.")
                    }
                } finally {
                    if (resolving === coroutineContext[Job]) resolving = null
                }
            }
            resolving = lookup
            lookup.start()
        }
    }

    editing?.let { photo ->
        // The edited photo waits over the chat's composer, for a caption and «Send», or replaces the photo in its
        // own message; the viewer steps aside.
        val query = mutableMapOf("peer" to request.peer.toString(), "id" to photo.id.toString(), "thumb" to "0")
        photo.editedAt?.let { query["v"] = it.toString() }
        val original = mediaClient.resource("/media", query)
        val replace = replacing
        TGPhotoEditor(store, original, close = { editing = null }) { file ->
            if (store.conversation.state.value.peer != request.peer) return@TGPhotoEditor false
            val done = if (replace) store.conversation.replaceMedia(photo, file) else store.conversation.attachFile(file, "photo.png")
            if (!done) return@TGPhotoEditor false
            editing = null
            leave()
            true
        }
    }

    LaunchedEffect(Unit) { shown = true }
    LaunchedEffect(shell.revision) { if (shell.revision != revision) leave() }
    // 5.1: a call that starts ringing is drawn under this window, so it could not be seen or answered: the viewer
    // steps aside for it.
    val calling by remember(store) { store.calls.state.map { it.call != null }.distinctUntilChanged() }
        .collectAsState(store.calls.state.value.call != null)
    val callingAtOpen = remember(request) { calling }
    LaunchedEffect(calling) { if (calling && !callingAtOpen) leave() }
    LaunchedEffect(leaving) {
        if (!leaving) return@LaunchedEffect
        resolving?.cancel()
        // 5.1: a thrown picture keeps the speed it was let go at (a spring started from it) instead of a fixed tween.
        if (drag != 0f) animate(drag, if (drag > 0) travel * 1.5f else -travel * 1.5f, release,
            if (theme.reduceMotion) tween(0) else spring(stiffness = Spring.StiffnessMedium, visibilityThreshold = 4f)) { value, _ -> drag = value }
        else delay(if (theme.reduceMotion) 0 else 180)
        close()
        if (store.state.value.revision == revision) afterClose?.invoke()
    }
    LaunchedEffect(pager) {
        snapshotFlow { pager.currentPage }.collect { page ->
            entries.getOrNull(page)?.let {
                if (it.id != current) {
                    resolving?.cancel()
                    resolving = null
                    jumpNotice = null
                    current = it.id
                    zoomed = false
                }
            }
            if (page == (if (request.profilePhotos == null) 0 else entries.lastIndex)) prefetch()
        }
    }
    // Older pages arrive before the current one: stay on the same picture.
    LaunchedEffect(entries.size) {
        val at = entries.indexOfFirst { it.id == current }
        if (at >= 0 && at != pager.currentPage) pager.scrollToPage(at)
    }

    // Keep frame-by-frame drag and fade updates in drawing. Only the gesture boundaries change the UI.
    Box(Modifier.fillMaxSize().drawBehind {
        drawRect(Color.Black, alpha = appear * (1f - min(1f, abs(drag) / travel)))
    }) {
        HorizontalPager(
            pager,
            Modifier.fillMaxSize()
                .graphicsLayer {
                    val fall = min(1f, abs(drag) / travel)
                    translationY = drag
                    scaleX = 1f - fall * 0.15f
                    scaleY = 1f - fall * 0.15f
                    alpha = appear
                }
                .draggable(
                    rememberDraggableState { delta -> drag += delta },
                    Orientation.Vertical,
                    enabled = !zoomed,
                    onDragStopped = { velocity ->
                        // 5.1: back to rest from the release velocity, so the picture does not stop dead first; a fling
                        // towards the edge closes even when short, one back towards the middle does not.
                        release = velocity
                        val toward = velocity == 0f || (velocity > 0) == (drag > 0)
                        if (abs(drag) > with(density) { 140.dp.toPx() } * theme.presentation.swipeScale && toward || abs(velocity) > 2400f && toward) leave()
                        else animate(drag, 0f, velocity, theme.spring()) { value, _ -> drag = value }
                    },
                ),
            key = { entries[it].id },
            userScrollEnabled = !zoomed && !dragging,
            beyondViewportPageCount = 1,
        ) { page ->
            val message = entries[page]
            val active = message.id == current
            if (message.kind == "video" || message.kind == "gif") {
                TGViewerVideo(store, media(message, false), if (shell.inlineMedia) media(message, true) else null, active,
                    loop = message.kind == "gif",
                    external = if (message.protected || store.chats.state.value.chat(request.peer)?.protected == true || request.profilePhotos != null) null else { { export("file") } },
                    toggle = { chrome = !chrome })
            } else {
                val full = media(message, false)
                key(full) {
                    TGViewerPhoto(store, if (shell.inlineMedia) media(message, true) else null, full, active, pictures,
                        onZoom = { if (active) zoomed = it }, toggle = { chrome = !chrome })
                }
            }
        }
        AnimatedVisibility(chrome && !dragging, Modifier.fillMaxSize(),
            enter = fadeIn(tween(if (theme.reduceMotion) 0 else 150)),
            exit = fadeOut(tween(if (theme.reduceMotion) 0 else 120))) {
            Column(Modifier.fillMaxSize()) {
                // the bar
                val sub = listOfNotNull(item?.time?.takeIf { it.isNotEmpty() },
                    if (entries.size > 1) "${(index ?: 0) + 1} / ${entries.size}" else null).joinToString(" · ")
                val canExport = item?.protected == false && store.chats.state.value.chat(request.peer)?.protected != true
                Row(
                    Modifier.fillMaxWidth()
                        .background(Brush.verticalGradient(listOf(Color.Black.copy(alpha = 0.7f), Color.Transparent)))
                        .statusBarsPadding().padding(horizontal = 8.dp, vertical = 6.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(if (modern) 10.dp else 2.dp),
                ) {
                    TGViewerControl("×", Icons.Filled.Close, store.t("Close"), modern, onClick = { leave() })
                    Column(Modifier.weight(1f).semantics(mergeDescendants = true) {}) {
                        Text(item?.sender?.ifEmpty { null } ?: request.title, color = Color.White, maxLines = 1,
                            overflow = TextOverflow.Ellipsis, style = theme.small(if (modern) 1.05f else 1f, Color.White, bold = true))
                        if (sub.isNotEmpty()) Text(sub, style = theme.small(0.8f, Color.White.copy(alpha = 0.75f)), maxLines = 1)
                    }
                    if (entries.size > 1 || (request.more != null && !exhausted)) {
                        TGViewerControl("‹", Icons.AutoMirrored.Filled.KeyboardArrowLeft, store.t("Previous page"), modern,
                            enabled = (index ?: 0) > 0 || (request.profilePhotos == null && request.more != null && !exhausted)) { go(-1) }
                        TGViewerControl("›", Icons.AutoMirrored.Filled.KeyboardArrowRight, store.t("Next page"), modern,
                            enabled = (index ?: 0) < entries.size - 1 || (request.profilePhotos != null && request.more != null && !exhausted)) { go(1) }
                    }
                    // 4.0.2: a photo of the chat that is open, which may be kept, can be edited and sent again (as Telegram).
                    // 5.1: only whether that chat is open and takes a file, not every change of the conversation.
                    val editable by remember(request.peer) {
                        store.conversation.state.map { it.peer == request.peer && it.attachmentRoom > 0 }.distinctUntilChanged()
                    }.collectAsState(store.conversation.state.value.let { it.peer == request.peer && it.attachmentRoom > 0 })
                    item?.takeIf { it.kind == "image" && !it.protected && request.profilePhotos == null &&
                        editable && !shell.locked }?.let { photo ->
                        // One's own photo, outside a secret chat, can also take the edit in its own message (Telegram).
                        val own = photo.canReplacePhoto &&
                            store.chats.state.value.chat(request.peer)?.kind != "secret"
                        Box {
                            TGViewerControl("✎", Icons.Filled.Edit, store.t("Editar"), modern) {
                                if (own) asking = true else { replacing = false; editing = photo }
                            }
                            TGModernMaterial {
                                DropdownMenu(asking, { asking = false }, containerColor = theme.fill(theme.panel)) {
                                    listOf("Replace it in the message" to true, "Send it as a new photo" to false).forEach { (label, inPlace) ->
                                        DropdownMenuItem({ Text(store.t(label), style = theme.style(TGTextStyle.BODY, color = theme.control, brush = theme.controlBrush)) },
                                            { asking = false; replacing = inPlace; editing = photo })
                                    }
                                }
                            }
                        }
                    }
                    if (canExport) {
                        Box {
                            TGViewerControl("↓", TGModernIcons.Download, store.t("Save"), modern) { saving = true }
                            TGModernMaterial {
                                DropdownMenu(saving, { saving = false }, containerColor = theme.fill(theme.panel)) {
                                    listOf("Guardar en archivos" to "save", "Guardar en galería" to "save_gallery").forEach { (label, action) ->
                                        DropdownMenuItem({ Text(store.t(label), style = theme.style(TGTextStyle.BODY, color = theme.control, brush = theme.controlBrush)) },
                                            { saving = false; export(action) })
                                    }
                                }
                            }
                        }
                        TGViewerControl("↗", Icons.Filled.Share, store.t("Share"), modern) { export("share") }
                    }
                }
                Spacer(Modifier.weight(1f))
                // the footer: what saving or sharing is doing, the caption, the strip
                Column(
                    Modifier.fillMaxWidth()
                        .background(Brush.verticalGradient(listOf(Color.Transparent, Color.Black.copy(alpha = 0.7f))))
                        .navigationBarsPadding().padding(bottom = 10.dp),
                    horizontalAlignment = Alignment.CenterHorizontally,
                    verticalArrangement = Arrangement.spacedBy(8.dp),
                ) {
                    TGViewerStatus(store, item?.takeIf { request.profilePhotos == null }, request.peer, jumpNotice, modern)
                    item?.caption?.takeIf { it.isNotEmpty() }?.let {
                        Text(it, style = theme.small(1f, Color.White), maxLines = 6, overflow = TextOverflow.Ellipsis,
                            modifier = Modifier.fillMaxWidth().padding(horizontal = 14.dp))
                    }
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                        val answer = request.reply
                        if (item != null && answer != null && !item.service) {
                            TextButton(onClick = { answer(item); leave() }, enabled = !leaving) {
                                Text(store.t("Responder"), style = theme.small(0.9f, Color.White, bold = true))
                            }
                        }
                        if (item != null && request.profilePhotos == null && (jumpInChat != null || navigate != null)) {
                            TextButton(onClick = ::reveal, enabled = !leaving && resolving == null) {
                                val label = if (resolving == null) store.t("Go to message") else store.t("Cargando...")
                                Text(label, style = theme.small(0.9f, Color.White, bold = true))
                            }
                        }
                    }
                    if (shell.inlineMedia && entries.size > 1) {
                        TGViewerStrip(store, entries, index, modern, { media(it, true) }) { at ->
                            if (at in entries.indices) scope.launch { pager.scrollToPage(at) }
                        }
                    }
                }
            }
        }
    }
}

/** What saving or sharing the picture is doing, or the app's notice.
 *  5.1: the whole viewer collected the downloads and recomposed every page at each percent; only this pill does. */
@Composable
private fun TGViewerStatus(store: TGStore, item: TGMessage?, peer: Long, jumpNotice: String?, modern: Boolean) {
    val downloads by store.downloads.state.collectAsState()
    val toast by remember(store) { store.state.map { it.toast }.distinctUntilChanged() }.collectAsState(store.state.value.toast)
    val job = item?.let { downloads.item(peer, it.id) }
    val status = if (job != null && (job.coming || job.state == "opening" || job.state == "pausing"))
        store.t(job.stateKey) + if (job.coming) " " + (job.percent?.let { "$it%" } ?: job.amount) else ""
    else toast
    (jumpNotice ?: status)?.let { TGDarkPill(it, modern) }
}

/** A bar button: an icon in a dark circle (Moderno) or «[×]» in white (Clásico). */
@Composable
private fun TGViewerControl(symbol: String, icon: ImageVector, label: String, modern: Boolean, enabled: Boolean = true,
                            onClick: () -> Unit) {
    val theme = LocalTGTheme.current
    Box(
        Modifier.defaultMinSize(44.dp, 44.dp).alpha(if (enabled) 1f else 0.4f)
            .clickable(enabled = enabled, role = Role.Button, onClickLabel = label, onClick = onClick)
            .semantics { contentDescription = label },
        contentAlignment = Alignment.Center,
    ) {
        if (modern) {
            Icon(icon, null, tint = Color.White,
                modifier = Modifier.size(38.dp).background(Color.Black.copy(alpha = 0.35f), CircleShape).padding(8.dp))
        } else {
            Text("[$symbol]", style = theme.small(1.05f, Color.White, bold = true))
        }
    }
}

/** The thumbnails of the neighbourhood (`.gallery-strip`); the current one framed and centred. */
@Composable
private fun TGViewerStrip(store: TGStore, entries: List<TGMessage>, at: Int?, modern: Boolean, thumb: (TGMessage) -> String,
                          select: (Int) -> Unit) {
    val target = max(0, (at ?: 0) - 3)
    val list = rememberLazyListState(target)
    val reduceMotion = LocalTGTheme.current.reduceMotion
    LaunchedEffect(target) {
        if (reduceMotion) list.scrollToItem(target) else list.animateScrollToItem(target)
    }
    val shape = RoundedCornerShape(if (modern) 6.dp else 0.dp)
    LazyRow(Modifier.fillMaxWidth().height(48.dp), state = list, contentPadding = PaddingValues(horizontal = 12.dp),
        horizontalArrangement = Arrangement.spacedBy(4.dp)) {
        itemsIndexed(entries, key = { _, entry -> entry.id }) { position, entry ->
            val picture = viewerThumb(thumb(entry))
            val chosen = position == at
            Box(
                Modifier.size(44.dp).clip(shape).background(Color.White.copy(alpha = 0.12f))
                    .alpha(if (chosen) 1f else 0.6f)
                    .clickable(role = Role.Button) { select(position) }
                    .semantics {
                        contentDescription = store.t(if (entry.kind == "video") "Vídeo" else "Foto") + " ${position + 1}"
                        selected = chosen
                    },
            ) {
                picture?.let { Image(it, null, contentScale = ContentScale.Crop, modifier = Modifier.matchParentSize()) }
                // Its own layer: a border whose colour changes was not redrawn when the page turned by swiping.
                if (chosen) Box(Modifier.matchParentSize().border(2.dp, Color.White, shape))
            }
        }
    }
}

/** A picture that zooms: pinch, or a double tap where the finger is; dragged around while zoomed. The
 *  thumbnail stays under it until the full picture arrives. */
@Composable
private fun TGViewerPhoto(store: TGStore, thumb: String?, full: String, active: Boolean, pictures: TGViewerPictures,
                          onZoom: (Boolean) -> Unit, toggle: () -> Unit) {
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    var attempt by remember { mutableIntStateOf(0) }
    var failed by remember(full) { mutableStateOf(false) }
    val cached = remember(full) { pictures.get(full) }
    // 5.1: decoded at the screen's size (at least: the sampling keeps it between one and two screens), not 2048 px.
    val metrics = androidx.compose.ui.platform.LocalContext.current.resources.displayMetrics
    val screen = max(metrics.widthPixels, metrics.heightPixels)
    val picture by produceState(cached, full, attempt) {
        if (value == null) {
            val found = fetchImage(full, screen)
            // 5.1: kept only when it fits: a picture larger than the cache emptied it of every other page.
            if (found == null) failed = true else { pictures.keep(full, found, pictures.maxSize()); value = found }
        }
    }
    var scale by remember { mutableFloatStateOf(1f) }
    var offset by remember { mutableStateOf(Offset.Zero) }
    var zoomAnimation by remember { mutableStateOf<Job?>(null) }
    LaunchedEffect(active) {
        if (!active) {
            zoomAnimation?.cancel()
            scale = 1f
            offset = Offset.Zero
        }
    }
    // Zoomed follows the scale itself: a gesture that ends while a double tap's animation is starting
    // would otherwise report the old scale, and the page could no longer turn or close.
    val report by rememberUpdatedState(onZoom)
    LaunchedEffect(Unit) { snapshotFlow { scale > 1.01f }.collect { report(it) } }
    BoxWithConstraints(Modifier.fillMaxSize().clipToBounds(), contentAlignment = Alignment.Center) {
        val width = constraints.maxWidth.toFloat()
        val height = constraints.maxHeight.toFloat()
        fun clamp(value: Offset, at: Float = scale): Offset {
            val x = width * (at - 1) / 2
            val y = height * (at - 1) / 2
            return Offset(value.x.coerceIn(-x, x), value.y.coerceIn(-y, y))
        }
        Box(
            Modifier.fillMaxSize()
                .pointerInput(width, height, theme.reduceMotion) {
                    // 5.1: the pinch zoomed around the middle of the picture and let go with a jump. Now the point
                    // between the fingers stays under them, a zoomed picture keeps moving with the speed it was
                    // let go at, and one pinched back to almost its size springs to it from where it is.
                    val tracker = androidx.compose.ui.input.pointer.util.VelocityTracker()
                    awaitEachGesture {
                        awaitFirstDown(requireUnconsumed = false)
                        zoomAnimation?.cancel()
                        tracker.resetTracking()
                        var moved = false
                        do {
                            val event = awaitPointerEvent()
                            val fingers = event.changes.count { it.pressed }
                            if (fingers > 1 || scale > 1f) {
                                val centre = event.calculateCentroid(useCurrent = true) - Offset(width / 2, height / 2)
                                val next = (scale * event.calculateZoom()).coerceIn(1f, 5f)
                                val factor = next / scale
                                offset = clamp((offset - centre) * factor + centre + event.calculatePan(), next)
                                scale = next
                                moved = true
                                event.changes.forEach { if (it.positionChanged()) it.consume() }
                                if (fingers == 1) event.changes.firstOrNull { it.pressed }?.let {
                                    tracker.addPosition(it.uptimeMillis, offset)
                                } else tracker.resetTracking()
                            }
                        } while (event.changes.any { it.pressed })
                        if (!moved) return@awaitEachGesture
                        val from = scale
                        val start = offset
                        if (scale < 1.05f) {
                            zoomAnimation = scope.launch {
                                animate(0f, 1f, animationSpec = theme.spring()) { fraction, _ ->
                                    scale = from + (1f - from) * fraction
                                    offset = start * (1f - fraction)
                                }
                            }
                        } else if (!theme.reduceMotion) {
                            val velocity = tracker.calculateVelocity()
                            zoomAnimation = scope.launch {
                                launch {
                                    androidx.compose.animation.core.animateDecay(start.x, velocity.x,
                                        androidx.compose.animation.core.FloatExponentialDecaySpec()) { value, _ ->
                                        offset = clamp(Offset(value, offset.y))
                                        if (offset.x != value) throw CancellationException()
                                    }
                                }
                                launch {
                                    androidx.compose.animation.core.animateDecay(start.y, velocity.y,
                                        androidx.compose.animation.core.FloatExponentialDecaySpec()) { value, _ ->
                                        offset = clamp(Offset(offset.x, value))
                                        if (offset.y != value) throw CancellationException()
                                    }
                                }
                            }
                        }
                    }
                }
                .pointerInput(width, height, theme.reduceMotion) {
                    detectTapGestures(
                        onDoubleTap = { point ->
                            val target = if (scale > 1f) 1f else 2.5f
                            val from = scale
                            val start = offset
                            val end = if (target > 1f) clamp(Offset((width / 2 - point.x) * 1.5f, (height / 2 - point.y) * 1.5f), target) else Offset.Zero
                            zoomAnimation = scope.launch {
                                animate(0f, 1f, animationSpec = theme.spring()) { fraction, _ ->
                                    scale = from + (target - from) * fraction
                                    offset = start + (end - start) * fraction
                                }
                            }
                        },
                        onTap = { toggle() },
                    )
                }
                .graphicsLayer {
                    scaleX = scale
                    scaleY = scale
                    translationX = offset.x
                    translationY = offset.y
                }
                .semantics { contentDescription = store.t("Foto") },
            contentAlignment = Alignment.Center,
        ) {
            val shown = picture ?: thumb?.let { viewerThumb(it) }
            shown?.let { Image(it, null, contentScale = ContentScale.Fit, modifier = Modifier.fillMaxSize()) }
            if (picture == null && !failed) CircularProgressIndicator(Modifier.size(32.dp), color = Color.White, strokeWidth = 2.dp)
        }
        if (failed) {
            TGViewerProblem(store, retry = { failed = false; attempt++ })
        }
    }
}

/** «Media unavailable.» with retry and, for a video, the system's player. */
@Composable
private fun TGViewerProblem(store: TGStore, retry: () -> Unit, external: (() -> Unit)? = null) {
    val theme = LocalTGTheme.current
    Column(
        Modifier.clip(RoundedCornerShape(12.dp)).background(Color.Black.copy(alpha = 0.55f)).padding(16.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.spacedBy(10.dp),
    ) {
        Text(store.t("Media unavailable."), style = theme.small(1f, Color.White))
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            OutlinedButton(retry) { Text(store.t("Reintentar"), color = Color.White) }
            external?.let { OutlinedButton(it) { Text(store.t("Open in system player"), color = Color.White) } }
        }
    }
}

/** A video that plays while it is the page shown, with the system's controls; a GIF loops silently.
 *  When it cannot play: «Media unavailable.», retry, and open it in the system's player. */
@Composable
private fun TGViewerVideo(store: TGStore, url: String, poster: String?, active: Boolean, loop: Boolean,
                          external: (() -> Unit)?, toggle: () -> Unit) {
    var broken by remember(url) { mutableStateOf(false) }
    var attempt by remember { mutableIntStateOf(0) }
    var ready by remember(url, active, attempt) { mutableStateOf(false) }
    val label = store.t("Vídeo")
    Box(Modifier.fillMaxSize().pointerInput(Unit) { detectTapGestures(onTap = { toggle() }) }
        .semantics { contentDescription = label }, contentAlignment = Alignment.Center) {
        if ((!ready || broken) && poster != null) {
            viewerThumb(poster)?.let { Image(it, null, contentScale = ContentScale.Fit, modifier = Modifier.fillMaxSize()) }
        }
        if (active && !broken) {
            key(url, attempt) {
                AndroidView(
                    factory = { context -> TGVideoView(context, Uri.parse(url), loop, ready = { ready = true }, failed = { broken = true }) },
                    onRelease = { it.release() },
                    modifier = Modifier.fillMaxSize().alpha(if (ready) 1f else 0f),
                )
            }
            if (!ready) CircularProgressIndicator(Modifier.size(32.dp), color = Color.White, strokeWidth = 2.dp)
        }
        if (broken) TGViewerProblem(store, retry = { broken = false; attempt++ }, external = external)
    }
}

/** A video on a TextureView, so it moves, shrinks and fades with its page while it is dragged to close,
 *  as the pictures do (VideoView's SurfaceView is composed apart from the page). The picture keeps its
 *  proportions; a touch shows the system's controls, except for a GIF, which loops silently. */
private class TGVideoView(context: Context, private val uri: Uri, private val loop: Boolean,
                          private val ready: () -> Unit, private val failed: () -> Unit)
    : FrameLayout(context), TextureView.SurfaceTextureListener, MediaController.MediaPlayerControl {
    private val texture = TextureView(context)
    private val controller = if (loop) null else MediaController(context)
    private val ui = Handler(Looper.getMainLooper())
    private var session: Session? = null
    private var duration = 0
    private var position = 0
    private var audioSession = 0
    private var playing = false
    private var showRequested = false
    private var prepared = false
    private var foreground = true
    private var resumeWhenVisible = true
    private var lifecycle: Lifecycle? = null
    private val observer = LifecycleEventObserver { _, event ->
        when (event) {
            Lifecycle.Event.ON_START -> {
                foreground = true
                if (prepared && resumeWhenVisible) start()
            }
            Lifecycle.Event.ON_STOP -> {
                foreground = false
                showRequested = false
                controller?.hide()
                if (prepared) {
                    resumeWhenVisible = playing
                    if (playing) {
                        playing = false
                        session?.command { pause() }
                    }
                }
                dropFocus()
            }
            else -> Unit
        }
    }
    private var buffered = 0
    private var pictureWidth = 0
    private var pictureHeight = 0

    // 5.1: a video with sound takes the audio focus while it plays, as in Telegram: the music of another app, or a
    // voice message of the chat, pauses for it and goes on after it (they played over each other). A GIF does not.
    private val audio get() = context.getSystemService(Context.AUDIO_SERVICE) as? android.media.AudioManager
    private var focus: Any? = null
    private val focusListener = android.media.AudioManager.OnAudioFocusChangeListener { change ->
        ui.post {
            if (change == android.media.AudioManager.AUDIOFOCUS_LOSS || change == android.media.AudioManager.AUDIOFOCUS_LOSS_TRANSIENT) {
                if (playing) {
                    playing = false
                    session?.command { pause() }
                }
                if (change == android.media.AudioManager.AUDIOFOCUS_LOSS) dropFocus()
            }
        }
    }

    private fun takeFocus() {
        if (loop || focus != null) return
        val manager = audio ?: return
        focus = if (android.os.Build.VERSION.SDK_INT >= 26) {
            android.media.AudioFocusRequest.Builder(android.media.AudioManager.AUDIOFOCUS_GAIN_TRANSIENT)
                .setOnAudioFocusChangeListener(focusListener).build().also { manager.requestAudioFocus(it) }
        } else {
            @Suppress("DEPRECATION")
            manager.requestAudioFocus(focusListener, android.media.AudioManager.STREAM_MUSIC,
                android.media.AudioManager.AUDIOFOCUS_GAIN_TRANSIENT)
            focusListener
        }
    }

    private fun dropFocus() {
        val held = focus ?: return
        focus = null
        val manager = audio ?: return
        if (android.os.Build.VERSION.SDK_INT >= 26 && held is android.media.AudioFocusRequest) manager.abandonAudioFocusRequest(held)
        else @Suppress("DEPRECATION") manager.abandonAudioFocus(focusListener)
    }

    init {
        addView(texture, LayoutParams(LayoutParams.MATCH_PARENT, LayoutParams.MATCH_PARENT, Gravity.CENTER))
        texture.surfaceTextureListener = this
        controller?.setMediaPlayer(this)
        controller?.setAnchorView(this)
    }

    override fun onAttachedToWindow() {
        super.onAttachedToWindow()
        lifecycle = findViewTreeLifecycleOwner()?.lifecycle
        foreground = lifecycle?.currentState?.isAtLeast(Lifecycle.State.STARTED) ?: true
        lifecycle?.addObserver(observer)
    }

    override fun onDetachedFromWindow() {
        lifecycle?.removeObserver(observer)
        lifecycle = null
        super.onDetachedFromWindow()
    }

    // Opening the local HTTP stream and tearing down a decoder can each block for
    // a frame. Keep the player and all of its callbacks on the same Looper. The
    // view only accepts results from the session still attached to its texture.
    private inner class Session(private val target: Surface) {
        private val thread = HandlerThread("TGViewerVideo").apply { start() }
        private val worker = Handler(thread.looper)
        private var player: MediaPlayer? = null
        private var seekRevision = 0
        private val drained = CompletableDeferred<Unit>()
        @Volatile private var closed = false

        private fun report(update: () -> Unit) {
            ui.post { if (!closed && session === this) update() }
        }

        fun command(action: MediaPlayer.() -> Unit) {
            worker.post {
                if (!closed) try {
                    player?.action()
                } catch (_: IllegalStateException) {
                    report { failed() }
                }
            }
        }

        fun open() {
            worker.post {
                if (closed) return@post
                try {
                    val media = MediaPlayer()
                    player = media
                    media.setSurface(target)
                    media.isLooping = loop
                    if (loop) media.setVolume(0f, 0f)
                    media.setOnPreparedListener {
                        val length = it.duration
                        val audio = it.audioSessionId
                        val hasPicture = it.videoWidth > 0 && it.videoHeight > 0
                        report {
                            duration = length
                            audioSession = audio
                            prepared = true
                            if (!hasPicture) ready()
                            if (foreground && resumeWhenVisible) start()
                        }
                    }
                    media.setOnInfoListener { _, info, _ ->
                        // Keep the poster until the decoder has actually rendered a frame.
                        if (info == MediaPlayer.MEDIA_INFO_VIDEO_RENDERING_START) report { ready() }
                        false
                    }
                    media.setOnVideoSizeChangedListener { _, w, h ->
                        report {
                            if (w != pictureWidth || h != pictureHeight) {
                                pictureWidth = w
                                pictureHeight = h
                                requestLayout()
                            }
                        }
                    }
                    media.setOnBufferingUpdateListener { _, percent -> report { buffered = percent } }
                    media.setOnCompletionListener { report { playing = false; position = duration; dropFocus() } }
                    media.setOnErrorListener { _, _, _ -> report { failed() }; true }
                    media.setDataSource(context, uri)
                    if (!closed) media.prepareAsync()
                } catch (_: Exception) {
                    report { failed() }
                }
            }
        }

        fun seek(position: Int) {
            seekRevision++
            command { seekTo(position) }
        }

        fun readPosition(show: Boolean = false) {
            val revision = seekRevision
            command {
                val current = currentPosition
                report {
                    if (revision == seekRevision) position = current
                    if (show && showRequested && foreground && isAttachedToWindow) {
                        showRequested = false
                        controller?.show()
                        ui.postDelayed(progress, 200)
                    }
                }
            }
        }

        // The view and the decoder may finish in either order. The TextureView
        // hands us its texture only on destruction. Never abandon the buffer queue
        // while the player is still returning frames to it.
        fun releaseTexture(image: SurfaceTexture) {
            drained.invokeOnCompletion { image.release() }
        }

        fun close() {
            if (closed) return
            closed = true
            worker.post {
                try {
                    player?.release()
                } finally {
                    player = null
                    target.release()
                    drained.complete(Unit)
                    thread.quit()
                }
            }
        }
    }

    override fun onSurfaceTextureAvailable(texture: SurfaceTexture, width: Int, height: Int) {
        session = Session(Surface(texture))
        session?.open()
    }

    override fun onSurfaceTextureSizeChanged(texture: SurfaceTexture, width: Int, height: Int) = Unit
    override fun onSurfaceTextureUpdated(texture: SurfaceTexture) = Unit
    override fun onSurfaceTextureDestroyed(texture: SurfaceTexture): Boolean {
        val current = session ?: return true
        release()
        session = null
        current.releaseTexture(texture)
        return false
    }

    fun release() {
        showRequested = false
        controller?.hide()
        dropFocus()
        ui.removeCallbacksAndMessages(null)
        session?.close()
        prepared = false
        playing = false
        duration = 0
        position = 0
        audioSession = 0
        buffered = 0
    }

    // MediaController reads synchronously on the UI thread. Refresh its position
    // only while the controls are visible, without a binder call in layout.
    private val progress = object : Runnable {
        override fun run() {
            if (controller?.isShowing != true) return
            session?.readPosition()
            ui.postDelayed(this, 200)
        }
    }

    override fun onMeasure(widthMeasureSpec: Int, heightMeasureSpec: Int) {
        super.onMeasure(widthMeasureSpec, heightMeasureSpec)
        if (pictureWidth > 0 && pictureHeight > 0) {
            val scale = min(measuredWidth / pictureWidth.toFloat(), measuredHeight / pictureHeight.toFloat())
            texture.measure(MeasureSpec.makeMeasureSpec((pictureWidth * scale).toInt(), MeasureSpec.EXACTLY),
                MeasureSpec.makeMeasureSpec((pictureHeight * scale).toInt(), MeasureSpec.EXACTLY))
        }
    }

    @android.annotation.SuppressLint("ClickableViewAccessibility")
    override fun onTouchEvent(event: MotionEvent): Boolean {
        // Not consumed: the viewer's own tap (the bars) and drag (closing) still see it.
        if (event.actionMasked == MotionEvent.ACTION_DOWN && prepared) controller?.let {
            ui.removeCallbacks(progress)
            showRequested = !it.isShowing && !showRequested
            if (showRequested) session?.readPosition(show = true) else it.hide()
        }
        return false
    }

    override fun start() {
        resumeWhenVisible = true
        if (foreground && prepared) {
            playing = true
            takeFocus()
            session?.command { start() }
        }
    }
    override fun pause() {
        resumeWhenVisible = false
        dropFocus()
        if (prepared) {
            playing = false
            session?.command { pause() }
        }
    }
    override fun getDuration(): Int = duration
    override fun getCurrentPosition(): Int = position
    override fun seekTo(position: Int) {
        if (prepared) {
            this.position = position
            session?.seek(position)
        }
    }
    override fun isPlaying(): Boolean = playing
    override fun getBufferPercentage(): Int = buffered
    override fun canPause(): Boolean = true
    override fun canSeekBackward(): Boolean = true
    override fun canSeekForward(): Boolean = true
    override fun getAudioSessionId(): Int = audioSession
}
