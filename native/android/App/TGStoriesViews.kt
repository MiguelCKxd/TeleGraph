// 4.0 phase 3q: «Historias» (TGStories.kt) drawn in both designs (stories.js storiesView and storyViewer). The
// list: TeleGraph's bar, «[ Publish story ]» and dashed rows in «Clásico»; Material's bar, grouped cards with the
// photos in rings and a long press menu in «Moderno». The viewer covers the screen in both: progress bars, a tap
// on the left or right for the previous or next story, holding it pauses, a swipe to the side turns a cube to
// the next person and a swipe down closes it. As native/ios/App/TGStoriesViews.swift.
package org.tgas.nativeui

import androidx.compose.foundation.horizontalScroll

import android.content.Context
import android.graphics.SurfaceTexture
import android.media.MediaPlayer
import android.net.Uri
import android.view.Gravity
import android.view.Surface
import android.view.TextureView
import android.widget.FrameLayout
import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.FastOutSlowInEasing
import androidx.compose.animation.core.animate
import androidx.compose.animation.core.tween
import androidx.compose.foundation.ExperimentalFoundationApi
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.combinedClickable
import androidx.compose.foundation.gestures.awaitEachGesture
import androidx.compose.foundation.gestures.awaitFirstDown
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.sizeIn
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.automirrored.filled.Send
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.MoreVert
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.SegmentedButton
import androidx.compose.material3.SegmentedButtonDefaults
import androidx.compose.material3.SingleChoiceSegmentedButtonRow
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.SideEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.key
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.produceState
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.clip
import androidx.compose.ui.focus.onFocusChanged
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.unit.LayoutDirection
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.RectangleShape
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.TransformOrigin
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.input.pointer.positionChange
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.layout.LayoutCoordinates
import androidx.compose.ui.layout.onGloballyPositioned
import androidx.compose.ui.semantics.onClick
import androidx.compose.ui.semantics.role
import androidx.compose.ui.platform.ClipboardManager
import androidx.compose.ui.platform.LocalClipboardManager
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.semantics.CustomAccessibilityAction
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.customActions
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import androidx.compose.ui.window.DialogWindowProvider
import androidx.core.view.WindowCompat
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import androidx.lifecycle.findViewTreeLifecycleOwner
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlin.math.abs
import kotlin.math.min

/** «Historias»: the header can go directly to a profile. Explicit chat actions always go to the chat. */
@Composable
internal fun TGStoriesScreen(store: TGStore, modern: Boolean, navigate: (TGChat, Boolean) -> Unit, close: () -> Unit) {
    val openChat: (TGChat) -> Unit = { navigate(it, false) }
    // 5.1: only the account and the lock; the whole shell composed this screen again on every toast or busy change.
    val account by store.rememberShell { it.account }
    val locked by store.rememberShell { it.locked }
    // 5.1: as a bottom tab its model lives in the store (TGStore.tabModel): going to another tab and back no longer
    // loads the stories from nothing.
    val root = LocalTGTabRoot.current
    val stories = remember(account, root) { if (root) store.tabModel("stories") { TGStories(store) } else TGStories(store) }
    val state by stories.state.collectAsState()
    LaunchedEffect(stories) { stories.refresh() }
    LaunchedEffect(locked) { if (locked) stories.close() }
    if (modern) TGModernStories(store, stories, state, openChat, close) else TGClassicStories(store, stories, state, close)
    if (state.viewing) TGStoryViewer(store, stories, state, modern, navigate)
    TGStorySheets(store, stories, state, modern, openChat)
}

/** A photo in a ring: the accent colour while there is something new, a faint line once all were seen. */
@Composable
internal fun TGStoryRing(unread: Boolean, modern: Boolean, content: @Composable () -> Unit) {
    val theme = LocalTGTheme.current
    val ring = when {
        unread && modern -> Modifier.border(2.5.dp, Brush.sweepGradient(listOf(theme.controlStrong,
            theme.controlStrong.copy(alpha = 0.55f), theme.controlStrong)), CircleShape)
        unread -> Modifier.border(2.dp, theme.strong, CircleShape)
        else -> Modifier.border(1.dp, if (modern) theme.muted.copy(alpha = 0.5f) else theme.line, CircleShape)
    }
    Box(ring.padding(3.dp).clip(CircleShape)) { content() }
}

@Composable
internal fun TGStoryLiveLabel(store: TGStore, modifier: Modifier = Modifier, compact: Boolean = false) {
    val tint = Color(0xffcf2448)
    if (compact) Box(modifier.size(9.dp).background(tint, CircleShape)
        .semantics { contentDescription = store.t("Live") })
    else Text(store.t("Live"), modifier.background(tint, CircleShape).padding(horizontal = 5.dp, vertical = 1.dp),
        color = Color.White, fontSize = 10.sp, maxLines = 1, overflow = TextOverflow.Ellipsis)
}

// ---- Clásico

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun TGClassicStories(store: TGStore, stories: TGStories, state: TGStories.State, close: () -> Unit) {
    val theme = LocalTGTheme.current
    Box(Modifier.fillMaxSize()) {
        TGBackdrop(store)
        Column(Modifier.fillMaxSize()) {
            TGBar {
                // 4.0.1: a bottom tab's base has no way back.
                if (!LocalTGTabRoot.current) TGSymbolButton("<", store.t("Volver"), close)
                TGBarTitle(store.t(if (state.hidden) "Hidden stories" else "Stories"))
                TGSymbolButton("↻", store.t("Actualizar"), { store.launch { stories.refresh() } })
            }
            FlowRow(Modifier.fillMaxWidth().tgSeparator(theme, "dashed", color = theme.line)
                .padding(horizontal = theme.emDp(0.6f), vertical = theme.emDp(0.4f)),
                horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.4f)), verticalArrangement = Arrangement.spacedBy(theme.emDp(0.3f))) {
                if (state.uploading) Box(Modifier.align(Alignment.CenterVertically)) { TGSpinner(theme.strong) }
                TGButton(store.t("Publish story"), { stories.create() }, primary = true, enabled = !state.uploading)
                TGButton(store.t("Close friends"), { store.openPanel("friends") })
                TGButton(store.t("Edit story"), { store.openPanel("story_editor") })
                TGButton(store.t("Story albums"), { store.openPanel("stories") })
                TGButton(store.t(if (state.hidden) "Stories" else "Hidden stories"), { store.launch { stories.refresh(!state.hidden) } },
                    modifier = Modifier.semantics { selected = state.hidden })
            }
            val groups = state.groups
            LazyColumn(Modifier.fillMaxSize(), contentPadding = PaddingValues(bottom = theme.emDp(2f))) {
                when {
                    state.problem != null -> item("problem") {
                        Column(Modifier.fillMaxWidth(), horizontalAlignment = Alignment.CenterHorizontally) {
                            Box(Modifier.fillMaxWidth().heightIn(min = 100.dp)) { TGEmpty(state.problem) }
                            TGButton(store.t("Reintentar"), { store.launch { stories.refresh() } })
                        }
                    }
                    groups == null -> item("loading") { Box(Modifier.fillMaxWidth().height(120.dp)) { TGEmpty(store.t("Cargando..."), busy = true) } }
                    else -> {
                        if (groups.isEmpty()) item("empty") {
                            Box(Modifier.fillMaxWidth().height(120.dp)) {
                                TGEmpty(store.t(if (state.hidden) "No hidden stories." else "No active stories."))
                            }
                        }
                        state.sections.forEach { section ->
                            stories.heading(section.key)?.let { heading ->
                                item("heading-" + section.key + section.items.first()) {
                                    Text(heading, style = theme.small(0.85f, theme.muted, bold = true),
                                        modifier = Modifier.padding(start = theme.emDp(0.8f), end = theme.emDp(0.8f), top = theme.emDp(0.7f),
                                            bottom = theme.emDp(0.2f)).semantics { heading() })
                                }
                            }
                            section.items.forEach { index ->
                                val group = groups[index]
                                item(group.peer) { TGClassicStoryRow(store, stories, group) }
                            }
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun TGClassicStoryRow(store: TGStore, stories: TGStories, group: TGStoryGroup) {
    val theme = LocalTGTheme.current
    val name = stories.name(group)
    val subtitle = stories.subtitle(group)
    Row(Modifier.fillMaxWidth().tgSeparator(theme, "dashed", color = theme.line).padding(start = theme.emDp(0.8f), end = theme.emDp(0.4f)),
        verticalAlignment = Alignment.CenterVertically) {
        Row(Modifier.weight(1f).clickable(role = Role.Button) { stories.open(group.peer) }
            .semantics(mergeDescendants = true) { contentDescription = if (group.live) "$name, ${store.t("Live")}, $subtitle" else "$name, $subtitle" }
            .padding(vertical = theme.emDp(0.45f)), verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.6f))) {
            TGStoryRing(group.unread, modern = false) { TGChatAvatar(store, stories.avatar(group), theme.emDp(2.4f)) }
            Column(Modifier.weight(1f)) {
                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                    val style = theme.small(1f, if (group.unread) theme.strong else theme.text, bold = group.unread)
                    Text(name, maxLines = 1, overflow = TextOverflow.Ellipsis, style = style, modifier = Modifier.weight(1f, fill = false))
                    if (group.live) TGStoryLiveLabel(store)
                    group.reacted?.let { TGReactionEmoji(store, it, style, theme.emDp(1.1f)) }
                }
                Text(subtitle, maxLines = 1, overflow = TextOverflow.Ellipsis, style = theme.small(0.82f, theme.muted))
            }
        }
        if (!group.own) TGSymbolButton("⋯", store.t("More"), { stories.show(TGStorySheet.GroupMenu(group.peer)) })
    }
}

// ---- Moderno

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun TGModernStories(store: TGStore, stories: TGStories, state: TGStories.State, openChat: (TGChat) -> Unit, close: () -> Unit) {
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    var refreshing by remember { mutableStateOf(false) }
    TGModernMaterial {
        Column(Modifier.fillMaxSize().tgBackground(theme)) {
            Row(Modifier.fillMaxWidth().heightIn(min = 60.dp).tgPanel(theme, theme.fill(theme.bar)).padding(horizontal = 4.dp),
                verticalAlignment = Alignment.CenterVertically) {
                // 4.0.1: a bottom tab's base has no way back.
                if (!LocalTGTabRoot.current) IconButton(close) { Icon(Icons.AutoMirrored.Filled.ArrowBack, store.t("Volver"), tint = theme.controlStrong) }
                else androidx.compose.foundation.layout.Spacer(Modifier.padding(start = 12.dp))
                Text(store.t(if (state.hidden) "Hidden stories" else "Stories"), style = theme.style(TGTextStyle.HEADLINE, bold = true, color = theme.title, brush = theme.titleBrush),
                    maxLines = tgReadableLines(), modifier = Modifier.tgHeading().weight(1f))
                IconButton({ store.openPanel("stories") }) {
                    Icon(TGModernIcons.FolderAdd, store.t("Story albums"), tint = theme.controlStrong)
                }
                IconButton({ store.launch { stories.refresh(!state.hidden) } }) {
                    Icon(if (state.hidden) TGModernIcons.Eye else TGModernIcons.EyeOff, store.t(if (state.hidden) "Stories" else "Hidden stories"),
                        tint = theme.controlStrong)
                }
                if (state.uploading) {
                    CircularProgressIndicator(color = theme.controlStrong, strokeWidth = 2.dp, modifier = Modifier.padding(horizontal = 14.dp).size(20.dp))
                } else {
                    IconButton({ stories.create() }) {
                        Icon(TGModernIcons.AddCircle, store.t("Publish story"), tint = theme.controlStrong)
                    }
                }
            }
            val groups = state.groups
            when {
                state.problem != null -> Column(Modifier.fillMaxSize().padding(24.dp), horizontalAlignment = Alignment.CenterHorizontally,
                    verticalArrangement = Arrangement.spacedBy(14.dp, Alignment.CenterVertically)) {
                    Text(state.problem, style = theme.style(TGTextStyle.BODY, color = theme.secondary, brush = theme.secondaryBrush), textAlign = TextAlign.Center)
                    TextButton({ store.launch { stories.refresh() } }) {
                        Text(store.t("Reintentar"), style = theme.style(TGTextStyle.BODY, color = theme.controlStrong, brush = theme.controlStrongBrush))
                    }
                }
                groups == null -> Row(Modifier.fillMaxSize(), horizontalArrangement = Arrangement.Center, verticalAlignment = Alignment.CenterVertically) {
                    CircularProgressIndicator(color = theme.secondary, strokeWidth = 2.dp, modifier = Modifier.size(18.dp))
                    Spacer(Modifier.size(10.dp))
                    Text(store.t("Cargando..."), style = theme.style(TGTextStyle.BODY, color = theme.secondary, brush = theme.secondaryBrush))
                }
                // 5.1: a failed or cancelled refresh left the pull spinner turning for good; it always stops now.
                else -> PullToRefreshBox(refreshing, { scope.launch { refreshing = true; try { stories.refresh() } finally { refreshing = false } } }, Modifier.fillMaxSize()) {
                    LazyColumn(Modifier.fillMaxSize(), contentPadding = PaddingValues(start = 16.dp, end = 16.dp, top = 12.dp, bottom = 32.dp),
                        verticalArrangement = Arrangement.spacedBy(18.dp)) {
                        if (groups.isEmpty()) item("empty") {
                            Text(store.t(if (state.hidden) "No hidden stories." else "No active stories."),
                                style = theme.style(TGTextStyle.BODY, color = theme.secondary, brush = theme.secondaryBrush),
                                modifier = Modifier.fillMaxWidth().clip(RoundedCornerShape(12.dp)).background(theme.panel).padding(16.dp))
                        }
                        state.sections.forEach { section ->
                            item("section-" + section.key + section.items.first()) {
                                Column {
                                    stories.heading(section.key)?.let { heading ->
                                        Text(heading, style = theme.style(TGTextStyle.FOOTNOTE, color = theme.secondary, brush = theme.secondaryBrush),
                                            modifier = Modifier.padding(start = 16.dp, bottom = 6.dp).semantics { heading() })
                                    }
                                    Column(Modifier.fillMaxWidth().clip(RoundedCornerShape(12.dp)).background(theme.panel)) {
                                        section.items.forEachIndexed { place, index ->
                                            if (place > 0) Box(Modifier.padding(start = 76.dp).fillMaxWidth().height(0.5.dp).background(theme.line))
                                            key(groups[index].peer) { TGModernStoryRow(store, stories, groups[index], openChat) }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}

@OptIn(ExperimentalFoundationApi::class)
@Composable
private fun TGModernStoryRow(store: TGStore, stories: TGStories, group: TGStoryGroup, openChat: (TGChat) -> Unit) {
    val theme = LocalTGTheme.current
    var menu by remember { mutableStateOf(false) }
    val name = stories.name(group)
    val subtitle = stories.subtitle(group)
    Box {
        Row(Modifier.fillMaxWidth().combinedClickable(role = Role.Button, onLongClickLabel = store.t("More"),
            onLongClick = if (group.own) null else ({ menu = true })) { stories.open(group.peer) }
            .semantics(mergeDescendants = true) { contentDescription = if (group.live) "$name, ${store.t("Live")}, $subtitle" else "$name, $subtitle" }
            .padding(horizontal = 12.dp, vertical = 8.dp), verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            TGStoryRing(group.unread, modern = true) { TGModernChatAvatar(store, stories.avatar(group), 48.dp) }
            Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                    Text(name, style = theme.style(TGTextStyle.BODY, bold = true), maxLines = 1, overflow = TextOverflow.Ellipsis,
                        modifier = Modifier.weight(1f, fill = false))
                    if (group.live) TGStoryLiveLabel(store)
                    group.reacted?.let { TGReactionEmoji(store, it, theme.style(TGTextStyle.FOOTNOTE), 16.dp) }
                }
                Text(subtitle, style = theme.style(TGTextStyle.FOOTNOTE, color = theme.secondary, brush = theme.secondaryBrush), maxLines = 1, overflow = TextOverflow.Ellipsis)
            }
        }
        TGActionDropdown(menu, { menu = false }, containerColor = theme.fill(theme.panel), shape = RoundedCornerShape(12.dp)) {
            item(store.t("Open chat"), TGModernIcons.Chat) {
                menu = false
                openChat(stories.chat(group))
            }
            item(store.t(if (group.hidden) "Show stories" else "Hide stories"),
                if (group.hidden) TGModernIcons.Eye else TGModernIcons.EyeOff) {
                menu = false
                stories.toggleHidden(group.peer)
            }
        }
    }
}

// ---- the sheets

/** One choice of a list sheet: the sheet goes first, then it happens. */
private class TGStoryItem(val text: String, val danger: Boolean = false, val action: () -> Unit)

/** One action of a story's «⋯» (stories.js storyActions). */
private class TGStoryAction(val title: String, val danger: Boolean = false, val run: () -> Unit)

/** What a story allows: share, its link; on yours, who saw it, keeping it on your profile and deleting it; on
 *  someone else's, their chat, hiding their stories and reporting it. */
private fun tgStoryActions(store: TGStore, stories: TGStories, group: TGStoryGroup, story: TGStory, clipboard: ClipboardManager,
                           openChat: (TGChat) -> Unit): List<TGStoryAction> = buildList {
    val t = store::t
    if (story.live) return@buildList
    if (!story.noforwards) add(TGStoryAction(t("Share")) { stories.share() })
    if (stories.canCopyLink(group)) add(TGStoryAction(t("Copy link")) { store.launch { stories.link()?.let { tgCopy(store, clipboard, it) } } })
    if (group.own) {
        add(TGStoryAction(t("Viewers")) { store.launch { stories.showSeers() } })
        add(TGStoryAction(t(if (story.pinned) "Remove from profile" else "Keep on profile")) { store.launch { stories.togglePinned() } })
        add(TGStoryAction(t("Delete story"), danger = true) { stories.askDelete() })
    } else {
        add(TGStoryAction(t("Open chat")) { openChat(stories.chat(group)) })
        add(TGStoryAction(t(if (group.hidden) "Show stories" else "Hide stories")) {
            // As the web: the viewer closes, then the question comes over the list.
            stories.close()
            store.launch {
                delay(300)
                stories.toggleHidden(group.peer)
            }
        })
        add(TGStoryAction(t("Report"), danger = true) { store.launch { stories.report(group.peer, story.id) } })
    }
}

/** The sheets and the questions of the stories, over the list or over the viewer (they are windows of their own). */
@Composable
internal fun TGStorySheets(store: TGStore, stories: TGStories, state: TGStories.State, modern: Boolean, openChat: (TGChat) -> Unit) {
    val clipboard = LocalClipboardManager.current
    val t = store::t
    val gone = { stories.show(null) }
    val leaveTo: (TGChat) -> Unit = { chat ->
        val revision = store.state.value.revision
        stories.close()
        store.launch {
            delay(250)
            if (store.state.value.let { !it.locked && it.account == stories.owner && it.revision == revision }) openChat(chat)
        }
    }
    when (val sheet = state.sheet) {
        null -> {}
        is TGStorySheet.GroupMenu -> key(sheet) {
            val group = state.group(sheet.peer)
            if (group == null) LaunchedEffect(Unit) { gone() }
            else TGStoryChoices(store, modern, group.name, listOf(
                TGStoryItem(t("Open chat")) { leaveTo(stories.chat(group)) },
                TGStoryItem(t(if (group.hidden) "Show stories" else "Hide stories")) { stories.toggleHidden(group.peer) },
            ), gone)
        }
        TGStorySheet.StoryMenu -> key(sheet) {
            val group = state.currentGroup
            val story = state.currentStory
            if (group == null || story == null) LaunchedEffect(Unit) { gone() }
            else TGStoryChoices(store, modern, stories.name(group), tgStoryActions(store, stories, group, story, clipboard, leaveTo).map {
                TGStoryItem(it.title, it.danger, it.run)
            }, gone)
        }
        is TGStorySheet.Seers -> key(sheet) { TGStorySeers(store, stories, sheet, modern, gone) }
        is TGStorySheet.ReportReasons -> key(sheet) {
            TGStoryChoices(store, modern, sheet.title.ifEmpty { t("Report") }, sheet.reasons.map { reason ->
                TGStoryItem(reason.text) { store.launch { stories.report(sheet.peer, sheet.id, reason.option) } }
            }, gone)
        }
        is TGStorySheet.ReportComment -> key(sheet) {
            var written by remember { mutableStateOf("") }
            TGComposeForm(store, t("Report"), t("Send"), modern, ready = sheet.optional || written.isNotBlank(),
                submit = { stories.report(sheet.peer, sheet.id, sheet.option, written.trim()) }, onGone = gone) {
                TGComposeField(t("Add a comment for Telegram") + if (sheet.optional) "" else " *", written, { written = it }, modern, lines = 3)
            }
        }
        TGStorySheet.Creator -> TGStoryCreator(store, stories, modern, gone)
        is TGStorySheet.Publish -> key(sheet) { TGStoryPublish(store, stories, sheet, modern, gone) }
    }
    state.question?.let { question ->
        key(question) { TGSettingQuestion(store, modern, question.text, question.danger, question.action) { stories.answered() } }
    }
}

/** A list of choices in a sheet; a choice closes it, then happens. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun TGStoryChoices(store: TGStore, modern: Boolean, title: String, items: List<TGStoryItem>, onGone: () -> Unit) {
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    val sheet = rememberModalBottomSheetState(skipPartiallyExpanded = true)
    // 5.1: one choice per sheet; a second tap while it went down ran it again (two reports, two questions).
    var chosen by remember { mutableStateOf(false) }
    val then: (TGStoryItem?) -> Unit = then@{ item ->
        if (chosen) return@then
        chosen = true
        scope.launch { sheet.hide() }.invokeOnCompletion {
            onGone()
            item?.action?.invoke()
        }
    }
    if (!modern) {
        TGSheet(onGone, sheet, title) {
            Column(Modifier.weight(1f, fill = false).tgSheetCap(0.55f).verticalScroll(rememberScrollState())) {
                items.forEach { item -> TGSheetItem(item.text, item.danger) { then(item) } }
            }
            TGSheetItem(store.t("Cancelar")) { then(null) }
        }
    } else {
        TGToolModernSheet(sheet, title, store.t("Cancelar"), { then(null) }, onGone) {
            Column(Modifier.weight(1f, fill = false).tgSheetCap(0.7f).verticalScroll(rememberScrollState()).padding(horizontal = 16.dp)
                .padding(bottom = 24.dp)) {
                items.forEach { item ->
                    Text(item.text, style = theme.style(TGTextStyle.BODY, color = if (item.danger) theme.danger else theme.text),
                        modifier = Modifier.fillMaxWidth().clip(RoundedCornerShape(12.dp))
                            .clickable(role = Role.Button) { then(item) }.padding(horizontal = 8.dp, vertical = 13.dp))
                }
            }
        }
    }
}

/** «Viewers» of one of your stories: how many saw it, reacted and shared it, and who saw it. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun TGStorySeers(store: TGStore, stories: TGStories, seers: TGStorySheet.Seers, modern: Boolean, onGone: () -> Unit) {
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    val sheet = rememberModalBottomSheetState(skipPartiallyExpanded = true)
    val close: () -> Unit = { scope.launch { sheet.hide() }.invokeOnCompletion { onGone() } }
    val line = stories.seersLine(seers)
    if (!modern) {
        TGSheet(onGone, sheet, store.t("Viewers")) {
            Text(line, style = theme.small(0.85f, theme.muted), modifier = Modifier.padding(horizontal = theme.emDp(0.4f)).padding(bottom = theme.emDp(0.4f)))
            Column(Modifier.weight(1f, fill = false).tgSheetCap(0.5f).verticalScroll(rememberScrollState())) {
                if (seers.rows.isEmpty()) Box(Modifier.fillMaxWidth().height(80.dp)) { TGEmpty(store.t("Nobody has seen this story yet.")) }
                seers.rows.forEach { row ->
                    Row(Modifier.fillMaxWidth().tgSeparator(theme, "dashed", color = theme.line).semantics(mergeDescendants = true) {}
                        .padding(horizontal = theme.emDp(0.6f), vertical = theme.emDp(0.3f)), verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.5f))) {
                        TGChatAvatar(store, stories.seer(row), theme.emDp(2f))
                        Column(Modifier.weight(1f)) {
                            Text(row.name, style = theme.small(1f, theme.text, brush = theme.textBrush), maxLines = 1, overflow = TextOverflow.Ellipsis)
                            Text(stories.ago(row.date), style = theme.small(0.82f, theme.muted))
                        }
                        row.reaction?.let { TGReactionEmoji(store, it, theme.small(1f, theme.text, brush = theme.textBrush), theme.emDp(1.2f)) }
                    }
                }
            }
            TGSheetItem(store.t("Cerrar"), onClick = close)
        }
    } else {
        TGToolModernSheet(sheet, store.t("Viewers"), store.t("Cerrar"), close, onGone) {
            Column(Modifier.weight(1f, fill = false).tgSheetCap(0.7f).verticalScroll(rememberScrollState()).padding(horizontal = 16.dp)
                .padding(bottom = 24.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                Text(line, style = theme.style(TGTextStyle.FOOTNOTE, color = theme.secondary, brush = theme.secondaryBrush), modifier = Modifier.padding(horizontal = 8.dp))
                Column(Modifier.fillMaxWidth().clip(RoundedCornerShape(12.dp)).tgBackground(theme)) {
                    if (seers.rows.isEmpty()) {
                        Text(store.t("Nobody has seen this story yet."), style = theme.style(TGTextStyle.BODY, color = theme.secondary, brush = theme.secondaryBrush),
                            modifier = Modifier.padding(16.dp))
                    }
                    seers.rows.forEachIndexed { index, row ->
                        if (index > 0) Box(Modifier.padding(start = 60.dp).fillMaxWidth().height(0.5.dp).background(theme.line))
                        Row(Modifier.fillMaxWidth().semantics(mergeDescendants = true) {}.padding(horizontal = 12.dp, vertical = 8.dp),
                            verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                            TGModernChatAvatar(store, stories.seer(row), 36.dp)
                            Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                                Text(row.name, style = theme.style(TGTextStyle.BODY), maxLines = 1, overflow = TextOverflow.Ellipsis)
                                Text(stories.ago(row.date), style = theme.style(TGTextStyle.FOOTNOTE, color = theme.secondary, brush = theme.secondaryBrush))
                            }
                            row.reaction?.let { TGReactionEmoji(store, it, theme.style(TGTextStyle.BODY), 20.dp) }
                        }
                    }
                }
            }
        }
    }
}

/** «Publish story»: the file chosen, its caption and who sees it; the file goes if it is not published. */
@OptIn(ExperimentalLayoutApi::class, ExperimentalMaterial3Api::class)
@Composable
private fun TGStoryPublish(store: TGStore, stories: TGStories, sheet: TGStorySheet.Publish, modern: Boolean, onGone: () -> Unit) {
    val theme = LocalTGTheme.current
    var caption by remember { mutableStateOf("") }
    var audience by remember { mutableStateOf("contacts") }
    var published by remember { mutableStateOf(false) }
    DisposableEffect(sheet.key) { onDispose { if (!published) stories.discard(sheet.key) } }
    // Moderno's bar has the title between «Cancel» and the action: the action names it, the title the section.
    TGComposeForm(store, store.t(if (modern) "Stories" else "Publish story"), store.t("Publish story"), modern, ready = true,
        submit = { stories.publish(sheet.key, caption, audience).also { published = it } }, onGone = onGone) {
        Text(sheet.name, style = if (modern) theme.style(TGTextStyle.BODY, bold = true) else theme.small(1f, theme.text, bold = true, brush = theme.textBrush), maxLines = 2,
            overflow = TextOverflow.Ellipsis)
        TGComposeField(store.t("Caption"), caption, { caption = it }, modern, lines = 2)
        if (modern) {
            Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                Text(store.t("Audience"), style = theme.style(TGTextStyle.FOOTNOTE, color = theme.secondary, brush = theme.secondaryBrush))
                SingleChoiceSegmentedButtonRow(Modifier.fillMaxWidth()) {
                    TG_STORY_AUDIENCES.forEachIndexed { index, (value, label) ->
                        SegmentedButton(audience == value, { audience = value }, SegmentedButtonDefaults.itemShape(index, TG_STORY_AUDIENCES.size),
                            colors = SegmentedButtonDefaults.colors(activeContainerColor = theme.strong.copy(alpha = 0.18f),
                                activeContentColor = theme.title, inactiveContainerColor = Color.Transparent,
                                inactiveContentColor = theme.secondary, activeBorderColor = theme.line, inactiveBorderColor = theme.line),
                            icon = {}) {
                            Text(store.t(label), style = theme.style(TGTextStyle.FOOTNOTE), maxLines = 1, overflow = TextOverflow.Ellipsis)
                        }
                    }
                }
            }
        } else {
            TGLabeledField(store.t("Audience"), null) {
                FlowRow(horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.3f)), verticalArrangement = Arrangement.spacedBy(theme.emDp(0.2f))) {
                    TG_STORY_AUDIENCES.forEach { (value, label) ->
                        TGButton(store.t(label), { audience = value }, primary = audience == value,
                            modifier = Modifier.semantics { selected = audience == value })
                    }
                }
            }
        }
        Text(store.t("Visible for 24 hours. Telegram applies your account’s posting limits."),
            style = if (modern) theme.style(TGTextStyle.FOOTNOTE, color = theme.secondary, brush = theme.secondaryBrush) else theme.small(0.82f, theme.muted))
    }
}

// ---- the viewer

/** One face of the cube: the person showing, and while it turns the person it leaves, at the story they were at. */
private class TGStoryFace(val group: TGStoryGroup, val story: Int, val active: Boolean)

/** The stories over everything: one person's at a time, the next person's coming round as a cube's face. */
@Composable
internal fun TGStoryViewer(store: TGStore, stories: TGStories, state: TGStories.State, modern: Boolean, navigate: (TGChat, Boolean) -> Unit) {
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    // A Dialog is a separate window above the root's verification cover.
    val owner by store.rememberShell { if (it.locked || it.verifying || it.stage != TGStage.READY) null else it.account }
    if (owner != stories.owner) return
    val shown = remember { Animatable(0f) }
    var leaving by remember { mutableStateOf(false) }
    val open by rememberUpdatedState(navigate)
    // Keep the destination with the dismissal. Delaying it on the dialog's scope loses the
    // action when a short (or reduced-motion) transition removes the dialog first.
    fun dismiss(chat: TGChat? = null, profile: Boolean = false) {
        if (leaving) return
        leaving = true
        val revision = store.state.value.revision
        scope.launch {
            if (!theme.reduceMotion) shown.animateTo(0f, tween(180))
            stories.dismissed()
            if (chat != null && store.state.value.let {
                    !it.locked && it.account == stories.owner && it.revision == revision && it.stage == TGStage.READY
                }) open(chat, profile)
        }
    }
    val leave: () -> Unit = { dismiss() }
    // 5.1: past the last story, «Share» and «Hide stories» closed the viewer in one frame; the model now asks
    // for it and the viewer fades out as with «×».
    LaunchedEffect(state.closing) { if (state.closing) leave() }
    LaunchedEffect(Unit) { if (theme.reduceMotion) shown.snapTo(1f) else shown.animateTo(1f, tween(200)) }
    Dialog(onDismissRequest = leave,
        properties = DialogProperties(usePlatformDefaultWidth = false, decorFitsSystemWindows = false, dismissOnClickOutside = false)) {
        // Black under the system bars, with light icons over it.
        val view = LocalView.current
        SideEffect {
            (view.parent as? DialogWindowProvider)?.window?.let { window ->
                window.setDimAmount(0f)
                WindowCompat.getInsetsController(window, view).apply {
                    isAppearanceLightStatusBars = false
                    isAppearanceLightNavigationBars = false
                }
            }
        }
        TGStoryViewerContent(store, stories, state, modern, { shown.value }, leave, ::dismiss)
    }
}

/** 5.1: the app's short messages under the header. The viewer collected the whole shell for this one field, and
 *  every change of it composed the pages again. */
@Composable
private fun TGStoryToast(store: TGStore, modern: Boolean) {
    val toast by produceState(store.state.value.toast) { store.state.collect { if (value != it.toast) value = it.toast } }
    toast?.let {
        Box(Modifier.fillMaxWidth().statusBarsPadding().padding(top = 80.dp, start = 24.dp, end = 24.dp), contentAlignment = Alignment.TopCenter) {
            TGDarkPill(it, modern)
        }
    }
}

/** The page keeps its one tap/hold/swipe recognizer. Use the actual header bounds in that
 * coordinate system so that RTL, font scale, rotation and the cube animation need no guessed offsets. */
private class TGStoryAuthorArea {
    var page: LayoutCoordinates? = null
    var author: LayoutCoordinates? = null
    fun contains(point: Offset): Boolean {
        val surface = page?.takeIf { it.isAttached } ?: return false
        val label = author?.takeIf { it.isAttached } ?: return false
        return surface.localBoundingBoxOf(label).contains(point)
    }
}

@Composable
private fun TGStoryViewerContent(store: TGStore, stories: TGStories, state: TGStories.State, modern: Boolean, shown: () -> Float,
                                 leave: () -> Unit, navigate: (TGChat, Boolean) -> Unit) {
    val theme = LocalTGTheme.current
    val density = LocalDensity.current
    val scope = rememberCoroutineScope()
    val clipboard = LocalClipboardManager.current
    val rtl = androidx.compose.ui.platform.LocalLayoutDirection.current == LayoutDirection.Rtl
    val lifecycle = LocalView.current.findViewTreeLifecycleOwner()?.lifecycle
    fun resumed() = lifecycle?.currentState?.isAtLeast(Lifecycle.State.RESUMED) == true
    var visible by remember(lifecycle) { mutableStateOf(resumed()) }
    DisposableEffect(lifecycle) {
        val observer = LifecycleEventObserver { _, _ -> visible = resumed() }
        lifecycle?.addObserver(observer)
        onDispose { lifecycle?.removeObserver(observer) }
    }
    var paused by remember { mutableStateOf(false) }
    var holding by remember { mutableStateOf(false) }
    var typing by remember { mutableStateOf(false) }
    var menu by remember { mutableStateOf(false) }
    // 5.1: the drags are read only while drawing, so following the finger does not compose the pages again.
    var drag by remember { mutableFloatStateOf(0f) }
    /** The side swipe, in the reading direction: below zero towards the next person. */
    var swipe by remember { mutableFloatStateOf(0f) }
    var swiping by remember { mutableStateOf(false) }
    val turn = remember { Animatable(0f) }
    /** The turn [turn] belongs to: a new one starts from its own beginning, never from the last one's end. */
    var turning by remember { androidx.compose.runtime.mutableIntStateOf(-1) }
    /** The speed a swipe let go at, carried into the turn it starts (cube widths per second). */
    var fling by remember { mutableFloatStateOf(0f) }
    val appearing by remember { androidx.compose.runtime.derivedStateOf { shown() < 1f } }
    val group = state.currentGroup
    val story = state.currentStory
    val key = if (group != null && story != null) "${group.peer}/${story.id}" else ""
    var progress by remember(key) { mutableFloatStateOf(0f) }
    var ready by remember(key, LocalTGResourceKey.current) { mutableStateOf(false) }
    LaunchedEffect(key, ready, visible) {
        if (ready && visible && resumed() && group != null && story != null && !state.closing) stories.read(group.peer, story.id)
    }
    val stopped = !visible || paused || holding || typing || menu || swiping || state.sheet != null || state.question != null || appearing
    val currentLeave by rememberUpdatedState(leave)
    val focus = LocalFocusManager.current
    // 5.1: another person: the reply being written goes with the page it was on. The field could leave while focused
    // and [typing] stayed on, so the clock never ran again and taps did nothing.
    LaunchedEffect(group?.peer) {
        if (typing) {
            typing = false
            focus.clearFocus()
        }
    }
    val leaveTo: (TGChat) -> Unit = { navigate(it, false) }
    val area = remember(stories) { TGStoryAuthorArea() }
    val onAuthor by rememberUpdatedState<(() -> Unit)?>(
        if (group == null || group.own || story == null || state.closing || state.leaving != null) null else ({
            stories.author(group.peer, story.id)?.let { navigate(it, theme.presentation.storyOpenProfile) }
        })
    )

    // A photo's clock: six seconds once it has loaded, while nothing stops it.
    LaunchedEffect(key, stopped, ready) {
        if (!ready || stopped || story?.video != false || story.live) return@LaunchedEffect
        while (true) {
            delay(50)
            if (!resumed()) continue
            progress = (progress + 50f / TG_STORY_PHOTO_MILLIS).coerceAtMost(1f)
            if (progress >= 1f) {
                stories.move(1)
                break
            }
        }
    }
    // The cube turns from the person left to the one showing (at once with reduced motion). A swipe that let go
    // goes on from where the finger left it, at its speed.
    LaunchedEffect(state.leaving?.serial) {
        val serial = state.leaving?.serial ?: return@LaunchedEffect
        if (!theme.reduceMotion) {
            if (turning != serial) {
                turn.snapTo(0f)
                turning = serial
            }
            val velocity = fling
            fling = 0f
            turn.animateTo(1f, if (velocity != 0f || turn.value > 0f) theme.spring() else tween(400, easing = FastOutSlowInEasing),
                initialVelocity = velocity)
        }
        stories.turned(serial)
    }

    val groups = state.groups.orEmpty()
    /** While a swipe is on: +1 the next person comes round, -1 the previous one. */
    val toward by remember { androidx.compose.runtime.derivedStateOf { if (swipe < 0f) 1 else if (swipe > 0f) -1 else 0 } }
    val faces = buildList {
        state.leaving?.let { leaving ->
            val left = groups.firstOrNull { it.peer == leaving.peer }
            if (left != null && left.peer != group?.peer && leaving.story in left.stories.indices) add(TGStoryFace(left, leaving.story, false))
        }
        if (group != null) add(TGStoryFace(group, state.position.story, true))
        if (state.leaving == null && toward != 0) {
            groups.getOrNull(state.position.group + toward)?.takeIf { it.stories.isNotEmpty() && it.peer != group?.peer }?.let {
                add(TGStoryFace(it, if (toward > 0) it.start else 0, false))
            }
        }
    }
    /** Where a face is on the cube, in the reading direction: 0 in front, 1 the next side, -1 the previous one. */
    fun cubeTurn(face: TGStoryFace, width: Float): Float {
        val leaving = state.leaving
        if (leaving == null) {
            val moved = if (width > 0f) swipe / width else 0f
            return if (face.active) moved else moved + toward
        }
        val side = if (leaving.forward) 1f else -1f
        val done = if (theme.reduceMotion) 1f else if (leaving.serial == turning) turn.value else 0f
        return if (face.active) side * (1f - done) else -side * done
    }
    val travel = with(density) { 400.dp.toPx() }

    Box(Modifier.fillMaxSize().graphicsLayer {
        val pull = min(1f, drag.coerceAtLeast(0f) / travel)
        alpha = shown()
        translationY = drag.coerceAtLeast(0f)
        scaleX = 1f - pull * 0.15f
        scaleY = 1f - pull * 0.15f
    }) {
        Box(Modifier.fillMaxSize().drawBehind {
            drawRect(Color.Black, alpha = 1f - min(1f, drag.coerceAtLeast(0f) / travel) * 0.8f)
        })
        val touch = Modifier.storyTouch(stories, rtl, theme, { holding = it }, { holding }, { typing },
            TGStoryDrags(
                vertical = { drag }, setVertical = { drag = it },
                side = { swipe }, setSide = { swipe = it }, setSwiping = { swiping = it },
                canGoBack = { stories.state.value.position.group > 0 },
                turnFrom = { fraction, speed ->
                    // Called with the swipe let go: the turn starts where the finger left the cube.
                    turn.snapTo(fraction)
                    fling = speed
                },
                turned = { serial -> turning = serial },
            ), { currentLeave() }, { focus.clearFocus() }, scope) { point ->
                onAuthor?.takeIf { area.contains(point) }
            }
        faces.forEach { face ->
            key(face.group.peer) {
                Box(Modifier.fillMaxSize().graphicsLayer {
                    // 5.1: mirrored in a right-to-left language, as the progress bars are.
                    val t = cubeTurn(face, size.width) * if (rtl) -1f else 1f
                    cameraDistance = 16f * density.density
                    transformOrigin = TransformOrigin(if (t < 0) 1f else 0f, 0.5f)
                    rotationY = t * 90f
                    translationX = t * size.width
                }) {
                    TGStoryPage(store, stories, face, modern, stopped = stopped || !face.active, progress = { progress }, holding = holding,
                        typing = typing, onTyping = { typing = it }, paused = paused, onPause = { paused = !paused },
                        onMenu = { if (modern) menu = true else stories.show(TGStorySheet.StoryMenu) }, leave = leave,
                        ready = { if (face.active) ready = true }, onProgress = { if (face.active) progress = it },
                        touch = touch, area = area, onAuthor = if (face.active) onAuthor else null, joiningLive = state.joiningLive)
                    if (face.active && modern) {
                        Box(Modifier.align(Alignment.TopEnd).statusBarsPadding().padding(top = 40.dp, end = 52.dp)) {
                            TGActionDropdown(menu, { menu = false }, containerColor = theme.fill(theme.panel), shape = RoundedCornerShape(12.dp)) {
                                face.group.stories.getOrNull(face.story)?.let { current ->
                                    tgStoryActions(store, stories, face.group, current, clipboard, leaveTo).forEach { action ->
                                        // 5.0.1: no icons here, so no empty icon column either.
                                        item(action.title, null, action.danger, iconSlot = false) {
                                            menu = false
                                            action.run()
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
        // The app's short messages stay under the viewer: they show here, under the header.
        TGStoryToast(store, modern)
    }
}

/** The viewer's two drags: down to close, and to the side to turn the cube to another person. */
private class TGStoryDrags(
    val vertical: () -> Float, val setVertical: (Float) -> Unit,
    val side: () -> Float, val setSide: (Float) -> Unit, val setSwiping: (Boolean) -> Unit,
    val canGoBack: () -> Boolean,
    val turnFrom: suspend (Float, Float) -> Unit, val turned: (Int) -> Unit,
)

/** A tap on the back third goes back, anywhere else forward; holding pauses; a swipe to the side changes person
 *  and one down closes.
 *  5.1: both drags follow the finger 1:1 and, let go, settle with a spring started from the finger's speed; the
 *  side swipe turns the cube with the finger and decides by speed as well as distance. Moving the finger cancels
 *  the hold (it used to hide the bars and pause a slow swipe). Thirds and swipes follow a right-to-left language. */
private fun Modifier.storyTouch(stories: TGStories, rtl: Boolean, theme: TGTheme, hold: (Boolean) -> Unit, holding: () -> Boolean,
                                typing: () -> Boolean, drags: TGStoryDrags, leave: () -> Unit, blur: () -> Unit,
                                scope: kotlinx.coroutines.CoroutineScope, authorAt: (Offset) -> (() -> Unit)?): Modifier = pointerInput(stories, rtl, theme.reduceMotion,
                                    theme.presentation.longPressMs, theme.presentation.swipeScale) {
    val distance = theme.presentation.swipeScale
    val close = 120.dp.toPx() * distance
    val holdTimeout = if (theme.presentation.longPressMs == 0) 250L else viewConfiguration.longPressTimeoutMillis
    val throwSpeed = 900.dp.toPx()
    val slop = viewConfiguration.touchSlop
    val reading = if (rtl) -1f else 1f
    // 5.0.1: a new touch stops the previous drag's return, which otherwise fought the finger.
    var settling: kotlinx.coroutines.Job? = null
    var sideSettling: kotlinx.coroutines.Job? = null
    fun settleSide(velocity: Float) {
        sideSettling = scope.launch {
            animate(drags.side(), 0f, velocity, theme.spring()) { value, _ -> drags.setSide(value) }
            drags.setSwiping(false)
        }
    }
    awaitEachGesture {
        val down = awaitFirstDown(requireUnconsumed = false)
        val author = authorAt(down.position)
        settling?.cancel()
        sideSettling?.cancel()
        val tracker = androidx.compose.ui.input.pointer.util.VelocityTracker()
        tracker.addPosition(down.uptimeMillis, down.position)
        var total = Offset.Zero
        /** 0 not yet moved past the slop, 1 to the side, 2 down, 3 neither (a side swipe while the cube turns). */
        var axis = 0
        val timer = scope.launch {
            delay(holdTimeout)
            hold(true)
        }
        while (true) {
            val event = try {
                awaitPointerEvent()
            } catch (cancelled: kotlinx.coroutines.CancellationException) {
                // A pointer handler can restart while its composition stays alive, for example on a
                // density or gesture settings change. Do not leave a pending hold or the cube mid-drag.
                timer.cancel()
                hold(false)
                drags.setVertical(0f)
                drags.setSide(0f)
                drags.setSwiping(false)
                throw cancelled
            }
            val change = event.changes.firstOrNull { it.id == down.id } ?: break
            if (!change.pressed) break
            val delta = change.positionChange()
            total += delta
            tracker.addPosition(change.uptimeMillis, change.position)
            if (axis == 0 && total.getDistance() > slop) {
                timer.cancel()
                axis = when {
                    abs(total.x) <= abs(total.y) -> 2
                    stories.state.value.leaving != null -> 3
                    else -> 1
                }
                if (axis == 1) drags.setSwiping(true)
            }
            when (axis) {
                1 -> {
                    change.consume()
                    val width = size.width.toFloat()
                    val next = drags.side() + delta.x * reading
                    // No one before the first person: the cube resists.
                    val free = next < 0f || drags.canGoBack()
                    drags.setSide((if (free) next else drags.side() + delta.x * reading * 0.3f).coerceIn(-width, width))
                }
                2 -> {
                    change.consume()
                    drags.setVertical((drags.vertical() + delta.y).coerceAtLeast(0f))
                }
            }
        }
        timer.cancel()
        val held = holding()
        hold(false)
        val velocity = tracker.calculateVelocity()
        when (axis) {
            2 -> {
                val pulled = drags.vertical()
                if (pulled > 0f && (pulled > close && velocity.y >= 0f || velocity.y > throwSpeed)) {
                    leave()
                    // It keeps going down at the finger's speed while it fades.
                    settling = scope.launch {
                        animate(pulled, pulled + size.height * 0.4f, velocity.y.coerceAtLeast(0f),
                            if (theme.reduceMotion) tween(0) else androidx.compose.animation.core.spring(
                                stiffness = androidx.compose.animation.core.Spring.StiffnessMediumLow)) { value, _ -> drags.setVertical(value) }
                    }
                } else settling = scope.launch { animate(pulled, 0f, velocity.y, theme.spring()) { value, _ -> drags.setVertical(value) } }
            }
            1 -> {
                val width = size.width.toFloat().coerceAtLeast(1f)
                val moved = drags.side() / width
                val speed = velocity.x * reading / width
                val step = when {
                    moved < 0f && (moved + speed * 0.2f < -0.5f * distance || speed * width < -throwSpeed) -> 1
                    moved > 0f && drags.canGoBack() && (moved + speed * 0.2f > 0.5f * distance || speed * width > throwSpeed) -> -1
                    else -> 0
                }
                if (step == 0) settleSide(velocity.x * reading)
                else scope.launch {
                    val before = stories.state.value.leaving?.serial
                    drags.turnFrom(abs(moved), (-speed * step).coerceAtLeast(0f))
                    stories.moveGroup(step)
                    val now = stories.state.value.leaving
                    if (now != null && now.serial != before) drags.turned(now.serial)
                    // Past the last person the viewer fades out where the finger left it.
                    if (!stories.state.value.closing) drags.setSide(0f)
                    drags.setSwiping(false)
                }
            }
            else -> {
                if (drags.side() != 0f) settleSide(0f)
                // 5.1: a tap while writing a reply puts the keyboard away (and the story goes on), as in Telegram; it did
                // nothing, and with the keyboard closed by «back» the field kept the focus and the story stood still.
                if (axis == 0 && !held && typing()) blur()
                else if (axis == 0 && !held && author != null) author()
                else if (axis == 0 && !held) {
                    val back = if (rtl) down.position.x > size.width * 2f / 3f else down.position.x < size.width / 3f
                    stories.move(if (back) -1 else 1)
                }
            }
        }
    }
}

/** One person's page: the photo or video, the bars and who posted it above, and what can be done below. */
@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun TGStoryPage(store: TGStore, stories: TGStories, face: TGStoryFace, modern: Boolean, stopped: Boolean, progress: () -> Float,
                        holding: Boolean, typing: Boolean, onTyping: (Boolean) -> Unit, paused: Boolean, onPause: () -> Unit,
                        onMenu: () -> Unit, leave: () -> Unit, ready: () -> Unit, onProgress: (Float) -> Unit, touch: Modifier,
                        area: TGStoryAuthorArea, onAuthor: (() -> Unit)?, joiningLive: Boolean) {
    val theme = LocalTGTheme.current
    val group = face.group
    val story = group.stories.getOrNull(face.story)
    val focus = LocalFocusManager.current
    val chrome = if (holding) 0f else 1f
    Box(Modifier.fillMaxSize().background(Color.Black).semantics {
        if (face.active) customActions = listOf(
            CustomAccessibilityAction(store.t("Next")) { stories.move(1); true },
            CustomAccessibilityAction(store.t("Previous")) { stories.move(-1); true },
        )
    }) {
        if (story != null) {
            // 5.0.1: the next photo of this person is fetched while this one shows.
            val next = group.stories.getOrNull(face.story + 1)
            // 5.1: on the store's scope, so turning to that story does not cancel the download it is about to wait
            // for, and with the address its showing will use (TGStories.url), so the two share one download.
            if (face.active && next != null && !next.video && !next.live && !story.live) LaunchedEffect(group.peer, next.id) {
                delay(300)
                val memory = TGStoryPictures.key(stories, group.peer, next.id)
                val url = stories.url(group, next, java.util.UUID.randomUUID().toString())
                store.launch { TGStoryPictures.load(memory, url) }
            }
            if (!story.live) key(story.id, LocalTGResourceKey.current) {
                TGStoryMedia(store, stories, group, story, stopped, modern,
                    ready = { if (face.active) ready() },
                    progress = onProgress,
                    ended = { if (face.active) stories.move(1) })
            }
        }
        if (face.active) Box(Modifier.fillMaxSize().onGloballyPositioned { area.page = it }.then(touch))
        if (story?.live == true) {
            Column(Modifier.align(Alignment.Center).alpha(chrome).padding(horizontal = 18.dp),
                horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(12.dp)) {
                if (modern) TGModernChatAvatar(store, stories.avatar(group), 64.dp)
                else TGChatAvatar(store, stories.avatar(group), 64.dp)
                TGStoryLiveLabel(store)
                TGComposeButton(store.t(if (joiningLive) "Connecting…" else "Join call"), modern,
                    { store.launch { stories.watchLive(group.peer, story.id) } }, primary = true,
                    enabled = face.active && !joiningLive, modifier = Modifier.sizeIn(minHeight = 44.dp))
            }
        }
        Column(Modifier.fillMaxSize().alpha(chrome)) {
            // The header
            Column(Modifier.fillMaxWidth().background(Brush.verticalGradient(listOf(Color.Black.copy(alpha = 0.55f), Color.Transparent)))
                .statusBarsPadding().padding(horizontal = if (modern) 12.dp else theme.emDp(0.6f)).padding(top = 8.dp, bottom = 24.dp),
                verticalArrangement = Arrangement.spacedBy(if (modern) 10.dp else theme.emDp(0.4f))) {
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(3.dp)) {
                    group.stories.forEachIndexed { index, _ ->
                        // 5.0.1: the running bar is drawn from the clock without composing the page again 20 times a second.
                        val active = index == face.story && face.active
                        val done = index < face.story || (index == face.story && !face.active)
                        Box(Modifier.weight(1f).height(if (modern) 2.5.dp else 2.dp).clip(CircleShape).background(Color.White.copy(alpha = 0.35f))
                            .drawBehind {
                                val fill = if (active) progress().coerceIn(0f, 1f) else if (done) 1f else 0f
                                if (fill > 0f) {
                                    val width = size.width * fill
                                    val left = if (layoutDirection == LayoutDirection.Rtl) size.width - width else 0f
                                    drawRect(Color.White, topLeft = Offset(left, 0f), size = Size(width, size.height))
                                }
                            })
                    }
                }
                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(if (modern) 10.dp else theme.emDp(0.4f))) {
                    Box(Modifier.weight(1f)) {
                        val action = if (theme.presentation.storyOpenProfile) store.t("Profile") else store.t("Open chat")
                        Row(Modifier.then(if (onAuthor == null) Modifier else Modifier.onGloballyPositioned { area.author = it })
                            .semantics(mergeDescendants = true) {
                                if (onAuthor != null) {
                                    role = Role.Button
                                    onClick(label = action) { onAuthor(); true }
                                }
                            }.sizeIn(minHeight = 48.dp),
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(if (modern) 10.dp else theme.emDp(0.4f))) {
                            if (modern) TGModernChatAvatar(store, stories.avatar(group), 36.dp)
                            else TGChatAvatar(store, stories.avatar(group), theme.emDp(2f))
                            Column(Modifier.weight(1f, fill = false)) {
                                Text(stories.name(group), maxLines = 1, overflow = TextOverflow.Ellipsis,
                                    style = if (modern) theme.style(TGTextStyle.SUBHEADLINE, bold = true, color = Color.White) else theme.small(0.95f, Color.White, bold = true))
                                if (story != null) {
                                    val details = listOf(stories.ago(story.date), if (story.edited) store.t("edited") else "", if (story.pinned) "📌" else "")
                                        .filter { it.isNotEmpty() }.joinToString(" · ")
                                    if (details.isNotEmpty()) Text(details, maxLines = 1,
                                        style = if (modern) theme.style(TGTextStyle.CAPTION, color = Color.White.copy(alpha = 0.75f))
                                        else theme.small(0.78f, Color.White.copy(alpha = 0.75f)))
                                }
                            }
                        }
                    }
                    if (modern) {
                        if (story?.live != true) {
                            IconButton(onPause) { Icon(if (paused) TGModernIcons.Play else TGModernIcons.Pause, store.t(if (paused) "Play" else "Pause"), tint = Color.White) }
                            IconButton(onMenu) { Icon(Icons.Filled.MoreVert, store.t("More"), tint = Color.White) }
                        }
                        IconButton(leave) { Icon(Icons.Filled.Close, store.t("Cerrar"), tint = Color.White) }
                    } else {
                        if (story?.live != true) {
                            TGStoryClassicButton(if (paused) "▶" else "❚❚", store.t(if (paused) "Play" else "Pause"), action = onPause)
                            TGStoryClassicButton("⋯", store.t("More"), action = onMenu)
                        }
                        TGStoryClassicButton("×", store.t("Cerrar"), action = leave)
                    }
                }
            }
            Spacer(Modifier.weight(1f))
            // The footer
            if (story != null) {
                Column(Modifier.fillMaxWidth().background(Brush.verticalGradient(listOf(Color.Transparent, Color.Black.copy(alpha = 0.6f))))
                    .navigationBarsPadding().imePadding().padding(horizontal = if (modern) 14.dp else theme.emDp(0.6f)).padding(top = 28.dp, bottom = 10.dp),
                    verticalArrangement = Arrangement.spacedBy(if (modern) 10.dp else theme.emDp(0.45f))) {
                    if (story.caption.isNotEmpty()) {
                        Text(story.caption, style = if (modern) theme.style(TGTextStyle.BODY, color = Color.White) else theme.small(0.95f, Color.White))
                    }
                    if (group.own && !story.live) {
                        Row(Modifier.fillMaxWidth().horizontalScroll(rememberScrollState())) {
                            TextButton({ stories.close(); store.openPanel("story_editor", args = org.json.JSONObject().put("story_id", story.id)) }) {
                                Text(store.t("Edit story"), color = Color.White)
                            }
                            TextButton({ stories.close(); store.openPanel("friends") }) {
                                Text(store.t("Close friends"), color = Color.White)
                            }
                        }
                        story.views?.let { views ->
                            val style = if (modern) theme.style(TGTextStyle.FOOTNOTE, color = Color.White.copy(alpha = 0.8f))
                                else theme.small(0.85f, Color.White.copy(alpha = 0.8f))
                            FlowRow(Modifier.clip(RoundedCornerShape(6.dp)).clickable(role = Role.Button, onClickLabel = store.t("Viewers")) {
                                store.launch { stories.showSeers() }
                            }.padding(vertical = 6.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                Text(store.t("{count} views").replace("{count}", views.toString()), style = style)
                                story.reactions.take(4).forEach { reaction ->
                                    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(3.dp)) {
                                        TGReactionEmoji(store, reaction.emoji, style, 16.dp)
                                        Text(reaction.count.toString(), style = style)
                                    }
                                }
                            }
                        }
                    } else if (!story.live) {
                        Row(Modifier.fillMaxWidth().semantics { contentDescription = store.t("React") },
                            horizontalArrangement = Arrangement.spacedBy(if (modern) 4.dp else theme.emDp(0.2f), Alignment.CenterHorizontally)) {
                            TG_STORY_REACTIONS.forEach { emoji ->
                                val chosen = story.reaction == emoji
                                val shape = if (modern) CircleShape else RectangleShape
                                Box(Modifier.sizeIn(minWidth = 40.dp, minHeight = 40.dp).clip(shape)
                                    .background(if (chosen) Color.White.copy(alpha = 0.3f) else Color.Transparent)
                                    .then(if (chosen && !modern) Modifier.border(1.dp, Color.White, shape) else Modifier)
                                    .clickable(role = Role.Button) { store.launch { stories.react(emoji) } }
                                    .semantics { selected = chosen }, contentAlignment = Alignment.Center) {
                                    TGReactionEmoji(store, emoji, theme.style(TGTextStyle.BODY).copy(fontSize = if (modern) 24.sp else 22.sp),
                                        if (modern) 26.dp else 24.dp)
                                }
                            }
                        }
                        if (group.kind == "user") TGStoryReply(store, stories, story.id, modern, typing, onTyping)
                    }
                    if (!modern) {
                        val first = stories.state.value.groups?.firstOrNull()?.peer == group.peer && face.story == 0
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Box(Modifier.alpha(if (first) 0.4f else 1f)) {
                                TGStoryClassicButton(store.t("Previous"), store.t("Previous"), enabled = !first) { focus.clearFocus(); stories.move(-1) }
                            }
                            Text("${face.story + 1} / ${group.stories.size}", style = theme.small(0.85f, Color.White.copy(alpha = 0.75f)),
                                textAlign = TextAlign.Center, modifier = Modifier.weight(1f))
                            TGStoryClassicButton(store.t("Next"), store.t("Next")) { focus.clearFocus(); stories.move(1) }
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun TGStoryClassicButton(symbol: String, label: String, enabled: Boolean = true, action: () -> Unit) {
    val theme = LocalTGTheme.current
    Box(Modifier.sizeIn(minWidth = 44.dp, minHeight = 44.dp).clickable(enabled = enabled, role = Role.Button, onClickLabel = label, onClick = action)
        .semantics { contentDescription = label }, contentAlignment = Alignment.Center) {
        Text("[$symbol]", style = theme.small(1f, Color.White, bold = true))
    }
}

/** «Reply privately…»: sent to the person's chat, the field empties and the keyboard goes. */
@Composable
private fun TGStoryReply(store: TGStore, stories: TGStories, story: Long, modern: Boolean, typing: Boolean, onTyping: (Boolean) -> Unit) {
    val theme = LocalTGTheme.current
    val focus = LocalFocusManager.current
    var reply by remember(story) { mutableStateOf("") }
    // 5.1: one reply at a time: a second tap on «Send» before the answer sent it twice.
    var sending by remember(story) { mutableStateOf(false) }
    val send: () -> Unit = send@{
        val text = reply
        if (sending || text.isBlank()) return@send
        val peer = stories.state.value.currentGroup?.peer ?: return@send
        fun showing() = stories.state.value.let { it.viewing && !it.closing && it.currentGroup?.peer == peer && it.currentStory?.id == story }
        sending = true
        store.launch {
            try {
                if (showing() && stories.reply(text) && showing() && reply == text) {
                    reply = ""
                    focus.clearFocus()
                }
            } finally {
                sending = false
            }
        }
    }
    // 5.1: the keyboard closed with «back» leaves the field focused; the story stood still until it was tapped.
    val keyboard = tgKeyboardUp()
    var keyboardSeen by remember { mutableStateOf(false) }
    LaunchedEffect(keyboard, typing) {
        if (keyboard && typing) keyboardSeen = true
        else if (!keyboard && keyboardSeen) {
            keyboardSeen = false
            if (typing) focus.clearFocus()
        }
    }
    val shape = if (modern) CircleShape else RectangleShape
    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(if (modern) 8.dp else theme.emDp(0.4f))) {
        BasicTextField(reply, { reply = it }, singleLine = true,
            textStyle = (if (modern) theme.style(TGTextStyle.BODY, color = Color.White) else theme.small(0.95f, Color.White)),
            cursorBrush = SolidColor(Color.White),
            keyboardOptions = KeyboardOptions(imeAction = ImeAction.Send), keyboardActions = KeyboardActions(onSend = { send() }),
            modifier = Modifier.weight(1f).onFocusChanged { onTyping(it.isFocused) }.semantics { contentDescription = store.t("Reply privately…") },
            decorationBox = { field ->
                Box(Modifier.fillMaxWidth().clip(shape).background(Color.White.copy(alpha = 0.12f))
                    .border(1.dp, Color.White.copy(alpha = if (typing) 0.9f else 0.4f), shape).padding(horizontal = 12.dp, vertical = 9.dp)) {
                    if (reply.isEmpty()) Text(store.t("Reply privately…"), maxLines = 1,
                        style = if (modern) theme.style(TGTextStyle.BODY, color = Color.White.copy(alpha = 0.6f)) else theme.small(0.95f, Color.White.copy(alpha = 0.6f)))
                    field()
                }
            })
        if (modern) {
            IconButton(send, enabled = !sending && reply.isNotBlank()) { Icon(Icons.AutoMirrored.Filled.Send, store.t("Send"), tint = Color.White) }
        } else {
            TGStoryClassicButton(store.t("Send"), store.t("Send"), enabled = !sending && reply.isNotBlank(), action = send)
        }
    }
}

// ---- the photo or the video

/** A story's picture or video, filling the width; says when it is ready (marked seen and the clock starts), how
 *  far a video has played and when it ended. Each showing downloads it once (its own `view`). */
@Composable
private fun TGStoryMedia(store: TGStore, stories: TGStories, group: TGStoryGroup, story: TGStory, stopped: Boolean, modern: Boolean,
                         ready: () -> Unit, progress: (Float) -> Unit, ended: () -> Unit) {
    val theme = LocalTGTheme.current
    // The page's callbacks change when the cube turns it away: the player and the clock keep asking the latest.
    val onReady by rememberUpdatedState(ready)
    val onProgress by rememberUpdatedState(progress)
    val onEnded by rememberUpdatedState(ended)
    val view = remember { java.util.UUID.randomUUID().toString() }
    val url = remember { stories.url(group, story, view) }
    var failed by remember { mutableStateOf(false) }
    Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
        if (failed) {
            Text(store.t("Media unavailable."), style = if (modern) theme.style(TGTextStyle.BODY, color = Color.White) else theme.small(1f, Color.White))
        } else if (story.video) {
            var player by remember { mutableStateOf<TGStoryVideo?>(null) }
            var started by remember { mutableStateOf(false) }
            AndroidView(
                factory = { context ->
                    TGStoryVideo(context, Uri.parse(url), playing = !stopped,
                        started = { started = true; onReady() }, ended = { onEnded() }, failed = { failed = true }).also { player = it }
                },
                onRelease = { it.release() },
                modifier = Modifier.fillMaxSize(),
            )
            if (!started) CircularProgressIndicator(Modifier.size(32.dp), color = Color.White, strokeWidth = 2.dp)
            // Pause synchronously, even if the host stops scheduling composition frames.
            val lifecycle = LocalView.current.findViewTreeLifecycleOwner()?.lifecycle
            DisposableEffect(player, lifecycle, stopped) {
                val current = player
                fun sync() = current?.play(!stopped && lifecycle?.currentState?.isAtLeast(Lifecycle.State.RESUMED) == true)
                val observer = LifecycleEventObserver { _, _ -> sync() }
                lifecycle?.addObserver(observer)
                sync()
                onDispose { lifecycle?.removeObserver(observer) }
            }
            LaunchedEffect(player, stopped) {
                if (stopped) return@LaunchedEffect
                val playing = player ?: return@LaunchedEffect
                while (true) {
                    delay(100)
                    playing.progress?.let { onProgress(it) }
                }
            }
        } else {
            // 5.0.1: from memory when it was seen or fetched ahead (TGStoryPictures), else loaded once.
            val memory = remember { TGStoryPictures.key(stories, group.peer, story.id) }
            val picture by produceState<Any?>(TGStoryPictures.cache.get(memory) ?: Unit, url) {
                if (value !is ImageBitmap) value = TGStoryPictures.load(memory, url) ?: false
            }
            when (val shown = picture) {
                is ImageBitmap -> {
                    Image(shown, null, contentScale = ContentScale.Fit, modifier = Modifier.fillMaxSize())
                    LaunchedEffect(shown) { onReady() }
                }
                false -> LaunchedEffect(Unit) { failed = true }
                else -> CircularProgressIndicator(Modifier.size(32.dp), color = Color.White, strokeWidth = 2.dp)
            }
        }
    }
}

/** A story's video on a TextureView, so it turns with the cube and fades with the viewer; no controls (the
 *  viewer's taps belong to the stories). The picture keeps its proportions. */
private class TGStoryVideo(context: Context, private val uri: Uri, private var playing: Boolean, private val started: () -> Unit,
                           private val ended: () -> Unit, private val failed: () -> Unit)
    : FrameLayout(context), TextureView.SurfaceTextureListener {
    private val texture = TextureView(context)
    private var player: MediaPlayer? = null
    private var surface: Surface? = null
    private var prepared = false
    private var pictureWidth = 0
    private var pictureHeight = 0

    init {
        addView(texture, LayoutParams(LayoutParams.MATCH_PARENT, LayoutParams.MATCH_PARENT, Gravity.CENTER))
        texture.surfaceTextureListener = this
    }

    /** How far it has played, 0…1; null until it is ready. */
    val progress: Float?
        get() {
            val current = player ?: return null
            if (!prepared) return null
            // 5.1: a player that failed meanwhile throws instead of answering.
            return runCatching {
                val duration = current.duration
                if (duration > 0) (current.currentPosition.toFloat() / duration).coerceIn(0f, 1f) else null
            }.getOrNull()
        }

    fun play(on: Boolean) {
        playing = on
        val current = player ?: return
        if (!prepared) return
        // 5.1: isPlaying, start and pause throw on a player in its error state (the error is shown apart).
        try {
            if (on && !current.isPlaying) current.start() else if (!on && current.isPlaying) current.pause()
        } catch (_: IllegalStateException) {
        }
    }

    override fun onSurfaceTextureAvailable(texture: SurfaceTexture, width: Int, height: Int) {
        val target = Surface(texture).also { surface = it }
        player = MediaPlayer().apply {
            setSurface(target)
            setOnPreparedListener {
                prepared = true
                if (playing) it.start()
                started()
            }
            setOnVideoSizeChangedListener { _, w, h -> pictureWidth = w; pictureHeight = h; requestLayout() }
            setOnCompletionListener { ended() }
            setOnErrorListener { _, _, _ -> failed(); true }
            try {
                setDataSource(context, uri)
                prepareAsync()
            } catch (_: Exception) {
                failed()
            }
        }
    }

    override fun onSurfaceTextureSizeChanged(texture: SurfaceTexture, width: Int, height: Int) = Unit
    override fun onSurfaceTextureUpdated(texture: SurfaceTexture) = Unit
    override fun onSurfaceTextureDestroyed(texture: SurfaceTexture): Boolean {
        release()
        return true
    }

    fun release() {
        player?.release()
        player = null
        prepared = false
        surface?.release()
        surface = null
    }

    override fun onMeasure(widthMeasureSpec: Int, heightMeasureSpec: Int) {
        super.onMeasure(widthMeasureSpec, heightMeasureSpec)
        if (pictureWidth > 0 && pictureHeight > 0) {
            val scale = minOf(measuredWidth / pictureWidth.toFloat(), measuredHeight / pictureHeight.toFloat())
            texture.measure(MeasureSpec.makeMeasureSpec((pictureWidth * scale).toInt(), MeasureSpec.EXACTLY),
                MeasureSpec.makeMeasureSpec((pictureHeight * scale).toInt(), MeasureSpec.EXACTLY))
        }
    }
}

/** 5.0.1: story photos kept in memory a while, by account, person and story, and the next one fetched ahead:
 *  a tap shows it at once instead of a spinner. Decoded at screen size by the shared loader. */
internal object TGStoryPictures {
    val cache = TGImageCache(48, 96)

    fun key(stories: TGStories, peer: Long, story: Long) = "${stories.owner}/$peer/$story"

    suspend fun load(key: String, url: String): ImageBitmap? =
        cache.get(key) ?: fetchImage(url, maxSide = 2560, fit = true)?.also { cache.keep(key, it, cache.maxSize()) }
}
