// News uses the same account-bound model, viewer, gestures and accessibility actions in both layouts.
@file:OptIn(androidx.compose.material3.ExperimentalMaterial3Api::class,
    androidx.compose.foundation.ExperimentalFoundationApi::class,
    androidx.compose.foundation.layout.ExperimentalLayoutApi::class)

package org.tgas.nativeui

import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.CubicBezierEasing
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Image
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.combinedClickable
import androidx.compose.foundation.gestures.awaitEachGesture
import androidx.compose.foundation.gestures.awaitFirstDown
import androidx.compose.foundation.gestures.calculateCentroid
import androidx.compose.foundation.gestures.calculateZoom
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.Search
import androidx.compose.material3.FilterChip
import androidx.compose.material3.TextButton
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.input.pointer.PointerEventPass
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.semantics.CustomAccessibilityAction
import androidx.compose.ui.semantics.customActions
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import kotlinx.coroutines.delay
import org.json.JSONArray
import kotlin.math.abs
import kotlin.math.roundToInt
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.IntrinsicSize
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyListItemInfo
import androidx.compose.foundation.lazy.LazyListState
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.selection.SelectionContainer
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Settings
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.automirrored.filled.KeyboardArrowRight
import androidx.compose.material.icons.filled.KeyboardArrowDown
import androidx.compose.material.icons.filled.PlayArrow
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilledTonalButton
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.SegmentedButton
import androidx.compose.material3.SegmentedButtonDefaults
import androidx.compose.material3.SingleChoiceSegmentedButtonRow
import androidx.compose.material3.Text
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.State
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.derivedStateOf
import androidx.compose.runtime.getValue
import androidx.compose.runtime.key
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.produceState
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.runtime.snapshotFlow
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.clipToBounds
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.layout.Layout
import androidx.compose.ui.layout.layout
import androidx.compose.ui.layout.layoutId
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.draw.blur
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Constraints
import androidx.compose.ui.unit.dp
import androidx.compose.ui.util.lerp
import kotlinx.coroutines.launch

/** «Noticias»: [openPost] goes to a channel at one of its messages, [close] back to the list of chats. */
@Composable
internal fun TGNewsScreen(store: TGStore, modern: Boolean, openPost: (TGChat, Long) -> Unit, close: () -> Unit) {
    // 5.1: only the account and the revision (the whole shell recomposed the feed on every toast or busy change).
    val account by store.rememberShell { it.account }
    val revision by store.rememberShell { it.revision }
    // Another account has other news: the model starts again.
    val news = remember(account) { TGNews.feed(store) }
    val state by key(news) { news.state.collectAsState() }
    val links = rememberLinkOpener()
    var preview by remember(news) { mutableStateOf<TGNewsPost?>(null) }
    // The store keeps the page request alive even if the user switches tabs.
    LaunchedEffect(news, revision) { store.launch { news.appear() } }
    LaunchedEffect(news) {
        tgNewsCommands.collect { command ->
            store.launch { if (command == "refresh") news.refresh() else news.choose(command) }
        }
    }
    val actions = TGNewsActions(
        open = { post -> news.report(post, "open_post"); openPost(news.chat(post), post.id) },
        channel = { post ->
            news.report(post, "open_channel")
            store.conversation.previewNext = post.peer
            openPost(news.chat(post), post.id)
        },
        preview = { preview = it },
        openLink = { news.askLink(it, links) },
        openAd = { ad -> news.openAd(ad, links) },
        load = { store.launch { news.nextPage() } },
    )
    key(news) {
        if (modern) TGModernMaterial { TGNewsFeed(store, news, state, actions, close, true) }
        else TGNewsFeed(store, news, state, actions, close, false)
    }
    preview?.let { post ->
        TGNewsPreview(store, news, post, actions, modern) { preview = null }
    }
    if (state.showSettings) TGNewsSettingsScreen(store, modern) { news.showSettings(false) }
    state.question?.let { question ->
        key(question) { TGSettingQuestion(store, modern, question.text, question.danger, question.action) { news.answered() } }
    }
}

private class TGNewsActions(
    val open: (TGNewsPost) -> Unit, val channel: (TGNewsPost) -> Unit, val preview: (TGNewsPost) -> Unit,
    val openLink: (String) -> Unit, val openAd: (TGNewsAd) -> Unit, val load: () -> Unit,
)

/** A sponsored post wholly inside the feed counts as seen (news.js inspectAds). */
@Composable
private fun TGNewsAdWatch(list: LazyListState, news: TGNews, page: TGNewsPage) {
    val ads = remember(page.items) { page.items.filterIsInstance<TGNewsItem.Ad>().associateBy { it.key } }
    if (ads.isEmpty()) return
    LaunchedEffect(list, news, ads) {
        snapshotFlow {
            val info = list.layoutInfo
            info.visibleItemsInfo.mapNotNull { item ->
                val key = item.key as? String ?: return@mapNotNull null
                if (key.startsWith("ad") && item.offset >= info.viewportStartOffset &&
                    item.offset + item.size <= info.viewportEndOffset) ads[key] else null
            }
        }.collect { visible -> visible.forEach { news.adShown(it.ad) } }
    }
}

/** 5.1: the posts' decoded previews, by post and preview. */
private val tgNewsPreviews = android.util.LruCache<String, androidx.compose.ui.graphics.ImageBitmap>(128)

/** The feed measures its one thumbnail at both ends of the transition. */
private data class TGNewsThumbnail(val heightPerWidth: Float?)

@Composable
private fun rememberNewsThumbnail(news: TGNews, post: TGNewsPost): String? =
    remember(news, post, LocalTGResourceKey.current, LocalTGPreviewOwner.current) { news.thumbnail(post) }

/** The picture of a post, or what is attached in words («[Foto]», «Vídeo»…). */
@Composable
private fun TGNewsMedia(store: TGStore, news: TGNews, post: TGNewsPost, modern: Boolean, url: String? = rememberNewsThumbnail(news, post),
                        progress: State<Float>? = null, onHold: (() -> Unit)? = null) {
    val theme = LocalTGTheme.current
    val label = post.mediaLabel?.let { store.t(it) }
    if (url == null) {
        if (label != null) {
            Text(if (modern) label else "[$label]", style = if (modern) theme.style(TGTextStyle.SUBHEADLINE, color = theme.secondary, brush = theme.secondaryBrush)
                else theme.small(0.9f, theme.muted))
        }
        return
    }
    val decodeSide = tgPreviewSide(320.dp)
    val picture by key(url) {
        produceState(mediaCache.get(url), url) {
            if (value == null) value = mediaCache.get(url)
                ?: fetchImage(url, decodeSide, fit = true)?.also { mediaCache.keep(url, it) }
        }
    }
    val shape = if (modern) RoundedCornerShape(10.dp) else theme.buttonShape
    // 4.0.2: a tap opens it in the viewer, as in the chat.
    var viewer by remember { mutableStateOf<TGViewerRequest?>(null) }
    viewer?.let { request -> TGViewer(store, request, modern) { viewer = null } }
    // Keep the decoded image (and its blurred preview) mounted while the frame grows and moves.
    // 5.1: the small preview was decoded (Base64 and BitmapFactory) on the main thread by every row as it came
    // into view; it is decoded apart once and kept by the post.
    val previewKey = post.preview?.let { url + ":" + it.hashCode() }
    val preview by produceState(previewKey?.let { tgNewsPreviews.get(it) }, previewKey) {
        val text = post.preview
        if (previewKey == null || text == null) { value = null; return@produceState }
        value = tgNewsPreviews.get(previewKey) ?: kotlinx.coroutines.withContext(kotlinx.coroutines.Dispatchers.Default) {
            runCatching {
                val bytes = android.util.Base64.decode(text, android.util.Base64.DEFAULT)
                android.graphics.BitmapFactory.decodeByteArray(bytes, 0, bytes.size)?.asImageBitmap()
            }.getOrNull()
        }?.also { tgNewsPreviews.put(previewKey, it) }
    }
    val image = picture ?: preview
    val size = if (progress != null) Modifier.layoutId(TGNewsThumbnail(image?.let { it.height.toFloat() / it.width }))
        else Modifier.fillMaxWidth().heightIn(max = 320.dp)
    val fit = if (progress != null) ContentScale.Crop else ContentScale.FillWidth
    Box(size.clip(shape).combinedClickable(role = Role.Button, onClickLabel = label ?: store.t("Foto"), onLongClick = onHold,
        onClick = {
            viewer = news.viewer(post)
            if (viewer != null) news.report(post, "open_media")
        })
        .semantics { contentDescription = label ?: store.t("Foto") },
        contentAlignment = Alignment.Center) {
        val frame = if (progress != null) Modifier.fillMaxSize() else Modifier.fillMaxWidth()
        if (image == null) {
            Box(frame.height(180.dp).background(if (modern) theme.panel else theme.line.copy(alpha = 0.4f)))
        } else Image(image, null, contentScale = fit, modifier = if (picture == null) frame.blur(6.dp) else frame)
        if (post.video) {
            if (post.duration > 0) {
                Row(Modifier.align(Alignment.BottomStart).padding(4.dp).clip(CircleShape)
                    .background(Color.Black.copy(alpha = 0.65f)).padding(horizontal = 5.dp, vertical = 2.dp),
                    verticalAlignment = Alignment.CenterVertically) {
                    Icon(Icons.Filled.PlayArrow, null, Modifier.size(12.dp), tint = Color.White)
                    Text(tgClockTime(post.duration), style = theme.style(TGTextStyle.CAPTION2, color = Color.White))
                }
            }
            val play = if (progress != null && post.duration > 0) Modifier.graphicsLayer { alpha = progress.value } else Modifier
            if (modern) {
                Icon(Icons.Filled.PlayArrow, null, tint = Color.White,
                    modifier = play.size(48.dp).background(Color.Black.copy(alpha = 0.45f), CircleShape).padding(10.dp))
            } else {
                Text("▶", modifier = play, color = Color.White, fontSize = theme.ems(1.4f))
            }
        }
    }
}

@Composable
private fun TGClassicNewsAd(store: TGStore, news: TGNews, ad: TGNewsAd, shown: Boolean, actions: TGNewsActions, toggle: () -> Unit) {
    val theme = LocalTGTheme.current
    Row(Modifier.fillMaxWidth().height(IntrinsicSize.Min).tgSeparator(theme, "dashed", color = theme.line)) {
        Box(Modifier.width(2.dp).fillMaxHeight().background(theme.line))
        Column(Modifier.weight(1f).padding(horizontal = theme.emDp(0.8f), vertical = theme.emDp(0.6f)),
            verticalArrangement = Arrangement.spacedBy(theme.emDp(0.35f))) {
            Text(store.t(if (ad.recommended) "Recomendado" else "Patrocinado"), style = theme.small(0.8f, theme.muted))
            if (ad.title.isNotEmpty()) Text(ad.title, style = theme.small(1f, theme.strong, bold = true))
            if (ad.text.isNotEmpty()) Text(ad.text, style = theme.small(1f, theme.text, brush = theme.textBrush))
            if (ad.info.isNotEmpty()) {
                Text((if (shown) "v " else "> ") + store.t("Información del patrocinador"), style = theme.small(0.9f, theme.muted),
                    modifier = Modifier.fillMaxWidth().heightIn(min = 36.dp).clickable(role = Role.Button, onClick = toggle)
                        .semantics { selected = shown }.padding(vertical = theme.emDp(0.3f)))
                if (shown) ad.info.forEach { Text(it, style = theme.small(0.9f, theme.text, brush = theme.textBrush)) }
            }
            if (ad.url != null) TGButton(news.buttonTitle(ad), { actions.openAd(ad) }, primary = true)
        }
    }
}

@Composable
private fun TGModernNewsAd(store: TGStore, news: TGNews, ad: TGNewsAd, shown: Boolean, actions: TGNewsActions, toggle: () -> Unit) {
    val theme = LocalTGTheme.current
    Column(Modifier.fillMaxWidth().clip(RoundedCornerShape(14.dp)).background(theme.panel).padding(14.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp)) {
        Text(store.t(if (ad.recommended) "Recomendado" else "Patrocinado"),
            style = theme.style(TGTextStyle.CAPTION, bold = true, color = theme.controlStrong, brush = theme.controlStrongBrush))
        if (ad.title.isNotEmpty()) Text(ad.title, style = theme.style(TGTextStyle.HEADLINE, bold = true, color = theme.strong), modifier = Modifier.tgHeading())
        if (ad.text.isNotEmpty()) Text(ad.text, style = theme.style(TGTextStyle.BODY))
        if (ad.info.isNotEmpty()) {
            Row(Modifier.fillMaxWidth().heightIn(min = 36.dp).clickable(role = Role.Button, onClick = toggle).semantics { selected = shown },
                verticalAlignment = Alignment.CenterVertically) {
                Text(store.t("Información del patrocinador"), style = theme.style(TGTextStyle.FOOTNOTE, color = theme.secondary, brush = theme.secondaryBrush),
                    modifier = Modifier.weight(1f))
                Icon(if (shown) Icons.Filled.KeyboardArrowDown else Icons.AutoMirrored.Filled.KeyboardArrowRight, null, tint = theme.secondary)
            }
            if (shown) ad.info.forEach { Text(it, style = theme.style(TGTextStyle.FOOTNOTE, color = theme.secondary, brush = theme.secondaryBrush)) }
        }
        if (ad.url != null) {
            TGModernPrimaryButton({ actions.openAd(ad) }, Modifier.padding(top = 2.dp)) {
                Text(news.buttonTitle(ad), style = theme.style(TGTextStyle.HEADLINE, color = theme.accentInk), maxLines = 1)
            }
        }
    }
}

@Composable
private fun TGModernNewsFooter(store: TGStore, page: TGNewsPage, actions: TGNewsActions) {
    val theme = LocalTGTheme.current
    Column(Modifier.fillMaxWidth().padding(vertical = 12.dp), horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.spacedBy(10.dp)) {
        if (page.loading) {
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                CircularProgressIndicator(color = theme.secondary, strokeWidth = 2.dp, modifier = Modifier.size(18.dp))
                Text(page.status, style = theme.style(TGTextStyle.BODY, color = theme.secondary, brush = theme.secondaryBrush))
            }
        } else if (page.status.isNotEmpty()) {
            Text(page.status, style = theme.style(TGTextStyle.BODY, color = theme.secondary, brush = theme.secondaryBrush), textAlign = TextAlign.Center)
        }
        page.detail?.takeIf { it.isNotEmpty() }?.let {
            Text(it, style = theme.style(TGTextStyle.FOOTNOTE, color = theme.secondary, brush = theme.secondaryBrush), textAlign = TextAlign.Center)
        }
        page.action?.let {
            FilledTonalButton(actions.load, colors = ButtonDefaults.filledTonalButtonColors(containerColor = theme.strong.copy(alpha = 0.16f),
                contentColor = theme.strong)) {
                Text(store.t(it), style = theme.style(TGTextStyle.SUBHEADLINE, color = theme.strong))
            }
        }
    }
}

/** 4.0.2: the viewer at a post's photo or video, with the others of its channel in the feed to swipe to.
 *  Here and not in TGNews.kt, which stays free of the viewer (a Compose screen) for the client's own tests. */
internal fun TGNews.viewer(post: TGNewsPost): TGViewerRequest? {
    val selected = post.viewable ?: return null
    return TGViewerRequest(post.peer, chat(post).name, selected, items = { channelMedia(post) })
}

// ---- Feed controls

private fun List<LazyListItemInfo>.newsAnchor(pinchY: Float?, viewport: Int, readable: Int): LazyListItemInfo? {
    val posts = filter { it.contentType == "newsPost" && it.offset < viewport && it.offset + it.size > 0 }
    if (pinchY == null) return posts.firstOrNull {
        minOf(it.offset + it.size, viewport) - maxOf(it.offset, 0) >= minOf(readable, it.size / 2)
    } ?: posts.firstOrNull()
    // A pinch over a separator, ad or interests card belongs to the nearest actual post.
    return posts.minByOrNull { maxOf(it.offset - pinchY, pinchY - it.offset - it.size, 0f) }
}

private class TGNewsFormat(expanded: Boolean) {
    val progress = Animatable(if (expanded) 1f else 0f)
    var pinchY: Float? = null
}

/** One clock per feed, including rows first exposed while collapsing. Reversing an edit
 * (including a rejected settings request) starts at the currently displayed fraction. */
@Composable
private fun rememberNewsFormat(list: LazyListState, expanded: Boolean): TGNewsFormat {
    val theme = LocalTGTheme.current
    val readable = with(LocalDensity.current) { 44.dp.roundToPx() }
    val format = remember(list) { TGNewsFormat(expanded) }
    LaunchedEffect(list, expanded, theme.reduceMotion) {
        val target = if (expanded) 1f else 0f
        val start = format.progress.value
        val info = list.layoutInfo
        val anchor = info.visibleItemsInfo.newsAnchor(format.pinchY, info.viewportEndOffset, readable)
        format.pinchY = null
        if (start == target) return@LaunchedEffect
        if (anchor == null) {
            format.progress.snapTo(target)
            return@LaunchedEffect
        }
        // LazyColumn keeps the first visible item's offset. When the pinch is further
        // down, pin that post instead, until a drag or a page replacement supersedes it.
        var pin = true
        fun keepPosition(fraction: Float) {
            if (!pin) return
            if (list.isScrollInProgress || list.layoutInfo.visibleItemsInfo.none { it.key == anchor.key && it.index == anchor.index }) {
                pin = false
                return
            }
            // A tall post clipped at the top might otherwise disappear on collapse.
            val top = if (expanded || anchor.offset >= -readable / 2) anchor.offset else lerp(anchor.offset, 0, fraction)
            if (list.firstVisibleItemIndex != anchor.index || top != anchor.offset) {
                list.requestScrollToItem(anchor.index, -top)
            }
        }
        if (theme.reduceMotion) {
            format.progress.snapTo(target)
            keepPosition(1f)
        } else {
            val duration = when (theme.motion) { "fast" -> 220; "gentle" -> 420; else -> 320 }
            format.progress.animateTo(target, tween(duration, easing = CubicBezierEasing(0.2f, 0.8f, 0.28f, 1f))) {
                keepPosition((value - start) / (target - start))
            }
        }
    }
    return format
}

@Composable
private fun TGNewsFeed(store: TGStore, news: TGNews, state: TGNews.State, actions: TGNewsActions, close: () -> Unit, modern: Boolean) {
    val theme = LocalTGTheme.current
    val page = remember(state.page, state.query, state.excludedPosts, state.excludedChannels) { state.visible(store::t) }
    val scope = rememberCoroutineScope()
    var refreshing by remember { mutableStateOf(false) }
    var details by rememberSaveable { mutableStateOf(setOf<String>()) }
    Box(Modifier.fillMaxSize()) {
        if (!modern) TGBackdrop(store)
        Column(Modifier.fillMaxSize().then(if (modern) Modifier.tgBackground(theme) else Modifier)) {
            TGNewsBar(store, news, state, modern, close)
            // 5.1: each section keeps its place; the list state lived inside key(section), so going back to a
            // section returned to its top.
            val lists = remember(news) { HashMap<Any?, androidx.compose.foundation.lazy.LazyListState>() }
            key(state.section) {
                val list = lists.getOrPut(state.section) { androidx.compose.foundation.lazy.LazyListState() }
                val format = rememberNewsFormat(list, state.settings.expanded)
                TGNewsAdWatch(list, news, page)
                val entries: @Composable () -> Unit = {
                    LazyColumn(Modifier.fillMaxSize().newsPinch(news, format), list, contentPadding = PaddingValues(bottom = 32.dp)) {
                        item("search") { TGNewsSearch(store, state.query, modern, news::search) }
                        val interests = page.interestsAt.takeIf { state.query.isBlank() && state.settings.categories.isNotEmpty() }
                        var position = 0
                        page.items.forEach { item ->
                            if (item is TGNewsItem.Post && position++ == interests) {
                                item("interests") { TGNewsInterests(store, news, state, modern) }
                            }
                            val hidden = state.pending?.takeIf { it.post.key == item.key && it.section == state.section }
                            item(item.key, contentType = if (item is TGNewsItem.Post && hidden == null) "newsPost" else null) {
                                when (item) {
                                    is TGNewsItem.Post -> {
                                        if (hidden != null) TGNewsRemoved(store, news, hidden, modern)
                                        else TGNewsRow(store, news, item.post, format.progress.asState(), actions, modern)
                                    }
                                    is TGNewsItem.Ad -> {
                                        val toggle = { details = if (item.ad.id in details) details - item.ad.id else details + item.ad.id }
                                        if (modern) Box(Modifier.padding(horizontal = 14.dp, vertical = 6.dp)) {
                                            TGModernNewsAd(store, news, item.ad, item.ad.id in details, actions, toggle)
                                        } else TGClassicNewsAd(store, news, item.ad, item.ad.id in details, actions, toggle)
                                    }
                                }
                            }
                        }
                        if (interests != null && interests >= position) {
                            item("interests") { TGNewsInterests(store, news, state, modern) }
                        }
                        item {
                            if (modern) TGModernNewsFooter(store, page, actions)
                            else Column(Modifier.fillMaxWidth().padding(theme.emDp(0.8f)), horizontalAlignment = Alignment.CenterHorizontally,
                                verticalArrangement = Arrangement.spacedBy(theme.emDp(0.5f))) {
                                if (page.status.isNotEmpty()) Box(Modifier.fillMaxWidth().heightIn(min = 48.dp)) {
                                    TGEmpty(page.status, busy = page.loading)
                                }
                                page.detail?.takeIf { it.isNotEmpty() }?.let {
                                    Text(it, style = theme.small(0.85f, theme.muted), textAlign = TextAlign.Center)
                                }
                                page.action?.let { TGButton(store.t(it), actions.load) }
                            }
                        }
                    }
                }
                if (modern) PullToRefreshBox(refreshing, {
                    scope.launch {
                        refreshing = true
                        try { news.refresh() } finally { refreshing = false }
                    }
                }, Modifier.fillMaxSize()) { entries() }
                else entries()
            }
        }
    }
}

@Composable
private fun TGNewsBar(store: TGStore, news: TGNews, state: TGNews.State, modern: Boolean, close: () -> Unit) {
    val theme = LocalTGTheme.current
    val expanded = state.settings.expanded
    var menu by remember { mutableStateOf(false) }
    val switch = { news.expanded(!expanded) }
    val label = store.t(if (expanded) "Compact" else "Expanded")
    Row(Modifier.fillMaxWidth().tgPanel(theme, theme.fill(theme.bar)).heightIn(min = 58.dp).padding(horizontal = 6.dp),
        verticalAlignment = Alignment.CenterVertically) {
        if (!LocalTGTabRoot.current) {
            if (modern) IconButton(close) { Icon(Icons.AutoMirrored.Filled.ArrowBack, store.t("Volver"), tint = theme.controlStrong) }
            else TGSymbolButton("<", store.t("Volver"), close)
        }
        if (modern) IconButton({ news.showSettings(true) }) {
            Icon(Icons.Filled.Settings, store.t("News settings"), tint = theme.controlStrong)
        } else TGSymbolButton("⚙", store.t("News settings"), { news.showSettings(true) })
        Box(Modifier.weight(1f), contentAlignment = Alignment.Center) {
            if (modern) {
                SingleChoiceSegmentedButtonRow(Modifier.widthIn(max = 288.dp).fillMaxWidth()) {
                    TGNews.SECTIONS.forEachIndexed { index, (value, key) ->
                        SegmentedButton(state.section == value, { store.launch { news.choose(value) } },
                            SegmentedButtonDefaults.itemShape(index, TGNews.SECTIONS.size), icon = {},
                            colors = SegmentedButtonDefaults.colors(activeContainerColor = theme.controlStrong.copy(alpha = 0.18f),
                                activeContentColor = theme.controlStrong, inactiveContainerColor = theme.panel,
                                inactiveContentColor = theme.text, activeBorderColor = theme.line, inactiveBorderColor = theme.line)) {
                            Text(store.t(key), style = theme.style(TGTextStyle.SUBHEADLINE, bold = value == state.section),
                                maxLines = 1, overflow = TextOverflow.Ellipsis)
                        }
                    }
                }
            } else {
                Row(Modifier.clip(CircleShape).background(theme.fill(theme.panel))) {
                    TGNews.SECTIONS.forEach { (value, key) ->
                        val selectedNow = value == state.section
                        TGButton(store.t(key), { store.launch { news.choose(value) } },
                            modifier = Modifier.weight(1f).semantics { selected = selectedNow }, primary = selectedNow)
                    }
                }
            }
        }
        Box(Modifier.size(48.dp), contentAlignment = Alignment.Center) {
            if (!modern) TGButton(if (expanded) "↙" else "↗", switch, symbol = if (expanded) "↙" else "↗", label = label,
                onLongClick = { menu = true }, longClickLabel = store.t("More options"))
            else {
                val ink = theme.controlStrong
                Canvas(Modifier.size(44.dp).clip(CircleShape).background(theme.panel)
                    .combinedClickable(role = Role.Button, onClickLabel = label, onClick = switch,
                        onLongClickLabel = store.t("More options"), onLongClick = { menu = true })
                    .semantics { contentDescription = label }.padding(12.dp)) {
                    val half = size.minDimension / 2f
                    val axis = if (expanded) 1f else -1f
                    val width = 1.8.dp.toPx()
                    for (sign in listOf(-1f, 1f)) {
                        val vector = Offset(sign, -sign)
                        val head = center + vector * (half * if (expanded) 0.2f else 0.94f)
                        val tail = center + vector * (half * if (expanded) 0.94f else 0.2f)
                        val step = half * sign * 0.53f * axis
                        drawLine(ink, head, tail, width, StrokeCap.Round)
                        drawLine(ink, head, head + Offset(step, 0f), width, StrokeCap.Round)
                        drawLine(ink, head, head - Offset(0f, step), width, StrokeCap.Round)
                    }
                }
            }
            if (modern) TGPlainDropdown(menu, { menu = false }) {
                item(store.t("Reload feed"), Icons.Filled.Refresh) { store.launch { news.refresh() } }
                item(store.t("Mark all as read"), TGModernIcons.Read, action = news::readAll)
                divider()
                item(store.t("Compact"), checked = !expanded) { news.expanded(false) }
                item(store.t("Expanded"), checked = expanded) { news.expanded(true) }
            } else if (menu) TGSettingList(store, false, store.t("Noticias"), listOf(
                TGSettingItem(store.t("Reload feed")) { news.refresh() },
                TGSettingItem(store.t("Mark all as read")) { news.readAll() },
                TGSettingItem(store.t("Compact"), chosen = !expanded) { news.expanded(false) },
                TGSettingItem(store.t("Expanded"), chosen = expanded) { news.expanded(true) },
            ), { menu = false })
        }
    }
}

@Composable
private fun TGNewsSearch(store: TGStore, value: String, modern: Boolean, change: (String) -> Unit) {
    val theme = LocalTGTheme.current
    val focus = LocalFocusManager.current
    val hint = store.t("Buscar")
    if (!modern) {
        TGInput(value, change, Modifier.fillMaxWidth().padding(horizontal = 12.dp, vertical = 5.dp), hint,
            action = ImeAction.Search, onAction = { focus.clearFocus() },
            trailing = if (value.isEmpty()) null else ({ TGSymbolButton("×", store.t("Cancelar"), { change("") }) }))
        return
    }
    Row(Modifier.fillMaxWidth().padding(horizontal = 14.dp, vertical = 6.dp).clip(CircleShape)
        .background(theme.panel).heightIn(min = 44.dp).padding(start = 16.dp, end = 6.dp),
        verticalAlignment = Alignment.CenterVertically) {
        Icon(Icons.Filled.Search, null, Modifier.size(20.dp), tint = theme.secondary)
        // 5.1: the field keeps its own text (tgEchoField): the feed's query comes back a frame late through the model's
        // state, and fast typing lost letters and the keyboard's composition, as Clásico's TGInput no longer does.
        val (field, edit) = tgEchoField(value, change)
        BasicTextField(field, edit, Modifier.weight(1f).padding(horizontal = 8.dp, vertical = 10.dp)
            .semantics { contentDescription = hint }, singleLine = true,
            textStyle = theme.style(TGTextStyle.BODY), cursorBrush = SolidColor(theme.controlStrong),
            keyboardOptions = KeyboardOptions(imeAction = ImeAction.Search),
            keyboardActions = KeyboardActions(onSearch = { focus.clearFocus() }), decorationBox = { inner ->
                Box { if (field.text.isEmpty()) Text(hint, style = theme.style(TGTextStyle.BODY, color = theme.secondary, brush = theme.secondaryBrush)); inner() }
            })
        if (value.isNotEmpty()) IconButton({ change("") }) {
            Icon(Icons.Filled.Close, store.t("Cancelar"), tint = theme.controlStrong)
        }
    }
}

/** Ignore one-finger scrolls. A pinch changes mode at most once until both fingers are lifted. */
private fun Modifier.newsPinch(news: TGNews, format: TGNewsFormat) = pointerInput(news, format) {
    awaitEachGesture {
        awaitFirstDown(requireUnconsumed = false, pass = PointerEventPass.Initial)
        var zoom = 1f
        var applied = false
        do {
            val event = awaitPointerEvent(PointerEventPass.Initial)
            if (event.changes.count { it.pressed } >= 2) {
                zoom *= event.calculateZoom()
                if (!applied && (zoom > 1.15f || zoom < 0.85f)) {
                    applied = true
                    val expanded = zoom > 1f
                    if (news.state.value.settings.expanded != expanded) {
                        format.pinchY = event.calculateCentroid().y
                        news.expanded(expanded)
                    }
                }
                event.changes.forEach { it.consume() }
            }
        } while (event.changes.any { it.pressed })
    }
}

/** Both layouts and the preview use the local chat or the palette shipped with
 * the post. Never fetch channel details while scrolling recommendations. */
private fun TGTheme.newsChannelStyle(store: TGStore, chat: TGChat, post: TGNewsPost,
                                     modern: Boolean, preview: Boolean = false): androidx.compose.ui.text.TextStyle {
    val channel = if (!presentation.newsPeerColors) null else {
        val style = store.peerPalette.apply(chat.peerStyle).nameColor(dark)
            ?: store.peerPalette.apply(post.peerStyle).nameColor(dark)
        style ?: TGPeerStyle(color = chat.color ?: post.color ?: chat.palette(true)).nameColor(dark)
    }
    val tint = channel ?: strong
    val gradient = if (channel == null) accentPaint?.brush else null
    return if (modern) style(if (preview) TGTextStyle.HEADLINE else TGTextStyle.SUBHEADLINE,
        bold = true, color = tint, brush = gradient)
    else small(if (preview) 1f else 0.95f, tint, bold = true, brush = gradient)
}

@Composable
private fun TGNewsRow(store: TGStore, news: TGNews, post: TGNewsPost, progress: State<Float>, actions: TGNewsActions, modern: Boolean) {
    val theme = LocalTGTheme.current
    val more = store.t("More like this")
    val less = store.t("Less like this")
    var shift by remember { mutableFloatStateOf(0f) }
    // Read pixels in the layer only. Recompose at the two reveal boundaries, not on every frame.
    val direction by remember { derivedStateOf { shift.compareTo(0f) } }
    val settle = rememberCoroutineScope()
    val hold = { actions.preview(post) }
    val chat = news.chat(post)
    val color = if (modern) theme.controlStrong else theme.strong
    val thumbnail = rememberNewsThumbnail(news, post)
    var original by rememberSaveable { mutableStateOf(false) }
    var full by rememberSaveable { mutableStateOf(false) }
    Column(Modifier.fillMaxWidth()) {
        Box(Modifier.fillMaxWidth().clipToBounds().semantics {
            customActions = listOf(
                CustomAccessibilityAction(more) { news.more(post); true },
                CustomAccessibilityAction(less) { news.less(post); true },
            )
        }.pointerInput(news, post, theme.presentation.swipeScale, theme.reduceMotion) {
            val threshold = 72.dp.toPx() * theme.presentation.swipeScale
            awaitEachGesture {
                val first = awaitFirstDown(requireUnconsumed = false, pass = PointerEventPass.Initial)
                var dragging = false
                try {
                    while (true) {
                        val event = awaitPointerEvent(PointerEventPass.Initial)
                        val point = event.changes.singleOrNull()?.takeIf { it.id == first.id && !it.isConsumed } ?: break
                        val delta = point.position - first.position
                        if (!dragging && delta.getDistance() > viewConfiguration.touchSlop) {
                            if (abs(delta.y) >= abs(delta.x)) break
                            dragging = true
                            settle.coroutineContext[kotlinx.coroutines.Job]?.children?.forEach { it.cancel() }
                        }
                        if (dragging) {
                            point.consume()
                            shift = delta.x.coerceIn(-threshold * 1.65f, threshold * 1.65f)
                        }
                        if (!point.pressed) {
                            // A tap on the settling row must never repeat the previous recommendation.
                            if (!dragging) break
                            if (shift >= threshold) news.more(post)
                            if (shift <= -threshold) news.less(post)
                            break
                        }
                    }
                } finally {
                    // 5.1: back from where the finger left it, with the theme's spring (it jumped back at once).
                    val from = shift
                    if (dragging && from != 0f) {
                        if (theme.reduceMotion) shift = 0f
                        else settle.launch {
                            androidx.compose.animation.core.animate(from, 0f, animationSpec = theme.spring()) { value, _ ->
                                shift = if (from > 0f) value.coerceAtLeast(0f) else value.coerceAtMost(0f)
                            }
                        }
                    }
                }
            }
        }) {
            if (direction != 0) {
                val right = direction > 0
                // 5.1: the finger's shift is on screen, not in the layout's direction: in right-to-left layouts the
                // hint showed on the side the post covered.
                // Keep the post as the sole source of row height, including at large font scales.
                Box(Modifier.matchParentSize(), contentAlignment = if (right) androidx.compose.ui.AbsoluteAlignment.CenterLeft else androidx.compose.ui.AbsoluteAlignment.CenterRight) {
                    Column(Modifier.padding(6.dp).width(100.dp).clip(RoundedCornerShape(15.dp))
                        .background(color.copy(alpha = 0.13f)).padding(8.dp),
                        horizontalAlignment = Alignment.CenterHorizontally) {
                        Text(if (right) "👍" else "👎")
                        Text(if (right) more else less, textAlign = TextAlign.Center, maxLines = 2,
                            overflow = TextOverflow.Ellipsis,
                            style = if (modern) theme.style(TGTextStyle.CAPTION, color = color) else theme.small(0.8f, color))
                    }
                }
            }
            TGNewsPostLayout(progress, Modifier.fillMaxWidth().graphicsLayer { translationX = shift }
                .then(if (modern || direction != 0) Modifier.tgBackground(theme) else Modifier)
                .combinedClickable(onClickLabel = store.t("Abrir publicación"), onClick = { actions.open(post) }, onLongClick = hold)
                .padding(horizontal = 13.dp, vertical = 11.dp),
                avatar = {
                    Box(Modifier.combinedClickable(onClick = { actions.channel(post) }, onLongClick = hold)) {
                        val shown = if (chat.photo == null) chat.copy(photo = "") else chat
                        if (modern) TGModernChatAvatar(store, shown, 36.dp) else TGChatAvatar(store, shown, 36.dp)
                    }
                },
                header = { expanded ->
                    Row(Modifier.fillMaxWidth().combinedClickable(onClick = { actions.channel(post) }, onLongClick = hold),
                        verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(5.dp)) {
                        Text(chat.name, Modifier.weight(1f), maxLines = 1, overflow = TextOverflow.Ellipsis,
                            style = theme.newsChannelStyle(store, chat, post, modern))
                        if (post.unread) Box(Modifier.size(6.dp).clip(CircleShape).background(color))
                        if (expanded && post.views > 0) {
                            val count = post.views.toString()
                            Row(Modifier.clipToBounds().layout { child, constraints ->
                                val countLabel = child.measure(constraints)
                                layout((countLabel.width * progress.value).roundToInt(), countLabel.height) {
                                    countLabel.placeRelative(0, 0)
                                }
                            }, verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(5.dp)) {
                                Icon(TGModernIcons.Eye, store.t("{count} views").replace("{count}", count), Modifier.size(14.dp), tint = theme.muted)
                                Text(count, style = theme.small(0.78f, theme.muted))
                            }
                        }
                        if (post.date > 0) {
                            val stamp = post.date.toLong()
                            val time = if (modern) TGModernChatTime.short(stamp) else TGChatTime.short(stamp)
                            Text(time, Modifier.widthIn(max = 96.dp).semantics { contentDescription = news.date(post) },
                                maxLines = 1, overflow = TextOverflow.Ellipsis,
                                style = if (modern) theme.style(TGTextStyle.CAPTION, color = theme.secondary, brush = theme.secondaryBrush) else theme.small(0.78f, theme.muted))
                        }
                    }
                },
                thumbnail = { if (thumbnail != null) TGNewsMedia(store, news, post, modern, thumbnail, progress, hold) },
                caption = { expanded ->
                    if (thumbnail == null) TGNewsMedia(store, news, post, modern, null)
                    var truncated by remember { mutableStateOf(false) }
                    val text = if (original) post.original.ifEmpty { post.text } else post.text
                    if (text.isNotBlank()) Text(text, style = if (modern) theme.style(TGTextStyle.BODY) else theme.small(1f, theme.text, brush = theme.textBrush),
                        textAlign = theme.presentation.newsAlign.text, modifier = Modifier.tgAlignedWidth(theme.presentation.newsAlign),
                        maxLines = if (!expanded) 3 else if (full) Int.MAX_VALUE else 10,
                        overflow = TextOverflow.Ellipsis, onTextLayout = { truncated = it.hasVisualOverflow })
                    if (expanded && !full && truncated) TGNewsButton(store.t("Show more"), modern) { full = true }
                    if (post.original.isNotBlank()) TGNewsButton(store.t(if (original) "Show translation" else "Show original"), modern) {
                        original = !original
                    }
                    if (expanded) post.link?.let { link ->
                        Column(Modifier.fillMaxWidth().clip(RoundedCornerShape(9.dp)).background(color.copy(alpha = 0.08f))
                            .combinedClickable(onClick = { actions.openLink(link.url) }, onLongClick = hold).padding(10.dp)) {
                            Text(link.site.ifBlank { link.url }, style = theme.small(0.85f, color), maxLines = 1, overflow = TextOverflow.Ellipsis)
                            if (link.title.isNotBlank()) Text(link.title, style = theme.small(0.95f, theme.text, bold = true, brush = theme.textBrush))
                            if (link.summary.isNotBlank()) Text(link.summary, style = theme.small(0.9f, theme.text, brush = theme.textBrush),
                                maxLines = 4, overflow = TextOverflow.Ellipsis)
                        }
                    }
                })
        }
        TGEditDivider(modern)
    }
}

/** Only the caption needs two different line wraps during the move. Measure each at its final
 * width so long messages do not reflow on every frame. The avatar, title and media
 * stay in the same composition and the list sees the interpolated row height. */
@Composable
private fun TGNewsPostLayout(progress: State<Float>, modifier: Modifier, avatar: @Composable () -> Unit,
                             header: @Composable (Boolean) -> Unit, thumbnail: @Composable () -> Unit,
                             caption: @Composable (Boolean) -> Unit) {
    val compact by remember(progress) { derivedStateOf { progress.value < 1f } }
    val expanded by remember(progress) { derivedStateOf { progress.value > 0f } }
    Layout(modifier = if (compact && expanded) modifier.clipToBounds() else modifier, content = {
        avatar()
        header(expanded)
        Column(if (expanded) Modifier.clearAndSetSemantics {} else Modifier,
            verticalArrangement = Arrangement.spacedBy(5.dp)) { if (compact) caption(false) }
        Column(verticalArrangement = Arrangement.spacedBy(5.dp)) { if (expanded) caption(true) }
        thumbnail()
    }) { children, constraints ->
        val t = progress.value
        val width = constraints.maxWidth
        val gap = 5.dp.roundToPx()
        val margin = 10.dp.roundToPx()
        val small = 21.dp.roundToPx()
        val face = children[0].measure(Constraints(maxWidth = width))
        val inset = (face.width + margin).coerceAtMost(width)
        val media = children.getOrNull(4)
        val square = if (media == null) 0 else 78.dp.roundToPx().coerceAtMost(width)
        val compactWidth = if (media == null) width else (width - square - margin).coerceAtLeast(0)
        val expandedWidth = width - inset
        val titleX = lerp(small + gap, inset, t)
        val title = children[1].measure(Constraints.fixedWidth((lerp(compactWidth, width, t) - titleX).coerceAtLeast(0)))
        val short = children[2].measure(Constraints(maxWidth = compactWidth))
        val long = children[3].measure(Constraints(maxWidth = expandedWidth))
        val photoHeight = if (media == null) 0 else {
            val ratio = (media.layoutId as? TGNewsThumbnail)?.heightPerWidth
            ratio?.let { (expandedWidth * it).roundToInt().coerceAtMost(320.dp.roundToPx()) } ?: 180.dp.roundToPx()
        }
        val photo = media?.measure(Constraints.fixed(lerp(square, expandedWidth, t), lerp(square, photoHeight, t)))
        val headerHeight = maxOf(small, title.height)
        val photoY = title.height + gap
        val shortY = headerHeight + gap
        val longY = if (photo == null) photoY else photoY + photoHeight + gap
        val shortHeight = maxOf(square, if (short.height > 0) shortY + short.height else headerHeight)
        val longHeight = maxOf(face.height, if (long.height > 0) longY + long.height else longY - gap)
        layout(width, lerp(shortHeight, longHeight, t)) {
            val x = lerp(0, inset, t)
            val y = lerp(shortY, longY, t)
            if (t == 0f) short.placeRelative(x, y)
            else if (t == 1f) long.placeRelative(x, y)
            else {
                short.placeRelativeWithLayer(x, y) { alpha = 1f - t }
                long.placeRelativeWithLayer(x, y) { alpha = t }
            }
            title.placeRelative(titleX, lerp((headerHeight - title.height) / 2, 0, t))
            val side = lerp(small, face.width, t)
            face.placeRelativeWithLayer((side - face.width) / 2, lerp((headerHeight - face.height) / 2, 0, t)) {
                scaleX = side.toFloat() / face.width.coerceAtLeast(1)
                scaleY = scaleX
            }
            photo?.placeRelative(width - photo.width, lerp(0, photoY, t))
        }
    }
}

@Composable
private fun TGNewsButton(text: String, modern: Boolean, enabled: Boolean = true, action: () -> Unit) {
    val theme = LocalTGTheme.current
    if (modern) TextButton(action, enabled = enabled) {
        Text(text, style = theme.style(TGTextStyle.SUBHEADLINE, color = if (enabled) theme.controlStrong else theme.muted))
    } else TGButton(text, action, enabled = enabled)
}

@Composable
private fun TGNewsRemoved(store: TGStore, news: TGNews, hidden: TGNewsRemoval, modern: Boolean) {
    val theme = LocalTGTheme.current
    Column(Modifier.fillMaxWidth().padding(10.dp).clip(RoundedCornerShape(16.dp))
        .background(theme.fill(theme.panel)).padding(12.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Text(store.t("Post hidden. Anything else?"), Modifier.weight(1f),
                style = if (modern) theme.style(TGTextStyle.HEADLINE, bold = true, color = theme.title, brush = theme.titleBrush) else theme.small(1f, theme.title, brush = theme.titleBrush))
            TGNewsButton(store.t("Undo"), modern) { news.undo(hidden) }
        }
        val hideChannel = store.t("Don't show posts from {channel}").replace("{channel}", news.chat(hidden.post).name)
        val hide = { news.commit(hidden, channel = true) }
        if (modern) TGNewsButton(hideChannel, true, action = hide)
        else {
            // Channel titles can be long. Keep the whole name visible even with the bracketed controls.
            val brackets = theme.presentation.controls == "brackets"
            Row(Modifier.heightIn(min = theme.presentation.buttonHeight.dp).clip(theme.buttonShape)
                .clickable(role = Role.Button, onClick = hide).padding(horizontal = theme.emDp(0.35f), vertical = 4.dp),
                verticalAlignment = Alignment.CenterVertically) {
                if (brackets) Text("[ ", style = theme.small(1f, theme.muted))
                Text(hideChannel, Modifier.weight(1f, fill = false), style = theme.small(1f, theme.control, brush = theme.controlBrush))
                if (brackets) Text(" ]", style = theme.small(1f, theme.muted))
            }
        }
        TGNewsButton(store.t("Don't show posts like this"), modern) { news.commit(hidden) }
    }
}

@Composable
private fun TGNewsInterests(store: TGStore, news: TGNews, state: TGNews.State, modern: Boolean) {
    val theme = LocalTGTheme.current
    val settings = state.settings
    Column(Modifier.fillMaxWidth().padding(vertical = 14.dp, horizontal = 10.dp), horizontalAlignment = Alignment.CenterHorizontally) {
        Text(store.t("What interests you?"), textAlign = TextAlign.Center,
            style = if (modern) theme.style(TGTextStyle.HEADLINE, bold = true, color = theme.title, brush = theme.titleBrush) else theme.small(1f, theme.title, bold = true, brush = theme.titleBrush))
        FlowRow(Modifier.fillMaxWidth().padding(top = 8.dp),
            horizontalArrangement = Arrangement.spacedBy(7.dp, Alignment.CenterHorizontally)) {
            settings.categories.forEach { category ->
                val chosen = category.id in settings.selected
                val click: () -> Unit = {
                    val next = if (chosen) settings.selected - category.id else settings.selected + category.id
                    news.set("selected", JSONArray(next.toList()))
                }
                if (modern) FilterChip(chosen, click, enabled = !state.saving, shape = CircleShape,
                    label = { Text(category.title) }, leadingIcon = {
                        if (category.document.isNotEmpty()) TGStickerImage(store, category.document, category.emoji, 20.dp)
                        else if (category.emoji.isNotEmpty()) Text(category.emoji)
                    })
                else TGButton((category.emoji + " " + category.title).trim(), click, primary = chosen,
                    enabled = !state.saving, modifier = Modifier.padding(vertical = 3.dp).semantics { selected = chosen })
            }
        }
    }
}

/** A channel peek does not enter the chat, advance its history, or emit read receipts. */
@Composable
private fun TGNewsPreview(store: TGStore, news: TGNews, post: TGNewsPost, actions: TGNewsActions, modern: Boolean, gone: () -> Unit) {
    val theme = LocalTGTheme.current
    val sheet = rememberModalBottomSheetState(skipPartiallyExpanded = true)
    var posts by remember(post.key) { mutableStateOf(news.fallbackPreview(post)) }
    // 5.1: one action per peek. A quick second tap ran it twice before the sheet went: «Less like this» twice hid the
    // post for good, without the chance to undo it.
    var acted by remember(post.key) { mutableStateOf(false) }
    val act: (() -> Unit) -> Unit = { work ->
        if (!acted) {
            acted = true
            gone()
            work()
        }
    }
    LaunchedEffect(post.key) {
        val recent = news.preview(post)
        if (recent.isNotEmpty()) posts = (recent + post).distinctBy { it.id }.sortedBy { it.id }
    }
    val content: @Composable androidx.compose.foundation.layout.ColumnScope.() -> Unit = {
        val chat = news.chat(post)
        Row(Modifier.fillMaxWidth().clickable(role = Role.Button) { act { actions.channel(post) } }.padding(horizontal = 16.dp, vertical = 6.dp),
            verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            val shown = if (chat.photo == null) chat.copy(photo = "") else chat
            if (modern) TGModernChatAvatar(store, shown, 36.dp) else TGChatAvatar(store, shown, 36.dp)
            Text(chat.name, Modifier.weight(1f), style = theme.newsChannelStyle(store, chat, post, modern, preview = true))
            if (modern) Icon(Icons.AutoMirrored.Filled.KeyboardArrowRight, null, tint = theme.secondary)
            else Text(">", style = theme.small(1f, theme.strong))
        }
        LazyColumn(Modifier.fillMaxWidth().weight(1f, fill = false).heightIn(max = 340.dp)
            .tgBackground(theme), reverseLayout = true, contentPadding = PaddingValues(12.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp)) {
            posts.asReversed().forEach { row ->
                item(row.key) {
                    Column(verticalArrangement = Arrangement.spacedBy(3.dp)) {
                        TGNewsMedia(store, news, row, modern)
                        val message: @Composable () -> Unit = {
                            if (modern) TGModernBubble(row.text, false, row.date.toLong(), store = store)
                            else if (row.text.isNotEmpty()) Text(row.text, style = theme.small(1f, theme.text, brush = theme.textBrush),
                                textAlign = theme.presentation.newsAlign.text, modifier = Modifier.tgAlignedWidth(theme.presentation.newsAlign))
                        }
                        if (row.protected) message() else SelectionContainer { message() }
                        if (!modern) Text(news.date(row), style = theme.small(0.75f, theme.muted))
                    }
                }
            }
        }
        Column(Modifier.fillMaxWidth().padding(horizontal = 18.dp, vertical = 8.dp)) {
            val buttons = TGEditableMenu().apply {
                row("more").item("👍 " + store.t("More like this")) { act { news.more(post) } }
                row("less").item("👎 " + store.t("Less like this")) { act { news.less(post) } }
                if (!post.protected) row("share").item(store.t("Compartir")) { act { news.share(post) } }
            }.ordered(theme.presentation.menu(TGActionMenu.News))
            buttons.forEachIndexed { index, button ->
                if (index > 0) TGEditDivider(modern)
                TGNewsButton(button.text, modern, action = button.action)
            }
        }
    }
    val title = store.t("Noticias")
    if (modern) TGToolModernSheet(sheet, title, store.t("Cancelar"), gone, gone, content = content)
    else TGSheet(gone, sheet, title, content)
}

private enum class TGNewsPanel(val title: String) {
    MAIN("News settings"), INTERESTS("Interests"), LANGUAGES("Do not translate posts in"),
    FOLDERS("Channels from folders"), HIDDEN("Hidden channels"),
}

@Composable
private fun TGNewsSettingLink(label: String, value: String, modern: Boolean, click: () -> Unit) {
    val theme = LocalTGTheme.current
    Row(Modifier.fillMaxWidth().heightIn(min = 50.dp).clickable(role = Role.Button, onClick = click)
        .padding(vertical = 8.dp), verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(7.dp)) {
        Text(label, Modifier.weight(1f), style = if (modern) theme.style(TGTextStyle.BODY) else theme.small(1f, theme.text, brush = theme.textBrush))
        if (value.isNotEmpty()) Text(value, Modifier.widthIn(max = 145.dp), maxLines = 2,
            overflow = TextOverflow.Ellipsis, style = if (modern) theme.style(TGTextStyle.SUBHEADLINE, color = theme.secondary, brush = theme.secondaryBrush)
            else theme.small(0.88f, theme.muted))
        if (modern) Icon(Icons.AutoMirrored.Filled.KeyboardArrowRight, null, tint = theme.secondary)
        else Text(">", style = theme.small(1f, theme.strong))
    }
}

/** Shared by Settings and the News tab, both pointing at the active account's feed model. */
@Composable
internal fun TGNewsSettingsScreen(store: TGStore, modern: Boolean, onGone: () -> Unit) {
    val account by store.rememberShell { it.account }
    val news = remember(account) { TGNews.feed(store) }
    val state by key(news) { news.state.collectAsState() }
    val settings = state.settings
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    var panel by rememberSaveable(news) { mutableStateOf(TGNewsPanel.MAIN) }
    var language by remember { mutableStateOf(false) }
    val languages = store.conversation.translationLanguages
    val back = { if (panel == TGNewsPanel.MAIN) onGone() else panel = TGNewsPanel.MAIN }
    LaunchedEffect(news) { news.syncSettings(details = true) }
    Dialog(back, properties = DialogProperties(usePlatformDefaultWidth = false)) {
        val page: @Composable () -> Unit = {
            Column(Modifier.fillMaxSize().tgBackground(theme)) {
                Row(Modifier.fillMaxWidth().tgPanel(theme, theme.fill(theme.bar)).heightIn(min = 56.dp).padding(horizontal = 10.dp),
                    verticalAlignment = Alignment.CenterVertically) {
                    if (modern) IconButton(back) { Icon(Icons.AutoMirrored.Filled.ArrowBack, store.t("Volver"), tint = theme.controlStrong) }
                    else TGSymbolButton("<", store.t("Volver"), back)
                    Text(store.t(panel.title), Modifier.weight(1f).padding(horizontal = 8.dp).tgHeading(),
                        style = if (modern) theme.style(TGTextStyle.HEADLINE, bold = true, color = theme.title, brush = theme.titleBrush) else theme.small(1f, theme.title, bold = true, brush = theme.titleBrush))
                    if (state.saving) CircularProgressIndicator(Modifier.size(18.dp), color = theme.strong, strokeWidth = 2.dp)
                }
                state.settingsError?.let { problem ->
                    Row(Modifier.fillMaxWidth().padding(horizontal = 14.dp), verticalAlignment = Alignment.CenterVertically) {
                        Text(problem, Modifier.weight(1f), style = theme.small(0.9f, theme.text, brush = theme.textBrush))
                        TGNewsButton(store.t("Reintentar"), modern) { scope.launch { news.syncSettings(details = true) } }
                    }
                }
                key(panel) {
                    if (panel == TGNewsPanel.HIDDEN) TGNewsHiddenList(store, news, modern)
                    else if (!settings.details) {
                        if (state.settingsError == null) Box(Modifier.fillMaxSize()) {
                            TGEmpty(store.t("Cargando..."), busy = true)
                        }
                    } else Column(Modifier.fillMaxWidth().verticalScroll(rememberScrollState()).padding(14.dp)) {
                        when (panel) {
                            TGNewsPanel.MAIN -> {
                                if (settings.categories.isNotEmpty()) TGEditSection(modern, null) {
                                    val selected = settings.categories.filter { it.id in settings.selected }.joinToString(", ") { it.title }
                                    TGNewsSettingLink(store.t("Interests"), selected, modern) {
                                        panel = TGNewsPanel.INTERESTS
                                    }
                                }
                                TGEditSection(modern, null) {
                                    TGComposeToggle(store.t("Translate posts"), settings.translateTo.isNotEmpty(), {
                                        val target = store.conversation.translationTarget
                                        when {
                                            !it -> news.set("translate_to", "")
                                            target == null -> language = true
                                            else -> news.set("translate_to", target)
                                        }
                                    }, modern, !state.saving)
                                    if (settings.translateTo.isNotEmpty()) {
                                        TGEditDivider(modern)
                                        TGNewsSettingLink(store.t("Idioma"), languages.find { it.first == settings.translateTo }?.second
                                            ?: settings.translateTo, modern) { language = true }
                                    }
                                    TGEditDivider(modern)
                                    val skipped = settings.excludedLanguages.joinToString(", ") { code ->
                                        languages.find { it.first == code }?.second ?: code
                                    }
                                    TGNewsSettingLink(store.t("Do not translate posts in"), skipped, modern) {
                                        panel = TGNewsPanel.LANGUAGES
                                    }
                                }
                                TGEditSection(modern, null) {
                                    TGComposeToggle(store.t("Include archived channels"), settings.includeArchived,
                                        { news.set("include_archived", it) }, modern, !state.saving)
                                    TGEditDivider(modern)
                                    val folders = if (settings.folderIds.isEmpty()) store.t("All folders")
                                        else settings.folders.filter { it.id in settings.folderIds }.joinToString(", ") { it.title }
                                    TGNewsSettingLink(store.t("Channels from folders"), folders, modern) { panel = TGNewsPanel.FOLDERS }
                                    TGEditDivider(modern)
                                    TGNewsSettingLink(store.t("Hidden channels"), "", modern) { panel = TGNewsPanel.HIDDEN }
                                }
                            }
                            TGNewsPanel.INTERESTS -> TGNewsInterests(store, news, state, modern)
                            TGNewsPanel.LANGUAGES -> TGEditSection(modern, null) {
                                val all = languages + (settings.excludedLanguages - languages.map { it.first }.toSet()).map { it to it }
                                all.forEachIndexed { index, (code, name) ->
                                    if (index > 0) TGEditDivider(modern)
                                    TGComposeToggle(name, code in settings.excludedLanguages, { add ->
                                        val next = if (add) settings.excludedLanguages + code else settings.excludedLanguages - code
                                        news.set("skip_languages", JSONArray(next.toList()))
                                    }, modern, !state.saving)
                                }
                            }
                            TGNewsPanel.FOLDERS -> TGEditSection(modern, null) {
                                TGComposeToggle(store.t("All folders"), settings.folderIds.isEmpty(),
                                    { news.set("folder_ids", JSONArray()) }, modern, !state.saving && settings.folderIds.isNotEmpty())
                                settings.folders.forEach { folder ->
                                    TGEditDivider(modern)
                                    TGComposeToggle(folder.title, folder.id in settings.folderIds, { add ->
                                        val next = if (add) settings.folderIds + folder.id else settings.folderIds - folder.id
                                        news.set("folder_ids", JSONArray(next.toList()))
                                    }, modern, !state.saving)
                                }
                            }
                            TGNewsPanel.HIDDEN -> Unit
                        }
                    }
                }
            }
        }
        if (modern) TGModernMaterial { page() } else page()
        if (language) TGSettingList(store, modern, store.t("Idioma"), languages.map { (code, name) ->
            TGSettingItem(name, chosen = code == settings.translateTo) { news.change("translate_to", code) }
        }, { language = false }, search = true)
    }
}

@Composable
private fun TGNewsHiddenList(store: TGStore, news: TGNews, modern: Boolean) {
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    var query by remember { mutableStateOf("") }
    var offset by remember(query) { mutableStateOf("") }
    var results by remember(query) { mutableStateOf(TGNewsHidden(emptyList(), "")) }
    var pending by remember(query) { mutableStateOf(true) }
    var error by remember(query) { mutableStateOf(false) }
    var retry by remember { mutableIntStateOf(0) }
    var restoring by remember { mutableStateOf<Long?>(null) }
    LaunchedEffect(query, offset, retry) {
        pending = true
        error = false
        if (query.isNotBlank() && offset.isEmpty()) delay(300)
        val page = news.hidden(offset, query.trim())
        if (page == null) error = true
        else results = TGNewsHidden((results.channels + page.channels).distinctBy { it.id }, page.next)
        pending = false
    }
    TGNewsSearch(store, query, modern) { query = it }
    LazyColumn(Modifier.fillMaxSize(), contentPadding = PaddingValues(12.dp)) {
        results.channels.forEach { channel ->
            item(channel.id) {
                Row(Modifier.fillMaxWidth().heightIn(min = 56.dp), verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(9.dp)) {
                    if (modern) TGModernChatAvatar(store, channel, 36.dp) else TGChatAvatar(store, channel, 36.dp)
                    Text(channel.name, Modifier.weight(1f), style = if (modern) theme.style(TGTextStyle.BODY) else theme.small(1f, theme.text, brush = theme.textBrush))
                    TGNewsButton(store.t("Show channel"), modern, restoring == null && !pending) {
                        restoring = channel.id
                        scope.launch {
                            try {
                                if (news.restore(channel.id)) results = results.copy(channels = results.channels.filter { it.id != channel.id })
                            } finally { restoring = null }
                        }
                    }
                }
                TGEditDivider(modern)
            }
        }
        item {
            Box(Modifier.fillMaxWidth().padding(12.dp), contentAlignment = Alignment.Center) {
                when {
                    pending -> TGEmpty(store.t("Cargando..."), busy = true)
                    error -> TGNewsButton(store.t("Reintentar"), modern) { retry++ }
                    results.next.isNotEmpty() -> TGNewsButton(store.t("Cargar más"), modern) { offset = results.next }
                    results.channels.isEmpty() -> Text(store.t(if (query.isBlank()) "No hidden channels" else "Sin resultados."),
                        style = theme.small(0.9f, theme.muted))
                }
            }
        }
    }
}
