// 4.0 phase 3s: «Llamadas» drawn in both designs. The call on now covers the screens as app.js's call layer: in
// «Clásico» a framed panel with its «[ Button ]» row, in «Moderno» a full-screen call with round buttons. A group
// call lists its participants and can be minimised: a pill in «Clásico», a bubble to drag to either side in «Moderno».
// The history is a screen of its own («Todas» and «Perdidas»), and the sheets (a voice chat, a participant, the
// volume, inviting and a conference) rise over any screen. The model is TGCalls.kt; as native/ios/App/TGCallsViews.swift.
package org.tgas.nativeui

import android.content.Intent
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.selection.toggleable
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.Person
import androidx.compose.material.icons.filled.Info
import androidx.compose.material.icons.filled.Delete
import androidx.compose.material3.Checkbox
import androidx.compose.material3.CheckboxDefaults
import androidx.compose.ui.platform.LocalClipboardManager
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.AnnotatedString
import android.graphics.BitmapFactory
import androidx.activity.compose.BackHandler
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.detectDragGestures
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.absoluteOffset
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.systemBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.KeyboardArrowDown
import androidx.compose.material.icons.filled.MoreVert
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilledTonalButton
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.SegmentedButton
import androidx.compose.material3.SegmentedButtonDefaults
import androidx.compose.material3.SingleChoiceSegmentedButtonRow
import androidx.compose.material3.Slider
import androidx.compose.material3.SliderDefaults
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.key
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.platform.LocalSoftwareKeyboardController
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.IntOffset
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.launch
import kotlin.math.roundToInt

private val CALL_RED = Color(0xFFFF3B30)
private val CALL_GREEN = Color(0xFF34C759)

/** «Call» and «Video call» of a profile: someone else, not a bot (app.js profile `dial`). Here, beside the screens,
 *  so TGCalls.kt keeps to the store's own types. */
internal fun TGCalls.dials(profile: TGProfile): Boolean =
    state.value.available && featureOn && profile.person && !profile.bot

// ---- the call layer

/** The call on now (or a group's), over the screens; nothing when there is none. */
@Composable
internal fun TGCallLayer(store: TGStore, modern: Boolean) {
    val calls = store.calls
    val state by calls.state.collectAsState()
    val call = state.call
    val group = state.group
    // 5.1: a call that rings while typing puts the keyboard away (the text stays), so its buttons have the room.
    val keyboard = LocalSoftwareKeyboardController.current
    val focus = LocalFocusManager.current
    LaunchedEffect(call?.token) {
        if (call != null) {
            focus.clearFocus()
            keyboard?.hide()
        }
    }
    when {
        call != null -> {
            // The screens under the call stay where they are: the system's back does not reach them.
            BackHandler {}
            if (modern) TGModernPrivateCall(store, calls, call) else TGClassicPrivateCall(store, calls, call)
        }
        group != null && state.minimised -> TGCallBubble(store, calls, group, modern)
        group != null -> {
            BackHandler { calls.minimise(true) }
            if (modern) TGModernGroupCall(store, calls, group, state.details) else TGClassicGroupCall(store, calls, group, state.details)
        }
    }
}

/** A picture of the call, decoded once per frame.
 *  5.1: decoded during composition on the main thread, and collected by the whole call screen. Now only this
 *  picture follows its camera's bytes, decodes them away from the main thread and keeps the last frame meanwhile. */
@Composable
internal fun rememberFrame(picture: TGCallPicture?): ImageBitmap? =
    androidx.compose.runtime.produceState(picture?.decoded as? ImageBitmap, picture) {
        picture?.bytes?.collect { bytes ->
            kotlinx.coroutines.withContext(kotlinx.coroutines.Dispatchers.Default) {
                runCatching { BitmapFactory.decodeByteArray(bytes, 0, bytes.size)?.asImageBitmap() }.getOrNull()
            }?.let { value = it; picture.decoded = it }
        }
    }.value

/** Taps on the dimmed screen around the call stay with it. */
private fun Modifier.tgCallBlocker(): Modifier = clickable(MutableInteractionSource(), indication = null) {}

/** The call's pictures: the other person's (or the participant shown) filling it, your camera small in a corner. */
@Composable
private fun TGCallPictures(frames: TGCallFrames, modern: Boolean) {
    val theme = LocalTGTheme.current
    val remote = rememberFrame(frames.remote)
    val local = rememberFrame(frames.local)
    if (remote == null && local == null) return
    val shape = if (modern) RoundedCornerShape(18.dp) else theme.buttonShape
    // 5.1: at most 40% of the screen's height: in landscape the picture pushed «Hang up» off the screen.
    val tallest = minOf(if (modern) 420.dp else 260.dp, LocalConfiguration.current.screenHeightDp.dp * 0.4f)
    // A frame is a few hundred pixels: its own shape, as wide as there is room (as iOS's scaledToFit), not its size.
    fun ImageBitmap.ratio() = if (height > 0) width.toFloat() / height else 4f / 3f
    Box(Modifier.fillMaxWidth(), contentAlignment = Alignment.Center) {
        if (remote != null) {
            Image(remote, null, contentScale = ContentScale.Fit,
                modifier = Modifier.heightIn(max = tallest).aspectRatio(remote.ratio()).clip(shape))
        } else Spacer(Modifier.fillMaxWidth().height(120.dp))
        if (local != null) {
            val small = if (modern) RoundedCornerShape(12.dp) else theme.buttonShape
            Image(local, null, contentScale = ContentScale.Fit,
                modifier = Modifier.align(Alignment.BottomEnd).padding(8.dp).width(if (modern) 110.dp else 90.dp)
                    .aspectRatio(local.ratio()).clip(small)
                    .then(if (modern) Modifier else Modifier.border(1.dp, theme.line, small)))
        }
    }
}

/** A group call's cameras, two to a row. */
@Composable
private fun TGCallTiles(frames: TGCallFrames, modern: Boolean) {
    if (frames.tiles.isEmpty()) return
    val theme = LocalTGTheme.current
    val shape = if (modern) RoundedCornerShape(12.dp) else theme.buttonShape
    Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
        frames.tiles.chunked(2).forEach { row ->
            Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                row.forEach { (ssrc, camera) ->
                    key(ssrc) {
                        val picture = rememberFrame(camera)
                        Box(Modifier.weight(1f).height(110.dp).clip(shape).background(Color.Black)) {
                            if (picture != null) Image(picture, null, contentScale = ContentScale.Crop, modifier = Modifier.fillMaxSize())
                        }
                    }
                }
                if (row.size == 1) Spacer(Modifier.weight(1f))
            }
        }
    }
}

// ---- a private call

/** «Clásico»: the panel of app.js's call sheet: who, its state, the key's emojis, the pictures and its buttons. */
@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun TGClassicPrivateCall(store: TGStore, calls: TGCalls, call: TGCall) {
    val theme = LocalTGTheme.current
    val frames by calls.frames.collectAsState()
    val act = { action: String, video: Boolean?, value: Boolean? -> store.launch { calls.act(action, video, value) } }
    // 5.1: in landscape the panel was taller than the screen and its buttons («Hang up» too) were cut off; it scrolls.
    Box(Modifier.fillMaxSize().background(Color.Black.copy(alpha = 0.45f)).tgCallBlocker(), contentAlignment = Alignment.BottomCenter) {
        Column(
            Modifier.fillMaxWidth().background(theme.fill(theme.panel)).tgTopLine(theme.text).tgCallBlocker().navigationBarsPadding()
                .verticalScroll(rememberScrollState())
                .padding(theme.emDp(0.6f)).semantics { contentDescription = store.t("Call") },
            verticalArrangement = Arrangement.spacedBy(theme.emDp(0.45f)),
        ) {
            TGSheetTitle(calls.name(call))
            Text(calls.status(call, group = false), style = theme.small(0.9f, theme.muted),
                modifier = Modifier.padding(horizontal = theme.emDp(0.4f)))
            if (call.emojis.isNotEmpty()) {
                Text(call.emojis, fontSize = 30.sp, modifier = Modifier.padding(horizontal = theme.emDp(0.4f)))
            }
            if (call.active) TGCallPictures(frames, modern = false)
            FlowRow(Modifier.padding(top = theme.emDp(0.3f)), horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.4f)),
                verticalArrangement = Arrangement.spacedBy(theme.emDp(0.4f))) {
                if (call.state == "incoming") {
                    TGButton(store.t("Accept"), { act("accept", null, null) }, primary = true)
                    if (call.video) TGButton(store.t("Answer with video"), { act("accept", true, null) })
                    TGButton(store.t("Decline"), { act("end", null, null) }, danger = true)
                } else {
                    if (call.active && call.canPip && (call.video || call.remoteVideo || call.screen)) {
                        TGButton(store.t("Picture in Picture"), { store.launch { calls.pip(group = false) } })
                    }
                    if (call.active) {
                        TGButton(store.t(if (call.muted) "Unmute microphone" else "Mute microphone"), { act("mute", null, !call.muted) })
                    }
                    if (call.active && !call.screen) {
                        TGButton(store.t(if (call.video) "Stop camera" else "Start camera"), { act("camera", null, !call.video) })
                    }
                    if (call.active && call.canShareScreen) {
                        TGButton(store.t(if (call.screen) "Stop sharing screen" else "Share screen"), { act("screen", null, !call.screen) })
                    }
                    TGButton(store.t("Hang up"), { act("end", null, null) }, danger = true)
                }
            }
        }
    }
}

/** «Moderno»: a full-screen call with round buttons. */
@Composable
private fun TGModernPrivateCall(store: TGStore, calls: TGCalls, call: TGCall) {
    val theme = LocalTGTheme.current
    val frames by calls.frames.collectAsState()
    val act = { action: String, video: Boolean?, value: Boolean? -> store.launch { calls.act(action, video, value) } }
    val name = calls.name(call)
    Box(Modifier.fillMaxSize().background(Color.Black)
        .background(Brush.verticalGradient(listOf(theme.strong.copy(alpha = 0.35f), Color.Black.copy(alpha = 0.92f))))
        .tgCallBlocker().systemBarsPadding().padding(horizontal = 20.dp)) {
        // 5.1: it scrolls when it is taller than the screen (a phone in landscape cut off its buttons and «Hang up»);
        // otherwise the weights still centre it.
        Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()), horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.spacedBy(14.dp)) {
            Spacer(Modifier.weight(1f))
            if (call.active && (frames.remote != null || frames.local != null)) TGCallPictures(frames, modern = true)
            else TGModernChatAvatar(store, store.chats.state.value.chat(call.peer) ?: TGChat(id = call.peer, name = name), 112.dp)
            Text(name, style = theme.style(TGTextStyle.TITLE2, bold = true, color = Color.White), textAlign = TextAlign.Center)
            Text(calls.status(call, group = false), style = theme.style(TGTextStyle.BODY, color = Color.White.copy(alpha = 0.75f)))
            if (call.emojis.isNotEmpty()) Text(call.emojis, fontSize = 34.sp)
            Spacer(Modifier.weight(1f))
            if (call.state == "incoming") {
                Row(horizontalArrangement = Arrangement.spacedBy(28.dp)) {
                    TGRoundCallButton(TGModernIcons.CallEnd, store.t("Decline"), tint = CALL_RED) { act("end", null, null) }
                    if (call.video) {
                        TGRoundCallButton(TGModernIcons.Videocam, store.t("Answer with video"), tint = CALL_GREEN) { act("accept", true, null) }
                    }
                    TGRoundCallButton(TGModernIcons.Call, store.t("Accept"), tint = CALL_GREEN) { act("accept", null, null) }
                }
            } else {
                // The controls on one row and «Hang up» under them: five buttons in a row do not fit a phone.
                if (call.active) {
                    Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                        TGRoundCallButton(if (call.muted) TGModernIcons.MicOff else TGModernIcons.Mic,
                            store.t(if (call.muted) "Unmute microphone" else "Mute microphone"), on = call.muted) { act("mute", null, !call.muted) }
                        if (!call.screen) {
                            TGRoundCallButton(if (call.video) TGModernIcons.Videocam else TGModernIcons.VideocamOff,
                                store.t(if (call.video) "Stop camera" else "Start camera"), on = call.video) { act("camera", null, !call.video) }
                        }
                        if (call.canShareScreen) {
                            TGRoundCallButton(TGModernIcons.ScreenShare, store.t(if (call.screen) "Stop sharing screen" else "Share screen"),
                                on = call.screen) { act("screen", null, !call.screen) }
                        }
                        if (call.canPip && (call.video || call.remoteVideo || call.screen)) {
                            TGRoundCallButton(TGModernIcons.PictureInPicture, store.t("Picture in Picture")) {
                                store.launch { calls.pip(group = false) }
                            }
                        }
                    }
                }
                TGRoundCallButton(TGModernIcons.CallEnd, store.t("Hang up"), tint = CALL_RED) { act("end", null, null) }
            }
            Spacer(Modifier.height(20.dp))
        }
    }
}

/** A round call button of «Moderno», its name underneath. */
@Composable
private fun TGRoundCallButton(icon: ImageVector, label: String, tint: Color? = null, on: Boolean = false, onClick: () -> Unit) {
    val theme = LocalTGTheme.current
    Column(Modifier.width(76.dp).clip(RoundedCornerShape(12.dp)).clickable(role = Role.Button, onClick = onClick),
        horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(6.dp)) {
        Box(Modifier.size(62.dp).clip(CircleShape).background(tint ?: if (on) Color.White else Color.White.copy(alpha = 0.18f)),
            contentAlignment = Alignment.Center) {
            Icon(icon, null, tint = if (tint == null && on) Color.Black else Color.White, modifier = Modifier.size(26.dp))
        }
        Text(label, style = theme.style(TGTextStyle.CAPTION2, color = Color.White.copy(alpha = 0.85f)), maxLines = 2,
            textAlign = TextAlign.Center, overflow = TextOverflow.Ellipsis)
    }
}

// ---- a group call

private fun TGStore.groupTitle(group: TGCall, details: TGGroupCallDetails?): String = when {
    !details?.title.isNullOrEmpty() -> details!!.title
    group.name.isNotEmpty() -> group.name
    else -> t(if (group.conference) "Conference call" else "Group call")
}

private fun TGStore.groupStatus(calls: TGCalls, group: TGCall, details: TGGroupCallDetails?): String =
    calls.status(group, group = true) + (details?.let { " · " + t("Participants") + ": ${it.joined}" } ?: "")

private fun TGStore.personLine(person: TGCallPerson): String =
    person.name.ifEmpty { person.id.toString() } + if (person.isSelf) " · " + t("You") else ""

/** What the web shows beside the name: invited, hand raised, camera, screen and microphone. */
private fun TGStore.marks(person: TGCallPerson): String = listOf(
    if (person.invitation) t("Invited") else "", if (person.raisedHand) "✋" else "", if (person.video) "▣" else "",
    if (person.screen) "▭" else "", if (person.muted) "🔇" else "🎙",
).filter { it.isNotEmpty() }.joinToString(" ")

private fun TGCall.anyVideo(details: TGGroupCallDetails?) =
    video || remoteVideo || screen || (details?.people?.any { it.video || it.screen } ?: false)

/** «Clásico»: drawGroupCall's panel: its title, state, the cameras, the participants and its buttons. */
@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun TGClassicGroupCall(store: TGStore, calls: TGCalls, group: TGCall, details: TGGroupCallDetails?) {
    val theme = LocalTGTheme.current
    val frames by calls.frames.collectAsState()
    val act = { action: String, value: Boolean -> store.launch { calls.groupAct(action, value = value) } }
    val mine = details?.people?.firstOrNull { it.isSelf }
    val height = LocalConfiguration.current.screenHeightDp.dp
    // 5.1: as the private call's panel, it scrolls when taller than the screen (landscape cut off its buttons).
    Box(Modifier.fillMaxSize().background(Color.Black.copy(alpha = 0.45f)).tgCallBlocker(), contentAlignment = Alignment.BottomCenter) {
        Column(
            Modifier.fillMaxWidth().background(theme.fill(theme.panel)).tgTopLine(theme.text).tgCallBlocker().navigationBarsPadding()
                .verticalScroll(rememberScrollState())
                .padding(theme.emDp(0.6f)).semantics { contentDescription = store.t("Group call") },
            verticalArrangement = Arrangement.spacedBy(theme.emDp(0.4f)),
        ) {
            TGSheetTitle(store.groupTitle(group, details))
            Text(store.groupStatus(calls, group, details), style = theme.small(0.9f, theme.muted),
                modifier = Modifier.padding(horizontal = theme.emDp(0.4f)))
            if (details?.recording == true) {
                Text("● " + store.t("Record call"), style = theme.small(0.9f, theme.danger), modifier = Modifier.padding(horizontal = theme.emDp(0.4f)))
            }
            if (group.active) {
                TGCallPictures(frames, modern = false)
                TGCallTiles(frames, modern = false)
                Column(Modifier.heightIn(max = height * 0.3f).verticalScroll(rememberScrollState())) {
                    details?.people?.forEach { person ->
                        key(person.id) {
                            Row(Modifier.fillMaxWidth().heightIn(min = 44.dp).clickable(role = Role.Button) { calls.show(TGCallSheet.Person(person)) }
                                .padding(horizontal = theme.emDp(0.4f)), verticalAlignment = Alignment.CenterVertically,
                                horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.5f))) {
                                TGChatAvatar(store, TGChat(id = person.id, name = person.name), 30.dp)
                                Text(store.personLine(person), style = theme.small(0.95f, theme.text, brush = theme.textBrush), maxLines = 1,
                                    overflow = TextOverflow.Ellipsis, modifier = Modifier.weight(1f))
                                Text(store.marks(person), style = theme.small(0.85f, theme.muted))
                            }
                        }
                    }
                }
            }
            FlowRow(Modifier.padding(top = theme.emDp(0.3f)), horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.4f)),
                verticalArrangement = Arrangement.spacedBy(theme.emDp(0.4f))) {
                if (group.active) {
                    if (group.canPip && group.anyVideo(details)) {
                        TGButton(store.t("Picture in Picture"), { store.launch { calls.pip(group = true) } })
                    }
                    if (!group.viewOnly) {
                        TGButton(store.t(if (group.muted) "Unmute microphone" else "Mute microphone"), { act("mute", !group.muted) },
                            primary = !group.muted)
                    }
                    if (!group.viewOnly && !group.screen) {
                        TGButton(store.t(if (group.video) "Stop camera" else "Start camera"), { act("camera", !group.video) })
                    }
                    if (!group.viewOnly && group.canShareScreen) {
                        TGButton(store.t(if (group.screen) "Stop sharing screen" else "Share screen"), { act("screen", !group.screen) })
                    }
                    if (!group.conference && !group.viewOnly && mine != null) {
                        TGButton(store.t(if (mine.raisedHand) "Lower hand" else "Raise hand"), { store.launch { calls.raiseHand(!mine.raisedHand) } })
                    }
                    if (group.conference || group.canManage) TGButton(store.t("Add members"), { store.launch { calls.askInvite() } })
                    TGButton(store.t("Minimize"), { calls.minimise(true) })
                    TGButton(store.t("Hang up"), { store.launch { calls.leave() } }, danger = true)
                    if (group.canManage && !group.conference) TGButton(store.t("End call for everyone"), { calls.askEndAll() })
                } else {
                    TGButton(store.t("Cancelar"), { store.launch { calls.leave() } }, danger = true)
                }
            }
        }
    }
}

/** «Moderno»: the call over the whole screen, its participants in a rounded list and round buttons. */
@Composable
private fun TGModernGroupCall(store: TGStore, calls: TGCalls, group: TGCall, details: TGGroupCallDetails?) {
    val theme = LocalTGTheme.current
    val frames by calls.frames.collectAsState()
    val act = { action: String, value: Boolean -> store.launch { calls.groupAct(action, value = value) } }
    val mine = details?.people?.firstOrNull { it.isSelf }
    var more by remember { mutableStateOf(false) }
    // 5.1: a phone in landscape has no room for «Hang up» under the controls: it goes at the end of their row.
    val compact = LocalConfiguration.current.screenHeightDp < 480
    val hangUp: @Composable () -> Unit = {
        TGRoundCallButton(TGModernIcons.CallEnd, store.t(if (group.active) "Hang up" else "Cancelar"), tint = CALL_RED) {
            store.launch { calls.leave() }
        }
    }
    TGModernMaterial {
        Box(Modifier.fillMaxSize().background(Color.Black)
            .background(Brush.verticalGradient(listOf(theme.strong.copy(alpha = 0.3f), Color.Black.copy(alpha = 0.94f))))
            .tgCallBlocker().systemBarsPadding().padding(horizontal = 16.dp)) {
            Column(Modifier.fillMaxSize(), horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(12.dp)) {
                Row(Modifier.fillMaxWidth().padding(top = 8.dp), verticalAlignment = Alignment.CenterVertically) {
                    IconButton({ calls.minimise(true) }, Modifier.clip(CircleShape).background(Color.White.copy(alpha = 0.15f))) {
                        Icon(Icons.Filled.KeyboardArrowDown, store.t("Minimize"), tint = Color.White)
                    }
                    Spacer(Modifier.weight(1f))
                    if (group.canManage && !group.conference && group.active) {
                        TextButton({ calls.askEndAll() }) {
                            Text(store.t("End call for everyone"), style = theme.style(TGTextStyle.SUBHEADLINE, bold = true, color = CALL_RED))
                        }
                    }
                }
                Column(horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(4.dp)) {
                    Text(store.groupTitle(group, details), style = theme.style(TGTextStyle.TITLE2, bold = true, color = Color.White),
                        textAlign = TextAlign.Center, modifier = Modifier.tgHeading())
                    Text(store.groupStatus(calls, group, details), style = theme.style(TGTextStyle.SUBHEADLINE, color = Color.White.copy(alpha = 0.75f)))
                    if (details?.recording == true) {
                        Text("● " + store.t("Record call"), style = theme.style(TGTextStyle.FOOTNOTE, color = CALL_RED))
                    }
                }
                if (group.active) {
                    // 5.1: the pictures and the cameras scroll with the participants. Above the list, at their full
                    // height, they pushed the list to nothing and the buttons off the screen in landscape.
                    val people = details?.people ?: emptyList()
                    val pictured = frames.remote != null || frames.local != null || frames.tiles.isNotEmpty()
                    LazyColumn(Modifier.weight(1f).fillMaxWidth()) {
                        item(key = "cameras") {
                            Column(Modifier.fillMaxWidth().padding(bottom = if (pictured) 12.dp else 0.dp),
                                horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(12.dp)) {
                                TGCallPictures(frames, modern = true)
                                TGCallTiles(frames, modern = true)
                            }
                        }
                        itemsIndexed(people, key = { _, person -> person.id }) { index, person ->
                            val shape = RoundedCornerShape(topStart = if (index == 0) 16.dp else 0.dp, topEnd = if (index == 0) 16.dp else 0.dp,
                                bottomStart = if (index == people.lastIndex) 16.dp else 0.dp, bottomEnd = if (index == people.lastIndex) 16.dp else 0.dp)
                            Box(Modifier.fillMaxWidth().clip(shape).background(Color.White.copy(alpha = 0.08f))) {
                                TGModernCallPerson(store, calls, person)
                            }
                        }
                    }
                    // As the private call: the controls on one row, «Hang up» under them.
                    Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                        if (!group.viewOnly) {
                            TGRoundCallButton(if (group.muted) TGModernIcons.MicOff else TGModernIcons.Mic,
                                store.t(if (group.muted) "Unmute microphone" else "Mute microphone"), on = group.muted) { act("mute", !group.muted) }
                        }
                        if (!group.viewOnly && !group.screen) {
                            TGRoundCallButton(if (group.video) TGModernIcons.Videocam else TGModernIcons.VideocamOff,
                                store.t(if (group.video) "Stop camera" else "Start camera"), on = group.video) { act("camera", !group.video) }
                        }
                        if (!group.conference && !group.viewOnly && mine != null) {
                            TGRoundCallButton(TGModernIcons.Hand, store.t(if (mine.raisedHand) "Lower hand" else "Raise hand"),
                                on = mine.raisedHand) { store.launch { calls.raiseHand(!mine.raisedHand) } }
                        }
                        Box {
                            TGRoundCallButton(Icons.Filled.MoreVert, store.t("More")) { more = true }
                            val actions = TGMenuEntries().apply {
                                if (!group.viewOnly && group.canShareScreen) {
                                    item(store.t(if (group.screen) "Stop sharing screen" else "Share screen")) { act("screen", !group.screen) }
                                }
                                if (group.canPip && group.anyVideo(details)) item(store.t("Picture in Picture")) { store.launch { calls.pip(group = true) } }
                                if (group.conference || group.canManage) item(store.t("Add members")) { store.launch { calls.askInvite() } }
                                item(store.t("Minimize")) { calls.minimise(true) }
                            }.items
                            DropdownMenu(more, { more = false }, containerColor = theme.panel) {
                                actions.forEach { option ->
                                    DropdownMenuItem({ Text(option.text, style = theme.style(TGTextStyle.BODY)) }, {
                                        more = false
                                        option.action()
                                    })
                                }
                            }
                        }
                        if (compact) hangUp()
                    }
                } else {
                    Spacer(Modifier.weight(1f))
                    CircularProgressIndicator(color = Color.White)
                    Spacer(Modifier.weight(1f))
                }
                if (!group.active || !compact) hangUp()
                Spacer(Modifier.height(if (compact) 4.dp else 12.dp))
            }
        }
    }
}

@Composable
private fun TGModernCallPerson(store: TGStore, calls: TGCalls, person: TGCallPerson) {
    val theme = LocalTGTheme.current
    Row(Modifier.fillMaxWidth().heightIn(min = 52.dp).clickable(role = Role.Button) { calls.show(TGCallSheet.Person(person)) }
        .padding(horizontal = 14.dp), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
        TGModernChatAvatar(store, TGChat(id = person.id, name = person.name), 36.dp)
        Text(store.personLine(person), style = theme.style(TGTextStyle.BODY, color = Color.White), maxLines = 1,
            overflow = TextOverflow.Ellipsis, modifier = Modifier.weight(1f))
        if (person.raisedHand) Icon(TGModernIcons.Hand, store.t("Raise hand"), tint = Color(0xFFFFCC00), modifier = Modifier.size(20.dp))
        if (person.video) Icon(TGModernIcons.Videocam, null, tint = Color.White.copy(alpha = 0.8f), modifier = Modifier.size(20.dp))
        if (person.screen) Icon(TGModernIcons.ScreenShare, null, tint = Color.White.copy(alpha = 0.8f), modifier = Modifier.size(20.dp))
        if (person.invitation) {
            Text(store.t("Invited"), style = theme.style(TGTextStyle.CAPTION, color = Color.White.copy(alpha = 0.7f)))
        } else {
            Icon(if (person.muted) TGModernIcons.MicOff else TGModernIcons.Mic, null,
                tint = if (person.muted) Color.White.copy(alpha = 0.5f) else CALL_GREEN, modifier = Modifier.size(20.dp))
        }
    }
}

/** A minimised group call: «◉ Name» above the bottom edge in «Clásico» (#group-call-pill), a bubble to drag to either
 *  side in «Moderno». Either brings the call back. */
@Composable
private fun TGCallBubble(store: TGStore, calls: TGCalls, group: TGCall, modern: Boolean) {
    val theme = LocalTGTheme.current
    val name = group.name.ifEmpty { store.t(if (group.conference) "Conference call" else "Group call") }
    if (!modern) {
        Box(Modifier.fillMaxSize().navigationBarsPadding().padding(horizontal = theme.emDp(1f)).padding(bottom = theme.emDp(4.5f)),
            contentAlignment = Alignment.BottomCenter) {
            Box(Modifier.clip(theme.buttonShape).background(theme.fill(theme.panel)).border(1.dp, theme.text, theme.buttonShape)
                .clickable(role = Role.Button, onClickLabel = store.t("Group call")) { calls.minimise(false) }
                .padding(horizontal = theme.emDp(0.6f), vertical = theme.emDp(0.3f))) {
                TGControlFace("◉ $name", theme.controlStrong, bold = true)
            }
        }
        return
    }
    BoxWithConstraints(Modifier.fillMaxSize().systemBarsPadding()) {
        val density = LocalDensity.current
        val width = constraints.maxWidth.toFloat()
        val height = constraints.maxHeight.toFloat()
        val side = with(density) { 64.dp.toPx() }
        val margin = with(density) { 12.dp.toPx() }
        val edge = with(density) { 80.dp.toPx() }
        var right by remember { mutableStateOf(true) }
        var lift by remember { mutableFloatStateOf(0f) }
        fun homeX() = if (right) width - side - margin else margin
        fun homeY() = height * 0.62f - side / 2 + lift
        // 5.1: on release the bubble jumped to its side. It follows the finger 1:1, then a spring started from the
        // release velocity carries it to the side it was thrown towards (velocity as well as distance), and a new
        // touch catches it where it is. Modifier.offset was mirrored in RTL: absoluteOffset keeps it under the finger.
        val scope = rememberCoroutineScope()
        var px by remember { mutableFloatStateOf(Float.NaN) }
        var py by remember { mutableFloatStateOf(Float.NaN) }
        var settling by remember { mutableStateOf<kotlinx.coroutines.Job?>(null) }
        LaunchedEffect(width, height) {
            settling?.cancel()
            lift = lift.coerceIn(-height * 0.62f + edge, height * 0.38f - edge)
            px = homeX()
            py = homeY()
        }
        val x = if (px.isNaN()) homeX() else px
        val y = if (py.isNaN()) homeY() else py
        fun settle(velocity: androidx.compose.ui.unit.Velocity) {
            val fromX = if (px.isNaN()) homeX() else px
            val fromY = if (py.isNaN()) homeY() else py
            settling = scope.launch {
                launch { androidx.compose.animation.core.animate(fromX, homeX(), velocity.x, theme.spring()) { value, _ -> px = value } }
                launch { androidx.compose.animation.core.animate(fromY, homeY(), velocity.y, theme.spring()) { value, _ -> py = value } }
            }
        }
        Box(Modifier.absoluteOffset { IntOffset(x.roundToInt(), y.roundToInt()) }.size(64.dp).shadow(8.dp, CircleShape).clip(CircleShape)
            .background(theme.controlStrong)
            .pointerInput(width, height) {
                val tracker = androidx.compose.ui.input.pointer.util.VelocityTracker()
                detectDragGestures(onDragStart = {
                    settling?.cancel()
                    tracker.resetTracking()
                    if (px.isNaN()) { px = homeX(); py = homeY() }
                }, onDragEnd = {
                    val velocity = tracker.calculateVelocity()
                    // Where a fling would carry it in about a sixth of a second decides the side and the height.
                    right = px + side / 2 + velocity.x * 0.16f > width / 2
                    lift = (py + velocity.y * 0.16f - (height * 0.62f - side / 2)).coerceIn(-height * 0.62f + edge, height * 0.38f - edge)
                    settle(velocity)
                }, onDragCancel = { settle(androidx.compose.ui.unit.Velocity.Zero) }) { change, amount ->
                    change.consume()
                    px += amount.x
                    py += amount.y
                    tracker.addPosition(change.uptimeMillis, Offset(px, py))
                }
            }
            .clickable(role = Role.Button, onClickLabel = store.t("Group call")) { calls.minimise(false) }
            .semantics { contentDescription = name },
            contentAlignment = Alignment.Center) {
            // The list's own floating button draws its icon the same way: the background's colour on the accent.
            Icon(if (group.muted) TGModernIcons.MicOff else TGModernIcons.Waveform, null, tint = theme.background, modifier = Modifier.size(28.dp))
        }
    }
}

// ---- the sheets

/** Phase 3s: the calls' sheets and their question, over any screen; [profile] opens someone's profile (the call goes
 *  into its bubble so the profile can be seen). */
@Composable
internal fun TGCallSheets(store: TGStore, modern: Boolean, profile: (TGChat) -> Unit) {
    val calls = store.calls
    val state by calls.state.collectAsState()
    val gone = { calls.dismiss() }
    when (val sheet = state.sheet) {
        null -> {}
        is TGCallSheet.Group -> key(sheet) {
            TGSettingList(store, modern, calls.groupTitle(sheet.chat, sheet.info), calls.groupChoices(sheet.chat, sheet.info), gone,
                note = calls.groupNote(sheet.info))
        }
        is TGCallSheet.Person -> key(sheet) {
            TGSettingList(store, modern, sheet.person.name.ifEmpty { sheet.person.id.toString() },
                calls.personChoices(sheet.person) { chat ->
                    calls.minimise(true)
                    profile(chat)
                }, gone)
        }
        is TGCallSheet.Conference -> key(sheet) {
            TGSettingList(store, modern, calls.conferenceTitle(sheet.info), calls.conferenceChoices(sheet.peer, sheet.message, sheet.info),
                gone, note = calls.conferenceNote(sheet.info))
        }
        is TGCallSheet.Volume -> key(sheet) { TGCallVolumeSheet(store, calls, sheet.person, modern, gone) }
        is TGCallSheet.Invite -> key(sheet) { TGCallInviteSheet(store, calls, sheet.people, modern, gone) }
    }
    state.question?.let { question ->
        key(question) { TGSettingQuestion(store, modern, question.text, question.danger, question.action) { calls.answered() } }
    }
}

/** «Volume (%)» of someone in the call: 0 to 200. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun TGCallVolumeSheet(store: TGStore, calls: TGCalls, person: TGCallPerson, modern: Boolean, gone: () -> Unit) {
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    val sheet = rememberModalBottomSheetState(skipPartiallyExpanded = true)
    var value by remember { mutableFloatStateOf(person.volume.toFloat()) }
    val name = person.name.ifEmpty { person.id.toString() }
    // 5.1: a second tap while the sheet went down saved twice.
    var closing by remember { mutableStateOf(false) }
    val then: (Boolean) -> Unit = then@{ save ->
        if (closing) return@then
        closing = true
        val chosen = value.roundToInt()
        scope.launch { sheet.hide() }.invokeOnCompletion {
            gone()
            if (save) store.launch { calls.setVolume(person, chosen) }
        }
    }
    val slider: @Composable (Modifier) -> Unit = { modifier ->
        Slider(value, { value = it }, valueRange = 0f..200f,
            colors = SliderDefaults.colors(thumbColor = theme.controlStrong, activeTrackColor = theme.controlStrong,
                inactiveTrackColor = theme.secondary.copy(alpha = 0.3f)),
            modifier = modifier.semantics { contentDescription = store.t("Volume (%)") })
    }
    if (!modern) {
        TGSheet(gone, sheet, name) {
            Text(store.t("Volume (%)") + ": ${value.roundToInt()}", style = theme.small(1f, theme.text, brush = theme.textBrush),
                modifier = Modifier.padding(horizontal = theme.emDp(0.4f)))
            slider(Modifier.padding(horizontal = theme.emDp(0.4f)))
            TGSheetItem(store.t("Save")) { then(true) }
            TGSheetItem(store.t("Cancelar")) { then(false) }
        }
    } else {
        TGToolModernSheet(sheet, name, store.t("Cancelar"), { then(false) }, gone, trailing = {
            TextButton({ then(true) }) { Text(store.t("Save"), style = theme.style(TGTextStyle.BODY, bold = true, color = theme.controlStrong, brush = theme.controlStrongBrush)) }
        }) {
            Column(Modifier.padding(horizontal = 20.dp).padding(bottom = 32.dp, top = 8.dp)) {
                Text(store.t("Volume (%)"), style = theme.style(TGTextStyle.FOOTNOTE, color = theme.secondary, brush = theme.secondaryBrush))
                Row(verticalAlignment = Alignment.CenterVertically) {
                    slider(Modifier.weight(1f))
                    Text("${value.roundToInt()}", style = theme.style(TGTextStyle.BODY), textAlign = TextAlign.End,
                        modifier = Modifier.width(48.dp))
                }
            }
        }
    }
}

/** «Add members»: the contacts, searched by name or username; one tap invites them. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun TGCallInviteSheet(store: TGStore, calls: TGCalls, people: List<TGCallContact>, modern: Boolean, gone: () -> Unit) {
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    val sheet = rememberModalBottomSheetState(skipPartiallyExpanded = true)
    var query by remember { mutableStateOf("") }
    val text = query.trim().lowercase()
    val shown = remember(people, text) {
        people.filter { text.isEmpty() || "${it.name} ${it.username}".lowercase().contains(text) }.take(100)
    }
    // 5.1: a second tap while the sheet went down invited the person twice (two invitations, two notices).
    var closing by remember { mutableStateOf(false) }
    val then: (TGCallContact?) -> Unit = then@{ person ->
        if (closing) return@then
        closing = true
        scope.launch { sheet.hide() }.invokeOnCompletion {
            gone()
            if (person != null) store.launch { calls.invite(person) }
        }
    }
    if (!modern) {
        TGSheet(gone, sheet, store.t("Add members")) {
            Box(Modifier.padding(horizontal = theme.emDp(0.4f)).padding(bottom = theme.emDp(0.4f))) {
                TGComposeField(store.t("Search contacts"), query, { query = it }, modern = false, prompt = store.t("Search contacts"),
                    capitalize = false)
            }
            Column(Modifier.weight(1f, fill = false).tgSheetCap(0.45f).verticalScroll(rememberScrollState())) {
                shown.forEach { person -> key(person.id) { TGSheetItem(person.name) { then(person) } } }
            }
            TGSheetItem(store.t("Cancelar")) { then(null) }
        }
    } else {
        TGToolModernSheet(sheet, store.t("Add members"), store.t("Cancelar"), { then(null) }, gone) {
            Box(Modifier.padding(horizontal = 16.dp).padding(bottom = 8.dp)) {
                TGComposeField(store.t("Search contacts"), query, { query = it }, modern = true, capitalize = false)
            }
            LazyColumn(Modifier.weight(1f, fill = false).tgSheetCap(0.6f), contentPadding = PaddingValues(start = 16.dp, end = 16.dp, bottom = 24.dp)) {
                itemsIndexed(shown, key = { _, person -> person.id }) { index, person ->
                    if (index > 0) HorizontalDivider(Modifier.padding(start = 48.dp), color = theme.line)
                    Row(Modifier.fillMaxWidth().clip(RoundedCornerShape(12.dp)).clickable(role = Role.Button) { then(person) }
                        .padding(horizontal = 4.dp, vertical = 10.dp), verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                        TGModernChatAvatar(store, TGChat(id = person.id, name = person.name), 36.dp)
                        Text(person.name, style = theme.style(TGTextStyle.BODY, color = theme.controlStrong, brush = theme.controlStrongBrush), maxLines = 1,
                            overflow = TextOverflow.Ellipsis)
                    }
                }
            }
        }
    }
}

// ---- the history

private val HISTORY_TABS = listOf("all" to "All calls", "missed" to "Missed calls")

private data class TGRemoveCalls(val rows: List<TGCallRecord> = emptyList(), val clear: Boolean = false)

/** Keep the tab's history, but scope selections and destructive confirmations to this visible screen. */
@Composable
@OptIn(ExperimentalMaterial3Api::class)
internal fun TGCallsScreen(store: TGStore, modern: Boolean, openChat: (TGChat) -> Unit, close: () -> Unit,
                           openProfile: (TGChat) -> Unit) {
    val owner by store.rememberShell { it.account to it.revision }
    val root = LocalTGTabRoot.current
    val history = remember(owner, root) { if (root) store.tabModel("calls") { TGCallHistory(store) } else TGCallHistory(store) }
    val state by history.state.collectAsState()
    val calls by store.calls.state.collectAsState()
    LaunchedEffect(history) { if (history.state.value.tried) history.load() else history.appear() }
    var editing by remember(history, state.missed) { mutableStateOf(false) }
    var selected by remember(history, editing) { mutableStateOf(emptySet<String>()) }
    var details by remember(history) { mutableStateOf<TGCallGroup?>(null) }
    var remove by remember(history) { mutableStateOf<TGRemoveCalls?>(null) }
    var invitation by remember(history) { mutableStateOf<TGCreatedCallLink?>(null) }
    val groups = remember(state.items) { TGCallGroup.from(state.items) }
    val chosen = remember(state.items, selected) { state.items.filter { it.id in selected } }
    val theme = LocalTGTheme.current
    val canDial = store.calls.featureOn
    val canEdit = store.calls.historyOn && !state.busy && !state.loading
    val pick = { history.picking(true) }
    val open: (TGCallRecord) -> Unit = { record ->
        if (record.conference && calls.groupAvailable && canDial) {
            store.launch { if (history.current()) store.calls.openConference(record.peer, record.message) }
        } else openChat(history.chat(record))
    }
    BackHandler(enabled = editing && remove == null) { editing = false }

    val list: @Composable () -> Unit = {
        key(state.missed) {
            LazyColumn(Modifier.fillMaxSize(), contentPadding = PaddingValues(start = 12.dp, end = 8.dp, bottom = 40.dp)) {
                if (editing) item {
                    val clear = chosen.isEmpty()
                    TGComposeButton(if (clear) store.t("Clear call history") else store.t("Eliminar") + " (${chosen.size})",
                        modern, { remove = TGRemoveCalls(chosen, clear) }, danger = true, enabled = canEdit,
                        modifier = Modifier.padding(vertical = 8.dp))
                } else if (canDial) item {
                    Row(Modifier.fillMaxWidth().clickable(role = Role.Button, onClick = pick)
                        .padding(vertical = 12.dp, horizontal = 6.dp), verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(14.dp)) {
                        Box(Modifier.size(42.dp).clip(CircleShape).background(theme.controlStrong.copy(alpha = 0.14f)),
                            contentAlignment = Alignment.Center) { TGNewCallIcon(null) }
                        Text(store.t("New call"), style = theme.style(TGTextStyle.BODY, color = theme.controlStrong,
                            brush = theme.controlStrongBrush))
                    }
                }
                item {
                    Text(store.t("Recent calls"), style = theme.style(TGTextStyle.HEADLINE, bold = true, color = theme.title,
                        brush = theme.titleBrush), modifier = Modifier.tgHeading().padding(start = 6.dp, top = 14.dp, bottom = 6.dp))
                }
                itemsIndexed(groups, key = { _, group -> group.key }) { index, group ->
                    if (index > 0 && modern) HorizontalDivider(Modifier.padding(start = 68.dp), color = theme.line)
                    val checked = editing && group.rows.all { it.id in selected }
                    TGCallHistoryRow(store, history, modern, group, editing, checked, {
                        if (editing) {
                            val ids = group.rows.mapTo(HashSet()) { it.id }
                            selected = if (checked) selected - ids else selected + ids
                        } else open(group.first)
                    }, { details = group })
                }
                item {
                    Column(Modifier.fillMaxWidth().padding(vertical = 12.dp), horizontalAlignment = Alignment.CenterHorizontally,
                        verticalArrangement = Arrangement.spacedBy(10.dp)) {
                        when {
                            state.loading || state.busy -> Row(verticalAlignment = Alignment.CenterVertically,
                                horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                                if (modern) CircularProgressIndicator(color = theme.secondary, strokeWidth = 2.dp,
                                    modifier = Modifier.size(18.dp)) else TGSpinner(theme.muted)
                                Text(store.t("Cargando..."), style = theme.small(0.9f, theme.muted))
                            }
                            state.status.isNotEmpty() -> {
                                Text(state.status, style = theme.small(0.9f, theme.danger), textAlign = TextAlign.Center)
                                TGComposeButton(store.t("Reintentar"), modern, { store.launch { history.load() } })
                            }
                            state.tried && state.items.isEmpty() -> Text(store.t("Sin resultados."), style = theme.small(0.9f, theme.muted))
                        }
                        if (state.more && !state.loading && !state.busy) TGComposeButton(store.t("More"), modern,
                            { store.launch { history.load(page = true) } })
                    }
                }
            }
        }
    }
    val edit = if (editing) store.t("Listo") else store.t("Editar")
    val toggle = { editing = !editing }
    val filter: (String) -> Unit = { store.launch { history.choose(it == "missed") } }
    if (!modern) Box(Modifier.fillMaxSize()) {
        TGBackdrop(store)
        Column(Modifier.fillMaxSize()) {
            TGBar {
                if (!root) TGSymbolButton("<", store.t("Volver"), close)
                TGBarTitle(store.t("Calls"))
                TGComposeButton(edit, false, toggle, enabled = canEdit || editing)
                if (canDial && !editing) TGSymbolButton("+", store.t("New call"), pick)
            }
            TGTabs(store, HISTORY_TABS, { (it == "missed") == state.missed }, filter)
            list()
        }
    } else TGModernMaterial {
        val scope = rememberCoroutineScope()
        var refreshing by remember { mutableStateOf(false) }
        Column(Modifier.fillMaxSize().tgBackground(theme)) {
            val tabs: @Composable (Modifier) -> Unit = { mod ->
                SingleChoiceSegmentedButtonRow(mod) {
                    HISTORY_TABS.forEachIndexed { index, (value, label) ->
                        SegmentedButton((value == "missed") == state.missed, { filter(value) },
                            SegmentedButtonDefaults.itemShape(index, HISTORY_TABS.size), icon = {},
                            colors = SegmentedButtonDefaults.colors(activeContainerColor = theme.strong.copy(alpha = 0.18f),
                                activeContentColor = theme.strong, inactiveContainerColor = Color.Transparent,
                                inactiveContentColor = theme.text, activeBorderColor = theme.line, inactiveBorderColor = theme.line)) {
                            Text(store.t(label), style = theme.style(TGTextStyle.SUBHEADLINE), textAlign = TextAlign.Center)
                        }
                    }
                }
            }
            BoxWithConstraints(Modifier.fillMaxWidth().tgPanel(theme, theme.fill(theme.bar))) {
                val stacked = maxWidth < (if (root) 340.dp else 400.dp) || LocalDensity.current.fontScale > 1.15f
                Column {
                    Row(Modifier.fillMaxWidth().heightIn(min = 60.dp).padding(horizontal = 8.dp),
                        verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        if (!root) IconButton(close) {
                            Icon(Icons.AutoMirrored.Filled.ArrowBack, store.t("Volver"), tint = theme.controlStrong)
                        }
                        TGComposeButton(edit, true, toggle, enabled = canEdit || editing,
                            modifier = Modifier.widthIn(max = this@BoxWithConstraints.maxWidth * 0.32f))
                        if (stacked) Text(store.t("Calls"), modifier = Modifier.weight(1f).tgHeading(), maxLines = 1,
                            overflow = TextOverflow.Ellipsis, textAlign = TextAlign.Center,
                            style = theme.style(TGTextStyle.HEADLINE, bold = true, color = theme.title, brush = theme.titleBrush))
                        else tabs(Modifier.weight(1f))
                        if (canDial && !editing) IconButton(pick) { TGNewCallIcon(store.t("New call")) }
                        else Spacer(Modifier.size(48.dp))
                    }
                    if (stacked) tabs(Modifier.fillMaxWidth().padding(horizontal = 12.dp))
                }
            }
            PullToRefreshBox(refreshing, {
                if (!editing) scope.launch { refreshing = true; try { history.load() } finally { refreshing = false } }
            }, Modifier.fillMaxSize()) { list() }
        }
    }
    val deleting = remove
    val group = details
    val created = invitation
    when {
        deleting != null -> TGCallDeleteSheet(store, modern, deleting, { remove = null }) { everyone ->
            remove = null
            editing = false
            store.launch { history.delete(deleting.rows, everyone, deleting.clear) }
        }
        group != null -> TGCallDetailsSheet(store, history, group, modern, { details = null }, { rows ->
            details = null
            remove = TGRemoveCalls(rows)
        }, openChat, openProfile, open)
        created != null -> TGCallLinkSheet(store, history, created, modern) { invitation = null }
        state.picking -> TGNewCallSheet(store, history, modern, { history.picking(false) }) { entry ->
            history.picking(false)
            invitation = entry
        }
    }
}

@Composable
private fun TGCallChoice(checked: Boolean, modifier: Modifier = Modifier) {
    val theme = LocalTGTheme.current
    Checkbox(checked, null, modifier = modifier, colors = CheckboxDefaults.colors(checkedColor = theme.controlStrong,
        checkmarkColor = theme.background, uncheckedColor = theme.secondary))
}

@Composable
private fun TGNewCallIcon(description: String?) {
    val tint = LocalTGTheme.current.controlStrong
    Box(Modifier.size(26.dp)) {
        Icon(TGModernIcons.Call, description, Modifier.size(20.dp).align(Alignment.BottomStart), tint = tint)
        Icon(Icons.Filled.Add, null, Modifier.size(15.dp).align(Alignment.TopEnd), tint = tint)
    }
}

@Composable
private fun TGCallHistoryRow(store: TGStore, history: TGCallHistory, modern: Boolean, group: TGCallGroup,
                              editing: Boolean, checked: Boolean, open: () -> Unit, details: () -> Unit) {
    val theme = LocalTGTheme.current
    val first = group.first
    val contact = history.chat(first)
    val tone = if (first.missed) theme.missedCall else theme.title
    val brush = if (first.missed) theme.brush("p:missed_call_color") else theme.titleBrush
    val count = if (group.rows.size > 1) " (${group.rows.size})" else ""
    val action = if (editing) Modifier.toggleable(checked, role = Role.Checkbox, onValueChange = { open() })
        else Modifier.clickable(role = Role.Button, onClick = open)
    Row(Modifier.fillMaxWidth().then(if (modern) Modifier else Modifier.tgSeparator(theme, "dashed", color = theme.line))
        .then(action).padding(vertical = 8.dp), verticalAlignment = Alignment.CenterVertically) {
        if (editing) TGCallChoice(checked, Modifier.padding(end = 4.dp))
        if (first.outgoing) Icon(TGModernIcons.CallMade, null, Modifier.size(16.dp), tint = theme.muted)
        else Spacer(Modifier.width(16.dp))
        if (modern) TGModernChatAvatar(store, contact, 44.dp) else TGChatAvatar(store, contact, 40.dp)
        Column(Modifier.weight(1f).padding(horizontal = 8.dp), verticalArrangement = Arrangement.spacedBy(2.dp)) {
            Text(first.name.ifEmpty { contact.name } + count, style = theme.style(TGTextStyle.BODY,
                color = tone, bold = true, brush = brush), maxLines = 1, overflow = TextOverflow.Ellipsis)
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                if (first.video) Icon(TGModernIcons.Videocam, null, Modifier.size(16.dp), tint = theme.secondary)
                Text(history.summary(group), style = theme.style(TGTextStyle.FOOTNOTE, color = theme.secondary,
                    brush = theme.secondaryBrush), maxLines = 1, overflow = TextOverflow.Ellipsis)
            }
        }
        Text(TGChatTime.short(first.date.toLong(), LocalTGSeconds.current), style = theme.style(TGTextStyle.CAPTION, color = theme.secondary,
            brush = theme.secondaryBrush), maxLines = 1)
        if (!editing) IconButton(details) { Icon(Icons.Filled.Info, store.t("Call details"), tint = theme.controlStrong) }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun TGHistorySheet(store: TGStore, modern: Boolean, title: String, dismiss: () -> Unit,
                           collapseOnIme: Boolean = false, content: @Composable ColumnScope.() -> Unit) {
    val sheet = rememberModalBottomSheetState(skipPartiallyExpanded = true)
    if (modern) TGToolModernSheet(sheet, title, store.t("Cancelar"), dismiss, dismiss, collapseOnIme = collapseOnIme,
        content = content)
    else TGSheet(dismiss, sheet, if (collapseOnIme) null else title) {
        val typing = collapseOnIme && tgKeyboardUp()
        if (collapseOnIme && !typing) TGSheetTitle(title)
        content()
        if (!typing) TGSheetItem(store.t("Cancelar")) { dismiss() }
    }
}

@Composable
private fun TGHistoryAction(text: String, modern: Boolean, icon: ImageVector? = null, danger: Boolean = false, go: () -> Unit) {
    if (modern) TGModernSheetAction(text, icon, danger, action = go) else TGSheetItem(text, danger, go)
}

@Composable
private fun TGCallDeleteSheet(store: TGStore, modern: Boolean, target: TGRemoveCalls, cancel: () -> Unit,
                              delete: (Boolean) -> Unit) {
    val theme = LocalTGTheme.current
    TGHistorySheet(store, modern, store.t("Eliminar"), cancel) {
        Column(Modifier.fillMaxWidth().weight(1f, fill = false).tgSheetCap(0.7f).verticalScroll(rememberScrollState()).padding(12.dp)) {
            val label = if (target.clear) store.t("Delete the entire call history and its service messages?")
                else store.t("Delete these call entries and their service messages?") + " (${target.rows.size})"
            Text(label, style = theme.style(TGTextStyle.BODY, bold = true), modifier = Modifier.padding(8.dp))
            TGHistoryAction(store.t("Delete for me"), modern, danger = true) { delete(false) }
            TGHistoryAction(store.t("Delete for everyone"), modern, danger = true) { delete(true) }
        }
    }
}

@Composable
private fun TGCallDetailsSheet(store: TGStore, history: TGCallHistory, group: TGCallGroup, modern: Boolean,
                               dismiss: () -> Unit, remove: (List<TGCallRecord>) -> Unit, openChat: (TGChat) -> Unit,
                               openProfile: (TGChat) -> Unit, open: (TGCallRecord) -> Unit) {
    val theme = LocalTGTheme.current
    val calls by store.calls.state.collectAsState()
    val state by history.state.collectAsState()
    val first = group.first
    val chat = history.chat(first)
    val canDelete = store.calls.historyOn && !state.loading && !state.busy
    TGHistorySheet(store, modern, store.t("Call details"), dismiss) {
        LazyColumn(Modifier.fillMaxWidth().weight(1f, fill = false).tgSheetCap(0.7f), contentPadding = PaddingValues(12.dp)) {
            item {
                Row(Modifier.fillMaxWidth().clickable(role = Role.Button, onClickLabel = store.t("Profile")) {
                    dismiss(); openProfile(chat)
                }.padding(8.dp), horizontalArrangement = Arrangement.spacedBy(12.dp), verticalAlignment = Alignment.CenterVertically) {
                    if (modern) TGModernChatAvatar(store, chat, 50.dp) else TGChatAvatar(store, chat, 48.dp)
                    Text(chat.name, style = theme.style(TGTextStyle.HEADLINE, color = theme.title, brush = theme.titleBrush, bold = true))
                }
                TGHistoryAction(store.t("Profile"), modern, Icons.Filled.Person) { dismiss(); openProfile(chat) }
                TGHistoryAction(store.t("Abrir chat"), modern) { dismiss(); openChat(chat) }
                if (store.calls.featureOn && calls.call == null && calls.group == null) {
                    if (first.conference && calls.groupAvailable)
                        TGHistoryAction(store.t("Join call"), modern, TGModernIcons.Group) { dismiss(); open(first) }
                    if (store.calls.dials(chat)) {
                        TGHistoryAction(store.t("Call"), modern, TGModernIcons.Call) {
                            dismiss(); store.launch { history.dial(listOf(chat), false) }
                        }
                        TGHistoryAction(store.t("Video call"), modern, TGModernIcons.Videocam) {
                            dismiss(); store.launch { history.dial(listOf(chat), true) }
                        }
                    }
                }
            }
            itemsIndexed(group.rows, key = { _, row -> row.id }) { _, row ->
                HorizontalDivider(color = theme.line)
                Row(Modifier.fillMaxWidth().padding(8.dp), verticalAlignment = Alignment.CenterVertically) {
                    Column(Modifier.weight(1f)) {
                        Text(history.date(row, LocalTGSeconds.current), style = theme.style(TGTextStyle.SUBHEADLINE, bold = true))
                        Text(history.detail(row), style = theme.small(0.92f, theme.secondary, brush = theme.secondaryBrush))
                    }
                    if (canDelete && group.rows.size > 1) IconButton({ remove(listOf(row)) }) {
                        Icon(Icons.Filled.Delete, store.t("Eliminar"), tint = theme.danger)
                    }
                }
            }
            if (canDelete) item {
                TGHistoryAction(store.t("Eliminar") + " (${group.rows.size})", modern, Icons.Filled.Delete, danger = true) {
                    remove(group.rows)
                }
            }
        }
    }
}

@Composable
private fun TGNewCallSheet(store: TGStore, history: TGCallHistory, modern: Boolean, dismiss: () -> Unit,
                           showLink: (TGCreatedCallLink) -> Unit) {
    val theme = LocalTGTheme.current
    val calls by store.calls.state.collectAsState()
    val state by history.state.collectAsState()
    val contacts by store.contacts.state.collectAsState()
    val chats by store.chats.state.collectAsState()
    val canDial = store.calls.featureOn && (calls.available || calls.groupAvailable) && calls.call == null && calls.group == null
    var query by remember { mutableStateOf("") }
    var selected by remember { mutableStateOf(emptyList<Long>()) }
    var camera by remember { mutableStateOf(false) }
    val people = remember(contacts.items, chats.chats) {
        contacts.items.orEmpty().filter { person ->
            val known = chats.chat(person.id)
            person.id > 0 && (known == null || !known.isSelf && known.kind == "user")
        }.associateBy { it.id }
    }
    val shown = remember(people, query) { people.values.filter { it.matches(query) } }
    val picked = selected.mapNotNull { id -> people[id]?.let { chats.chat(id) ?: it.chat } }
    LaunchedEffect(history, canDial) { if (canDial && contacts.items == null) store.contacts.load() }
    val short = LocalConfiguration.current.screenHeightDp < 540 || LocalDensity.current.fontScale > 1.3f
    TGHistorySheet(store, modern, store.t("New call"), dismiss, collapseOnIme = short) {
        // With a landscape keyboard, keep the same focused field in composition and reclaim
        // the space taken by the header, call buttons and the bottom bar until typing ends.
        val keyboard = LocalSoftwareKeyboardController.current
        val focus = LocalFocusManager.current
        val typing = short && tgKeyboardUp()
        LazyColumn(Modifier.fillMaxWidth().weight(1f, fill = false).tgSheetCap(0.65f),
            contentPadding = PaddingValues(horizontal = 12.dp, vertical = 6.dp)) {
            item {
                if (state.busy) TGSpinner(theme.muted)
                else if (!typing) TGHistoryAction(store.t(if (history.link == null) "Create call link" else "Call link"), modern,
                    TGModernIcons.Call) {
                    focus.clearFocus()
                    keyboard?.hide()
                    store.launch {
                        if (history.changeLink() && history.state.value.picking) history.link?.let(showLink)
                    }
                }
                if (canDial) {
                    if (!typing) TGComposeToggle(store.t("Join with camera on"), camera, { camera = it }, modern)
                    Box(Modifier.padding(vertical = 8.dp)) {
                        TGComposeField(store.t("Search contacts"), query, { query = it }, modern,
                            prompt = store.t("Search contacts"), capitalize = false)
                    }
                    when {
                        contacts.failed != null -> TGComposeButton(store.t("Reintentar"), modern,
                            { store.launch { store.contacts.load() } })
                        contacts.items == null -> TGSpinner(theme.muted)
                        shown.isEmpty() -> Text(store.t("Sin resultados."), style = theme.small(0.9f, theme.muted))
                    }
                } else Text(store.t("Calls are unavailable on this device."), style = theme.small(0.9f, theme.muted), modifier = Modifier.padding(8.dp))
            }
            if (canDial) itemsIndexed(shown, key = { _, person -> person.id }) { _, person ->
                val chat = chats.chat(person.id) ?: person.chat
                val checked = person.id in selected
                Row(Modifier.fillMaxWidth().toggleable(checked, role = Role.Checkbox, onValueChange = { on ->
                    selected = when {
                        !on -> selected - person.id
                        !calls.groupAvailable -> listOf(person.id)
                        else -> selected + person.id
                    }
                    focus.clearFocus()
                    keyboard?.hide()
                }).padding(8.dp), horizontalArrangement = Arrangement.spacedBy(12.dp), verticalAlignment = Alignment.CenterVertically) {
                    if (modern) TGModernChatAvatar(store, chat, 40.dp) else TGChatAvatar(store, chat, 40.dp)
                    Column(Modifier.weight(1f)) {
                        Text(person.name, style = theme.style(TGTextStyle.BODY, color = theme.title, brush = theme.titleBrush),
                            maxLines = 1, overflow = TextOverflow.Ellipsis)
                        if (person.detail.isNotEmpty()) Text(person.detail, style = theme.small(0.85f, theme.muted),
                            maxLines = 1, overflow = TextOverflow.Ellipsis)
                    }
                    TGCallChoice(checked)
                }
            }
        }
        if (canDial && !typing) Box(Modifier.fillMaxWidth().padding(8.dp), contentAlignment = Alignment.Center) {
            TGComposeButton(store.t("Call") + " (${picked.size})", modern, { store.launch { history.dial(picked, camera) } },
                primary = true, enabled = !state.busy && picked.size == selected.size &&
                    (picked.size == 1 && calls.available || picked.size > 1 && calls.groupAvailable))
        }
    }
}

/** Only the public URL can leave the phone, by an explicit copy or share action. */
@Composable
private fun TGCallLinkSheet(store: TGStore, history: TGCallHistory, entry: TGCreatedCallLink, modern: Boolean,
                            dismiss: () -> Unit) {
    val theme = LocalTGTheme.current
    val clipboard = LocalClipboardManager.current
    val context = LocalContext.current
    val state by history.state.collectAsState()
    val matrix = remember(entry) { tgPanelMatrix(entry.data) }
    var qr by remember(entry) { mutableStateOf(false) }
    var confirm by remember(entry) { mutableStateOf(false) }
    TGHistorySheet(store, modern, store.t("Call link"), dismiss) {
        Column(Modifier.fillMaxWidth().weight(1f, fill = false).tgSheetCap(0.7f).verticalScroll(rememberScrollState())
            .padding(12.dp)) {
            Text(entry.url, style = theme.style(TGTextStyle.BODY, bold = true, color = theme.title, brush = theme.titleBrush),
                modifier = Modifier.padding(8.dp))
            Text(store.t(if (confirm) "Revoke the link and end the call for everyone?" else "Anyone with this link can join the call."),
                style = theme.style(TGTextStyle.SUBHEADLINE, color = if (confirm) theme.danger else theme.secondary),
                modifier = Modifier.padding(8.dp))
            when {
                state.busy -> TGSpinner(theme.muted)
                confirm -> {
                    TGHistoryAction(store.t("Revoke call link"), modern, danger = true) {
                        store.launch { if (history.changeLink(entry)) dismiss() }
                    }
                    TGHistoryAction(store.t("Cancelar"), modern) { confirm = false }
                }
                else -> {
                    TGHistoryAction(store.t("Open call"), modern, TGModernIcons.Call) {
                        store.launch { if (history.joinLink(entry)) dismiss() }
                    }
                    TGHistoryAction(store.t("Copiar"), modern) {
                        clipboard.setText(AnnotatedString(entry.url))
                        store.showToast(store.t("Copiado."))
                    }
                    TGHistoryAction(store.t("Compartir"), modern) {
                        val intent = Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT, entry.url)
                        runCatching { context.startActivity(Intent.createChooser(intent, store.t("Compartir"))) }
                            .onFailure { store.showToast(store.t("No disponible")) }
                    }
                    if (matrix.isNotEmpty()) {
                        TGHistoryAction(store.t("Get QR code"), modern) { qr = !qr }
                        if (qr) TGQRCode(matrix, Modifier.align(Alignment.CenterHorizontally).widthIn(max = 300.dp)
                            .fillMaxWidth().background(Color.White).padding(24.dp))
                    }
                    TGHistoryAction(store.t("Revoke call link"), modern, danger = true) { confirm = true }
                }
            }
        }
    }
}

/** «📞 Join call» under a conference invitation (app.js: the comments-button style). */
@Composable
internal fun TGConferenceButton(store: TGStore, peer: Long, message: Long, modern: Boolean, ink: Color? = null) {
    val calls by store.calls.state.collectAsState()
    if (!calls.groupAvailable) return
    val theme = LocalTGTheme.current
    val open = { store.launch { store.calls.openConference(peer, message) } }
    if (modern) {
        Row(Modifier.clip(RoundedCornerShape(8.dp)).clickable(role = Role.Button, onClick = open).padding(horizontal = 6.dp, vertical = 4.dp),
            verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
            Icon(TGModernIcons.Call, null, tint = ink ?: theme.strong, modifier = Modifier.size(16.dp))
            Text(store.t("Join call"), style = theme.style(TGTextStyle.SUBHEADLINE, bold = true, color = ink ?: theme.strong))
        }
    } else {
        Text("📞 " + store.t("Join call"), style = theme.small(0.9f, ink ?: theme.control),
            modifier = Modifier.clickable(role = Role.Button, onClick = open).padding(vertical = theme.emDp(0.2f)))
    }
}
