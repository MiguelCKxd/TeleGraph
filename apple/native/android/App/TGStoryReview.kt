package org.tgas.nativeui

import androidx.compose.foundation.*
import androidx.compose.foundation.gestures.detectDragGestures
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.automirrored.filled.ArrowForward
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.semantics.*
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.IntOffset
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.*
import kotlin.math.roundToInt

@Composable
internal fun TGStoryReview(s: TGStoryStudio, visible: Boolean) {
    val context = LocalContext.current
    val theme = LocalTGTheme.current
    val t = s.t
    val policy = s.policy
    val source = s.media
    val remaining = (source?.pieces?.size ?: 1) - s.published
    val caption = s.plan.caption
    val valid = policy != null && policy.accepts(remaining) && s.plan.validAudience &&
        caption.codePointCount(0, caption.length) <= policy.limit && !s.busy && visible
    Column(Modifier.fillMaxSize()) {
        Row(Modifier.fillMaxWidth().padding(end = 8.dp), verticalAlignment = Alignment.CenterVertically) {
            IconButton(s::back, enabled = !s.busy) { Icon(Icons.AutoMirrored.Filled.ArrowBack,
                t(if (s.active && s.external) "Cerrar" else "Cancelar"), tint = theme.controlStrong) }
            Text(t(if (s.stream) "Live" else "Preview story"), Modifier.weight(1f), maxLines = 2, overflow = TextOverflow.Ellipsis,
                style = theme.style(TGTextStyle.SUBHEADLINE, bold = true, color = theme.title))
            if (s.active) TGComposeButton(t("End live stream"), s.modern, { s.modal = "stop" }, danger = true)
            else if (!s.stream) TGComposeButton(t("Publish story"), s.modern,
                { if (remaining > 1 || s.published > 0) s.modal = "split" else s.send(context) }, primary = true, enabled = valid)
        }
        Column(Modifier.fillMaxWidth().verticalScroll(rememberScrollState()).padding(start = 16.dp, end = 16.dp, bottom = 36.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp)) {
            if (s.active) TGStoryBroadcast(s, visible)
            else {
                if (source != null) {
                    TGStoryPreview(s, source, visible && !s.busy)
                    if (s.published > 0) Text(t("Parts already published") + " · " + s.published + " / " + source.pieces.size,
                        color = theme.strong)
                }
                if (policy == null) {
                    if (s.loadFailed) TGComposeButton(t("Reintentar"), s.modern, { s.retry++ })
                    else CircularProgressIndicator(color = theme.strong)
                } else {
                    val destinations = policy.targets.map { it.id to it.name }
                    TGStoryChoice(t(if (s.stream) "Start live story as" else "Post as"), s.plan.peer, destinations,
                        enabled = s.published == 0) { peer ->
                        if (peer != s.plan.peer) {
                            s.streamKey = null
                            s.policy = null
                            s.plan = s.plan.target(peer)
                        }
                    }
                    if (!policy.accepts(remaining)) {
                        Text(policy.record.optString("error").ifBlank { t(if (remaining > 1)
                            "There are not enough available stories for this video." else "Story limit reached.") },
                            color = theme.danger)
                        TGComposeButton(t("Reintentar"), s.modern, { s.retry++ })
                    }
                    if (s.published == 0) {
                        TGStoryCaption(s, policy)
                        if (s.plan.peer == 0L) {
                            TGStoryChoice(t("Who can see your story?"), s.plan.audience,
                                (TG_STORY_AUDIENCES + ("selected" to "Selected people")).map { it.first to t(it.second) }) {
                                s.plan = s.plan.copy(audience = it)
                                if (it == "selected") s.modal = "include"
                            }
                            if (s.plan.audience != "close") {
                                val select = s.plan.audience == "selected"
                                val selected = if (select) s.plan.include else s.plan.exclude
                                TGComposeButton(t(if (select) "Selected people" else "Exclude people") + " · " + selected.size,
                                    s.modern, { s.modal = if (select) "include" else "exclude" })
                            }
                        }
                        TGComposeToggle(t("Post to my profile"), s.plan.pinned, { s.plan = s.plan.copy(pinned = it) }, s.modern)
                        TGComposeToggle(t("Allow screenshots"), s.plan.screenshots, { s.plan = s.plan.copy(screenshots = it) }, s.modern)
                        if (!s.stream) {
                            TGStoryChoice(t("Story duration"), s.plan.period, policy.periods.map { it to "${it/3600} h" }) {
                                s.plan = s.plan.copy(period = it)
                            }
                            val albums = policy.rows("albums")
                            if (albums.isNotEmpty()) {
                                var more by remember(policy) { mutableStateOf(false) }
                                Box {
                                    TGComposeButton(t("Story albums") + " · " + s.plan.albums.size, s.modern, { more = true })
                                    TGPlainDropdown(more, { more = false }) {
                                        albums.forEach { album ->
                                            val id = album.optLong("id")
                                            item(album.optString("title"), checked = id in s.plan.albums) {
                                                val values = s.plan.albums
                                                s.plan = s.plan.copy(albums = if (id in values) values - id else values + id)
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                    if (s.stream) TGStoryLiveSetup(s, policy, valid)
                    if (policy.slots >= 0) Text(t("Available stories") + " · " + policy.slots, color = theme.secondary)
                    var limits by remember { mutableStateOf(false) }
                    TGComposeToggle(t("Story limits"), limits, { limits = it }, s.modern)
                    if (limits) listOf("active_limit" to "Active story limit", "weekly" to "Weekly limit",
                        "monthly" to "Monthly limit").forEach { (key, label) ->
                        policy.record.optInt(key, -1).takeIf { it >= 0 }?.let { Text(t(label) + " · " + it, color = theme.secondary) }
                    }
                }
            }
        }
    }
    when (s.modal) {
        "discard" -> AlertDialog(s::back, title = { Text(t("Discard this story?")) },
            text = { if (s.draft.media != null) Text(t("The previous draft will be replaced.")) },
            confirmButton = { TextButton({ s.modal = ""; s.saveDraft() }) { Text(t("Save draft")) } },
            dismissButton = {
                TextButton(s::back) { Text(t("Cancelar")) }
                TextButton({ s.modal = ""; s.close() }) { Text(t("Discard draft"), color = theme.danger) }
            })
        "split" -> TGStoryConfirm(s, if (s.published == 0) t("Split into {count} stories and publish?").replace("{count}", remaining.toString())
            else t("Review the published parts before trying again.") + "\n" + t("Parts already published") + " · ${s.published}/${s.published + remaining}",
            t("Publish story"), valid) { s.send(context) }
        "photo" -> if (source != null) TGPhotoEditor(s.store, source.file.toURI().toString(), { s.modal = "" }) { result ->
            val copy = context.storyTemp("png")
            var accepted = false
            try {
                withContext(Dispatchers.IO) { result.copyTo(copy, overwrite = true) }
                if (s.current() && source == s.media) {
                    s.media = TGStorySource(copy)
                    source.file.delete()
                    accepted = true
                }
                accepted
            } finally { if (!accepted) copy.delete() }
        }
        "music", "include", "exclude" -> TGStoryPeopleOrMusic(s)
        "link", "location", "reaction", "weather" -> TGStoryElement(s)
    }
}

@Composable
internal fun TGStoryConfirm(s: TGStoryStudio, question: String, confirm: String, enabled: Boolean = true, action: () -> Unit) {
    AlertDialog(s::back, text = { Text(question) }, confirmButton = {
        TextButton({ s.modal = ""; action() }, enabled = enabled && !s.busy) { Text(confirm) }
    }, dismissButton = { TextButton(s::back) { Text(s.t("Cancelar")) } })
}

@Composable
private fun <T> TGStoryChoice(title: String, current: T, options: List<Pair<T,String>>, enabled: Boolean = true, choose: (T) -> Unit) {
    val theme = LocalTGTheme.current
    var open by remember { mutableStateOf(false) }
    val interactive = options.size > 1 && enabled
    Box {
        Row(Modifier.fillMaxWidth().clip(RoundedCornerShape(14.dp)).background(theme.panel)
            .clickable(enabled = interactive) { open = true }.padding(12.dp), verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            Text(title, Modifier.weight(1f), style = theme.style(TGTextStyle.SUBHEADLINE, color = theme.text))
            Text(options.firstOrNull { it.first == current }?.second.orEmpty(), Modifier.weight(1f), maxLines = 2,
                overflow = TextOverflow.Ellipsis, style = theme.style(TGTextStyle.SUBHEADLINE,
                    color = if (interactive) theme.controlStrong else theme.secondary))
            if (interactive) Icon(Icons.Filled.ArrowDropDown, null, tint = theme.controlStrong)
        }
        TGPlainDropdown(open, { open = false }) {
            options.forEach { (value, label) -> item(label, checked = value == current) { choose(value) } }
        }
    }
}

@Composable
private fun ColumnScope.TGStoryPreview(s: TGStoryStudio, source: TGStorySource, visible: Boolean) {
    val t = s.t
    val theme = LocalTGTheme.current
    val context = LocalContext.current
    val parts = source.pieces
    var index by remember(source, s.published) { mutableIntStateOf(s.published.coerceIn(0, parts.lastIndex)) }
    val interval = parts[index]
    val clip = remember(source, index) {
        if (source.video) TGVideoClip(source.file, false, interval.first, interval.last + 1) else null
    }
    val play = remember(source.file, visible) {
        if (!visible || clip == null) null else runCatching {
            TGVideoPlayback(context, listOf(clip.item()), audible = true, loop = true, initiallyMuted = s.plan.muted)
        }.getOrNull()
    }
    DisposableEffect(play) { onDispose { play?.release() } }
    LaunchedEffect(play, s.modal) { if (s.modal.isNotEmpty()) play?.pause() }
    var previous by remember(play) { mutableStateOf(clip) }
    LaunchedEffect(play, clip, s.plan.muted) {
        if (play != null && clip != null) {
            if (previous != clip) play.playItems(listOf(clip.item()))
            previous = clip
            play.mute(s.plan.muted)
        }
    }
    BoxWithConstraints(Modifier.align(Alignment.CenterHorizontally).heightIn(max = 322.dp).aspectRatio(9f/16f)
        .clip(RoundedCornerShape(18.dp)).background(Color.Black), contentAlignment = Alignment.Center) {
        if (source.video) {
            play?.Picture()
            if (s.busy) Text(t("Preparing video"), color = Color.White)
            if (play?.failed == true || (visible && play == null)) Text(t("Video processing failed."), color = Color.White)
        } else {
            val photo by produceState<android.graphics.Bitmap?>(null, source.file) {
                value = withContext(Dispatchers.IO) { runCatching { decodePhoto(source.file, 720) }.getOrNull() }
            }
            photo?.let { Image(it.asImageBitmap(), t("Photo"), Modifier.fillMaxSize(), contentScale = ContentScale.Crop) }
                ?: CircularProgressIndicator(color = Color.White)
        }
        val w = constraints.maxWidth
        val h = constraints.maxHeight
        s.plan.areas.forEachIndexed { at, marker ->
            val dims = Modifier.width(maxWidth * marker.width / 100).height(maxHeight * marker.height / 100)
            val drag = if (s.published > 0) Modifier else Modifier.pointerInput(at, w, h) {
                detectDragGestures { event, move ->
                    event.consume()
                    val rows = s.plan.areas.toMutableList()
                    rows.getOrNull(at)?.let { original ->
                        rows[at] = original.moved(move.x * 100f / w, move.y * 100f / h)
                        s.plan = s.plan.copy(areas = rows)
                    }
                }
            }
            Box(Modifier.align(androidx.compose.ui.AbsoluteAlignment.TopLeft).absoluteOffset {
                IntOffset((w * (marker.x-marker.width/2f)/100f).roundToInt(), (h * (marker.y-marker.height/2f)/100f).roundToInt())
            }.then(dims).clip(RoundedCornerShape(10.dp)).background(Color.Black.copy(.7f)).then(drag),
                contentAlignment = Alignment.Center) {
                Text(marker.label, maxLines = 1, overflow = TextOverflow.Ellipsis,
                    color = if (marker.type == "weather") Color(marker.data.optInt("color")) else Color.White)
            }
        }
    }
    if (source.video) {
        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.Center) {
            if (parts.size > 1) IconButton({ index-- }, enabled = index > s.published) {
                Icon(Icons.AutoMirrored.Filled.ArrowBack, t("Previous"), tint = if (index > s.published) theme.controlStrong else theme.muted)
            }
            Text((if (parts.size > 1) t("Part") + " ${index+1}/${parts.size} · " else "") +
                "%.1f s".format((interval.last - interval.first + 1) / 1000f), color = theme.text)
            if (parts.size > 1) IconButton({ index++ }, enabled = index < parts.lastIndex) {
                Icon(Icons.AutoMirrored.Filled.ArrowForward, t("Next"), tint = if (index < parts.lastIndex) theme.controlStrong else theme.muted)
            }
            TGComposeButton(t(if (play?.playing == true) "Pause" else "Play"), s.modern, { play?.toggle() }, enabled = play != null)
        }
    }
    if (s.published > 0) return
    if (clip != null) {
        TGComposeToggle(t("Mute video"), s.plan.muted, { s.plan = s.plan.copy(muted = it) }, s.modern)
        Text(t("Video cover"), color = theme.text)
        Slider(s.plan.cover.coerceIn(interval).toFloat(), {
            val ms = it.toLong().coerceIn(interval)
            play?.pause()
            play?.previewAt(listOf(clip), ms - clip.from)
            s.plan = s.plan.copy(cover = ms)
        }, valueRange = interval.first.toFloat()..interval.last.toFloat())
        var trim by remember { mutableStateOf(false) }
        TGComposeToggle(t("Trim video"), trim, { trim = it }, s.modern)
        if (trim) {
            var start by remember(source) { mutableFloatStateOf(source.from.toFloat()) }
            var end by remember(source) { mutableFloatStateOf(source.until.toFloat()) }
            Text(t("Start time") + " %.2f s · ".format(start/1000f) + t("End time") + " %.2f s".format(end/1000f), color = theme.text)
            RangeSlider(start..end, {
                if (it.endInclusive - it.start >= minOf(500f, source.duration.toFloat())) { start = it.start; end = it.endInclusive }
            }, valueRange = 0f..source.duration.toFloat(), onValueChangeFinished = {
                val a = start.toLong().coerceIn(0, source.duration - 1)
                val b = end.toLong().coerceIn(a + 1, source.duration)
                s.media = source.copy(from = a, until = b)
                s.plan = s.plan.copy(cover = s.plan.cover.coerceIn(a, b - 1))
            })
        }
    }
    Row(Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        if (clip == null) TGComposeButton(t("Edit"), s.modern, { s.modal = "photo" })
        TGComposeButton(t("Retake"), s.modern, {
            source.file.delete()
            s.media = null
            s.plan = s.plan.copy(cover = 0L, muted = false, areas = emptyList())
        })
        TGComposeButton(t("Music"), s.modern, { s.modal = "music" })
        if (s.plan.areas.size < 32) {
            val policy = s.policy
            if (policy?.record?.optBoolean("links") == true) TGComposeButton(t("Add link"), s.modern, { s.modal = "link" })
            if (s.plan.areas.count { it.type == "reaction" } < (policy?.record?.optInt("reactions") ?: 0))
                TGComposeButton(t("Add reaction"), s.modern, { s.modal = "reaction" })
            TGComposeButton(t("Add weather"), s.modern, { s.modal = "weather" })
            TGComposeButton(t("Add location"), s.modern, { s.modal = "location" })
        }
    }
    s.plan.music?.let { song -> TGStoryTag(s, "♫ " + song.optString("title")) { s.plan = s.plan.copy(music = null) } }
    if (s.plan.areas.isNotEmpty()) Text(t("Move elements by dragging them on the preview."), color = theme.secondary)
    s.plan.areas.forEachIndexed { at, marker ->
        TGStoryTag(s, marker.label) { s.plan = s.plan.copy(areas = s.plan.areas.filterIndexed { i,_ -> i != at }) }
    }
}

@Composable
internal fun TGStoryTag(s: TGStoryStudio, label: String, remove: () -> Unit) {
    val theme = LocalTGTheme.current
    Row(Modifier.fillMaxWidth().clip(RoundedCornerShape(16.dp)).background(theme.panel).padding(start = 12.dp),
        verticalAlignment = Alignment.CenterVertically) {
        Text(label, Modifier.weight(1f), maxLines = 1, overflow = TextOverflow.Ellipsis, color = theme.text)
        IconButton(remove) { Icon(Icons.Filled.Close, s.t("Remove"), tint = theme.controlStrong) }
    }
}
