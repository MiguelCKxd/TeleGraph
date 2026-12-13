// 4.0 phase 3r: «Noticias» drawn in both designs (news.js view): «Añadidos» and «Para ti» as tabs, the posts
// one under another with their channel, date, text and picture, and «Cargar más» at the end. TeleGraph's bar,
// framed tabs and dashed rows in «Clásico»; Material's bar, a segmented row and cards in «Moderno», which also
// refreshes with a pull. The model is TGNews.kt; as native/ios/App/TGNewsViews.swift.
package org.tgas.nativeui

import androidx.compose.foundation.Image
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
import androidx.compose.foundation.lazy.LazyListState
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.selection.SelectionContainer
import androidx.compose.material.icons.Icons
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
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.key
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.produceState
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.runtime.snapshotFlow
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.draw.blur
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.launch

/** «Noticias»: [openPost] goes to a channel at one of its messages, [close] back to the list of chats. */
@Composable
internal fun TGNewsScreen(store: TGStore, modern: Boolean, openPost: (TGChat, Long) -> Unit, close: () -> Unit) {
    val shell by store.state.collectAsState()
    // Another account has other news: the model starts again.
    val news = remember(shell.account) { TGNews.feed(store) }
    val state by news.state.collectAsState()
    val links = rememberLinkOpener()
    LaunchedEffect(news) { news.appear() }
    // 4.0.2: what the held «News» tab asks for.
    LaunchedEffect(news) {
        tgNewsCommands.collect { command -> if (command == "refresh") news.refresh() else news.choose(command) }
    }
    val actions = TGNewsActions(
        open = { post -> openPost(news.chat(post), post.id) },
        openAd = { ad -> news.openAd(ad, links) },
        load = { store.launch { news.load(news.state.value.section) } },
    )
    if (modern) TGModernNews(store, news, state, actions, close) else TGClassicNews(store, news, state, actions, close)
    state.question?.let { question ->
        key(question) { TGSettingQuestion(store, modern, question.text, question.danger, question.action) { news.answered() } }
    }
}

private class TGNewsActions(val open: (TGNewsPost) -> Unit, val openAd: (TGNewsAd) -> Unit, val load: () -> Unit)

/** A sponsored post wholly inside the feed counts as seen (news.js inspectAds). */
@Composable
private fun TGNewsAdWatch(list: LazyListState, news: TGNews, page: TGNewsPage) {
    val items by rememberUpdatedState(page.items)
    LaunchedEffect(list, news) {
        snapshotFlow {
            val info = list.layoutInfo
            info.visibleItemsInfo.filter { item ->
                item.offset >= info.viewportStartOffset && item.offset + item.size <= info.viewportEndOffset
            }.mapNotNull { it.key as? String }.filter { it.startsWith("ad") }
        }.collect { keys ->
            keys.forEach { shown -> (items.firstOrNull { it.key == shown } as? TGNewsItem.Ad)?.let { news.adShown(it.ad) } }
        }
    }
}

/** The picture of a post, or what is attached in words («[Foto]», «Vídeo»…). */
@Composable
private fun TGNewsMedia(store: TGStore, news: TGNews, post: TGNewsPost, modern: Boolean) {
    val theme = LocalTGTheme.current
    val url = news.thumbnail(post)
    val label = post.mediaLabel?.let { store.t(it) }
    if (url == null) {
        if (label != null) {
            Text(if (modern) label else "[$label]", style = if (modern) theme.style(TGTextStyle.SUBHEADLINE, color = theme.secondary)
                else theme.small(0.9f, theme.muted))
        }
        return
    }
    val picture by produceState(mediaCache.get(url), url) {
        if (value == null) value = fetchImage(url)?.also { mediaCache.put(url, it) }
    }
    val shape = if (modern) RoundedCornerShape(10.dp) else theme.buttonShape
    // 4.0.2: a tap opens it in the viewer, as in the chat.
    var viewer by remember { mutableStateOf<TGViewerRequest?>(null) }
    viewer?.let { request -> TGViewer(store, request, modern) { viewer = null } }
    Box(Modifier.fillMaxWidth().heightIn(max = 320.dp).clip(shape)
        .clickable(role = Role.Button, onClickLabel = label ?: store.t("Foto")) { viewer = news.viewer(post) }
        .semantics { contentDescription = label ?: store.t("Foto") },
        contentAlignment = Alignment.Center) {
        val image = picture
        // 4.1: Telegram's blurred preview while the picture loads, instead of an empty box.
        val preview = remember(post.preview) {
            post.preview?.let { text ->
                runCatching {
                    val bytes = android.util.Base64.decode(text, android.util.Base64.DEFAULT)
                    android.graphics.BitmapFactory.decodeByteArray(bytes, 0, bytes.size)?.asImageBitmap()
                }.getOrNull()
            }
        }
        if (image == null && preview != null) {
            Image(preview, null, contentScale = ContentScale.FillWidth, modifier = Modifier.fillMaxWidth().blur(6.dp))
        } else if (image == null) {
            Box(Modifier.fillMaxWidth().height(180.dp).background(if (modern) theme.panel else theme.line.copy(alpha = 0.4f)))
        } else {
            Image(image, null, contentScale = ContentScale.FillWidth, modifier = Modifier.fillMaxWidth())
        }
        if (post.video) {
            if (modern) {
                Icon(Icons.Filled.PlayArrow, null, tint = Color.White,
                    modifier = Modifier.size(48.dp).background(Color.Black.copy(alpha = 0.45f), CircleShape).padding(10.dp))
            } else {
                Text("▶", color = Color.White, fontSize = theme.ems(1.4f))
            }
        }
    }
}

// ---- Clásico

@Composable
private fun TGClassicNews(store: TGStore, news: TGNews, state: TGNews.State, actions: TGNewsActions, close: () -> Unit) {
    val theme = LocalTGTheme.current
    val page = state.page
    var details by rememberSaveable { mutableStateOf(setOf<String>()) }
    Box(Modifier.fillMaxSize()) {
        TGBackdrop(store)
        Column(Modifier.fillMaxSize()) {
            TGBar {
                // 4.0.1: a bottom tab's base has no way back.
                if (!LocalTGTabRoot.current) TGSymbolButton("<", store.t("Volver"), close)
                TGBarTitle(store.t("Noticias"))
                TGSymbolButton("↻", store.t("Actualizar"), { store.launch { news.refresh() } })
            }
            TGTabs(store, TGNews.SECTIONS, { it == state.section }) { store.launch { news.choose(it) } }
            key(state.section) {
                val list = rememberLazyListState()
                TGNewsAdWatch(list, news, page)
                LazyColumn(Modifier.fillMaxSize(), list, contentPadding = PaddingValues(bottom = theme.emDp(2f))) {
                    page.items.forEach { item ->
                        item(item.key) {
                            when (item) {
                                is TGNewsItem.Post -> TGClassicNewsPost(store, news, item.post, actions)
                                is TGNewsItem.Ad -> TGClassicNewsAd(store, news, item.ad, item.ad.id in details, actions) {
                                    details = if (item.ad.id in details) details - item.ad.id else details + item.ad.id
                                }
                            }
                        }
                    }
                    // No key: the list keeps its place by the first item shown, and the posts come in above this one.
                    item {
                        Column(Modifier.fillMaxWidth().padding(theme.emDp(0.8f)), horizontalAlignment = Alignment.CenterHorizontally,
                            verticalArrangement = Arrangement.spacedBy(theme.emDp(0.5f))) {
                            if (page.status.isNotEmpty()) Box(Modifier.fillMaxWidth().heightIn(min = 48.dp)) { TGEmpty(page.status, busy = page.loading) }
                            page.detail?.takeIf { it.isNotEmpty() }?.let {
                                Text(it, style = theme.small(0.85f, theme.muted), textAlign = TextAlign.Center)
                            }
                            page.action?.let { TGButton(store.t(it), actions.load) }
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun TGClassicNewsPost(store: TGStore, news: TGNews, post: TGNewsPost, actions: TGNewsActions) {
    val theme = LocalTGTheme.current
    Column(Modifier.fillMaxWidth().tgSeparator(theme, "dashed", color = theme.line)
        .padding(horizontal = theme.emDp(0.8f), vertical = theme.emDp(0.6f)), verticalArrangement = Arrangement.spacedBy(theme.emDp(0.35f))) {
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.5f))) {
            Text(post.channel.ifEmpty { store.t("Channel") }, style = theme.small(1f, theme.strong, bold = true), maxLines = 1,
                overflow = TextOverflow.Ellipsis, modifier = Modifier.weight(1f))
            Text(news.date(post), style = theme.small(0.8f, theme.muted), maxLines = 1)
        }
        if (post.text.isNotEmpty()) SelectionContainer { Text(post.text, style = theme.small(1f, theme.text)) }
        TGNewsMedia(store, news, post, modern = false)
        TGButton(store.t("Abrir publicación"), { actions.open(post) })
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
            if (ad.text.isNotEmpty()) Text(ad.text, style = theme.small(1f, theme.text))
            if (ad.info.isNotEmpty()) {
                Text((if (shown) "v " else "> ") + store.t("Información del patrocinador"), style = theme.small(0.9f, theme.muted),
                    modifier = Modifier.fillMaxWidth().heightIn(min = 36.dp).clickable(role = Role.Button, onClick = toggle)
                        .semantics { selected = shown }.padding(vertical = theme.emDp(0.3f)))
                if (shown) ad.info.forEach { Text(it, style = theme.small(0.9f, theme.text)) }
            }
            if (ad.url != null) TGButton(news.buttonTitle(ad), { actions.openAd(ad) }, primary = true)
        }
    }
}

// ---- Moderno

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun TGModernNews(store: TGStore, news: TGNews, state: TGNews.State, actions: TGNewsActions, close: () -> Unit) {
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    val page = state.page
    var refreshing by remember { mutableStateOf(false) }
    var details by rememberSaveable { mutableStateOf(setOf<String>()) }
    TGModernMaterial {
        Column(Modifier.fillMaxSize().background(theme.background)) {
            Row(Modifier.fillMaxWidth().heightIn(min = 60.dp).background(theme.fill(theme.bar)).padding(horizontal = 4.dp),
                verticalAlignment = Alignment.CenterVertically) {
                // 4.0.1: a bottom tab's base has no way back.
                if (!LocalTGTabRoot.current) IconButton(close) { Icon(Icons.AutoMirrored.Filled.ArrowBack, store.t("Volver"), tint = theme.controlStrong) }
                else androidx.compose.foundation.layout.Spacer(Modifier.padding(start = 12.dp))
                Text(store.t("Noticias"), style = theme.style(TGTextStyle.HEADLINE, bold = true, color = theme.strong),
                    maxLines = tgReadableLines(), modifier = Modifier.tgHeading().weight(1f))
                IconButton({ store.launch { news.refresh() } }, enabled = !page.loading) {
                    Icon(Icons.Filled.Refresh, store.t("Actualizar"), tint = theme.controlStrong)
                }
            }
            SingleChoiceSegmentedButtonRow(Modifier.fillMaxWidth().padding(start = 16.dp, end = 16.dp, top = 10.dp, bottom = 4.dp)) {
                TGNews.SECTIONS.forEachIndexed { index, (value, label) ->
                    SegmentedButton(state.section == value, { store.launch { news.choose(value) } },
                        SegmentedButtonDefaults.itemShape(index, TGNews.SECTIONS.size),
                        colors = SegmentedButtonDefaults.colors(activeContainerColor = theme.strong.copy(alpha = 0.18f),
                            activeContentColor = theme.strong, inactiveContainerColor = Color.Transparent,
                            inactiveContentColor = theme.text, activeBorderColor = theme.line, inactiveBorderColor = theme.line)) {
                        Text(store.t(label), style = theme.style(TGTextStyle.SUBHEADLINE), maxLines = 1)
                    }
                }
            }
            PullToRefreshBox(refreshing, { scope.launch { refreshing = true; news.refresh(); refreshing = false } }, Modifier.fillMaxSize()) {
                key(state.section) {
                    val list = rememberLazyListState()
                    TGNewsAdWatch(list, news, page)
                    LazyColumn(Modifier.fillMaxSize(), list, contentPadding = PaddingValues(start = 16.dp, end = 16.dp, top = 8.dp, bottom = 32.dp),
                        verticalArrangement = Arrangement.spacedBy(14.dp)) {
                        page.items.forEach { item ->
                            item(item.key) {
                                when (item) {
                                    is TGNewsItem.Post -> TGModernNewsPost(store, news, item.post, actions)
                                    is TGNewsItem.Ad -> TGModernNewsAd(store, news, item.ad, item.ad.id in details, actions) {
                                        details = if (item.ad.id in details) details - item.ad.id else details + item.ad.id
                                    }
                                }
                            }
                        }
                        // No key: the list keeps its place by the first item shown, and the posts come in above this one.
                        item { TGModernNewsFooter(store, page, actions) }
                    }
                }
            }
        }
    }
}

@Composable
private fun TGModernNewsPost(store: TGStore, news: TGNews, post: TGNewsPost, actions: TGNewsActions) {
    val theme = LocalTGTheme.current
    Column(Modifier.fillMaxWidth().clip(RoundedCornerShape(14.dp)).background(theme.panel).padding(14.dp),
        verticalArrangement = Arrangement.spacedBy(10.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            TGModernChatAvatar(store, news.chat(post).let { if (it.photo == null) it.copy(photo = "") else it }, 36.dp)
            Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(1.dp)) {
                Text(post.channel.ifEmpty { store.t("Channel") }, style = theme.style(TGTextStyle.SUBHEADLINE, bold = true, color = theme.strong),
                    maxLines = 1, overflow = TextOverflow.Ellipsis)
                Text(news.date(post), style = theme.style(TGTextStyle.CAPTION, color = theme.secondary), maxLines = 1)
            }
        }
        if (post.text.isNotEmpty()) SelectionContainer { Text(post.text, style = theme.style(TGTextStyle.BODY)) }
        TGNewsMedia(store, news, post, modern = true)
        FilledTonalButton({ actions.open(post) }, contentPadding = PaddingValues(horizontal = 14.dp),
            colors = ButtonDefaults.filledTonalButtonColors(containerColor = theme.strong.copy(alpha = 0.16f), contentColor = theme.strong)) {
            Icon(TGModernIcons.OpenInNew, null, Modifier.size(18.dp))
            Spacer(Modifier.width(8.dp))
            Text(store.t("Abrir publicación"), style = theme.style(TGTextStyle.SUBHEADLINE, color = theme.strong), maxLines = 1)
        }
    }
}

@Composable
private fun TGModernNewsAd(store: TGStore, news: TGNews, ad: TGNewsAd, shown: Boolean, actions: TGNewsActions, toggle: () -> Unit) {
    val theme = LocalTGTheme.current
    Column(Modifier.fillMaxWidth().clip(RoundedCornerShape(14.dp)).background(theme.panel).padding(14.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp)) {
        Text(store.t(if (ad.recommended) "Recomendado" else "Patrocinado"),
            style = theme.style(TGTextStyle.CAPTION, bold = true, color = theme.controlStrong))
        if (ad.title.isNotEmpty()) Text(ad.title, style = theme.style(TGTextStyle.HEADLINE, bold = true, color = theme.strong), modifier = Modifier.tgHeading())
        if (ad.text.isNotEmpty()) Text(ad.text, style = theme.style(TGTextStyle.BODY))
        if (ad.info.isNotEmpty()) {
            Row(Modifier.fillMaxWidth().heightIn(min = 36.dp).clickable(role = Role.Button, onClick = toggle).semantics { selected = shown },
                verticalAlignment = Alignment.CenterVertically) {
                Text(store.t("Información del patrocinador"), style = theme.style(TGTextStyle.FOOTNOTE, color = theme.secondary),
                    modifier = Modifier.weight(1f))
                Icon(if (shown) Icons.Filled.KeyboardArrowDown else Icons.AutoMirrored.Filled.KeyboardArrowRight, null, tint = theme.secondary)
            }
            if (shown) ad.info.forEach { Text(it, style = theme.style(TGTextStyle.FOOTNOTE, color = theme.secondary)) }
        }
        if (ad.url != null) {
            TGModernPrimaryButton({ actions.openAd(ad) }, Modifier.padding(top = 2.dp)) {
                Text(news.buttonTitle(ad), style = theme.style(TGTextStyle.HEADLINE, color = theme.background), maxLines = 1)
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
                Text(page.status, style = theme.style(TGTextStyle.BODY, color = theme.secondary))
            }
        } else if (page.status.isNotEmpty()) {
            Text(page.status, style = theme.style(TGTextStyle.BODY, color = theme.secondary), textAlign = TextAlign.Center)
        }
        page.detail?.takeIf { it.isNotEmpty() }?.let {
            Text(it, style = theme.style(TGTextStyle.FOOTNOTE, color = theme.secondary), textAlign = TextAlign.Center)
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
