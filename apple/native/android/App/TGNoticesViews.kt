// 4.0, phase 3w: the notice of a new message at the top of every screen, in «Clásico» and «Moderno»
// (its state is TGNotices.kt).
package org.tgas.nativeui

import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.slideInVertically
import androidx.compose.animation.slideOutVertically
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.detectVerticalDragGestures
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.setValue
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.semantics.CustomAccessibilityAction
import androidx.compose.ui.semantics.customActions
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import androidx.lifecycle.findViewTreeLifecycleOwner
import kotlinx.coroutines.delay

/** The notice over every screen, in the design in use; and the notification's chat when the app comes back. */
@Composable
fun TGNoticeLayer(store: TGStore, modifier: Modifier = Modifier) {
    val theme = LocalTGTheme.current
    val state by store.notices.state.collectAsState()
    val owner = LocalView.current.findViewTreeLifecycleOwner()
    DisposableEffect(store, owner) {
        val observer = LifecycleEventObserver { _, event -> if (event == Lifecycle.Event.ON_RESUME) store.launch { store.notices.route() } }
        owner?.lifecycle?.addObserver(observer)
        onDispose { owner?.lifecycle?.removeObserver(observer) }
    }
    // Only over the signed-in app: the sign-in and lock screens show none.
    val app by store.state.collectAsState()
    val ready = app.stage == TGStage.READY && !app.locked
    var shown by remember { mutableStateOf<TGNotice?>(null) }
    state.current?.let { shown = it }
    LaunchedEffect(state.current?.serial, state.editing) {
        val notice = state.current ?: return@LaunchedEffect
        if (state.editing) return@LaunchedEffect
        delay(5_500)
        store.notices.dismiss(notice.serial)
    }
    AnimatedVisibility(
        visible = ready && state.current != null,
        enter = slideInVertically(theme.spring()) { -it } + fadeIn(theme.spring()),
        exit = slideOutVertically(theme.spring()) { -it } + fadeOut(theme.spring()),
        modifier = modifier,
    ) {
        val notice = state.current ?: shown ?: return@AnimatedVisibility
        val swipe = Modifier.pointerInput(notice.serial, state.editing) {
            var moved = 0f
            detectVerticalDragGestures(onDragStart = { moved = 0f }, onDragEnd = {
                if (!state.editing && moved < -40f) store.notices.dismiss(notice.serial)
            }) { _, amount -> moved += amount }
        }
        if (theme.modern) TGModernNoticeBanner(store, notice, state, swipe) else TGNoticeBanner(store, notice, state, swipe)
    }
}

/** The sender's photo for a message of the account in use, as the web's avatar(). */
private fun avatarOf(store: TGStore, notice: TGNotice): TGChat? {
    val sender = notice.sender ?: return null
    if (notice.account != store.state.value.account) return null
    return store.chats.state.value.chat(sender) ?: TGChat(id = sender, name = notice.title)
}

/** «Clásico»: the web's box at the top (panel colour inside a line), with «[ Reply ]». */
@Composable
private fun TGNoticeBanner(store: TGStore, notice: TGNotice, state: TGNoticeState, swipe: Modifier) {
    val theme = LocalTGTheme.current
    val focus = remember { FocusRequester() }
    Box(Modifier.fillMaxWidth().padding(horizontal = theme.emDp(0.6f), vertical = theme.emDp(0.4f)), contentAlignment = Alignment.TopCenter) {
        Column(
            swipe
                .widthIn(max = theme.emDp(32f))
                .fillMaxWidth()
                .tgPanelEffects(theme, theme.menuShape)
                .clip(theme.menuShape)
                .background(theme.panel)
                .border(1.dp, theme.line, theme.menuShape)
                .padding(theme.emDp(0.75f))
                .semantics { liveRegion = LiveRegionMode.Polite },
            verticalArrangement = Arrangement.spacedBy(theme.emDp(0.5f)),
        ) {
            if (state.editing) {
                Text(notice.title, style = theme.style(TGTextStyle.BODY, bold = true, color = theme.strong), maxLines = 1,
                    overflow = TextOverflow.Ellipsis)
                TGInput(state.text, { store.notices.edit(it) }, Modifier.focusRequester(focus), placeholder = store.t("Reply"),
                    readOnly = state.tried, action = androidx.compose.ui.text.input.ImeAction.Send,
                    onAction = { store.launch { store.notices.send() } })
                LaunchedEffect(Unit) { runCatching { focus.requestFocus() } }
                state.status?.let { Text(it, style = theme.small(0.85f, theme.muted)) }
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.6f), Alignment.End)) {
                    TGButton(store.t("Cancelar"), { store.notices.dismiss(notice.serial) }, enabled = !state.sending)
                    TGButton(store.t("Enviar"), { store.launch { store.notices.send() } }, primary = true,
                        enabled = state.canSend && !state.sending && state.text.isNotBlank())
                }
            } else {
                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.65f))) {
                    Row(
                        Modifier.weight(1f).semantics(mergeDescendants = true) {
                            customActions = listOf(CustomAccessibilityAction(store.t("Cerrar")) { store.notices.dismiss(notice.serial); true })
                        }.clickable { store.launch { store.notices.open() } },
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.65f)),
                    ) {
                        avatarOf(store, notice)?.let { TGChatAvatar(store, it, theme.emDp(2.4f)) }
                        Column(Modifier.weight(1f)) {
                            Text(notice.title, style = theme.style(TGTextStyle.BODY, bold = true, color = theme.strong), maxLines = 1,
                                overflow = TextOverflow.Ellipsis)
                            if (notice.conversation.isNotEmpty()) {
                                Text(notice.conversation, style = theme.small(0.85f, theme.muted), maxLines = tgReadableLines(), overflow = TextOverflow.Ellipsis)
                            }
                            TGInlineLabel(store, notice.body, notice.emoji, account = notice.account, style = theme.style(TGTextStyle.BODY), maxLines = tgReadableLines(), overflow = TextOverflow.Ellipsis)
                        }
                    }
                    if (notice.reply != null) TGButton(store.t("Reply"), { store.notices.startReply() })
                }
            }
        }
    }
}

/** «Moderno»: a system-like card on the panel colour, with a round «Reply» button. */
@Composable
private fun TGModernNoticeBanner(store: TGStore, notice: TGNotice, state: TGNoticeState, swipe: Modifier) {
    val theme = LocalTGTheme.current
    val focus = remember { FocusRequester() }
    val shape = RoundedCornerShape(24.dp)
    Box(Modifier.fillMaxWidth().padding(horizontal = 10.dp, vertical = 6.dp), contentAlignment = Alignment.TopCenter) {
        Column(
            swipe
                .widthIn(max = 520.dp)
                .fillMaxWidth()
                .shadow(10.dp, shape)
                .clip(shape)
                // The panel colour may be see-through in «Moderno»: the screen under it stays hidden.
                .background(theme.background)
                .background(theme.panel)
                .padding(14.dp)
                .semantics { liveRegion = LiveRegionMode.Polite },
            verticalArrangement = Arrangement.spacedBy(10.dp),
        ) {
            if (state.editing) {
                Text(notice.title, style = theme.style(TGTextStyle.HEADLINE, bold = true), maxLines = tgReadableLines(), overflow = TextOverflow.Ellipsis)
                val reply = store.t("Reply")
                BasicTextField(
                    value = state.text,
                    onValueChange = { store.notices.edit(it) },
                    readOnly = state.tried,
                    textStyle = theme.style(TGTextStyle.BODY),
                    cursorBrush = SolidColor(theme.strong),
                    maxLines = 4,
                    modifier = Modifier.fillMaxWidth().focusRequester(focus).semantics { contentDescription = reply },
                    decorationBox = { field ->
                        Box(Modifier.fillMaxWidth().clip(RoundedCornerShape(14.dp)).background(theme.fill(theme.background))
                            .padding(horizontal = 12.dp, vertical = 10.dp)) {
                            if (state.text.isEmpty()) Text(reply, style = theme.style(TGTextStyle.BODY, color = theme.muted))
                            field()
                        }
                    },
                )
                LaunchedEffect(Unit) { runCatching { focus.requestFocus() } }
                state.status?.let { Text(it, style = theme.style(TGTextStyle.FOOTNOTE, color = theme.muted)) }
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    TGModernSecondaryButton({ store.notices.dismiss(notice.serial) }, Modifier.weight(1f), enabled = !state.sending) {
                        Text(store.t("Cancelar"), style = theme.style(TGTextStyle.BODY, color = theme.strong))
                    }
                    TGModernPrimaryButton({ store.launch { store.notices.send() } }, Modifier.weight(1f),
                        enabled = state.canSend && !state.sending && state.text.isNotBlank()) {
                        Text(store.t("Enviar"), style = theme.style(TGTextStyle.BODY, bold = true, color = theme.background))
                    }
                }
            } else {
                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                    Row(
                        Modifier.weight(1f).semantics(mergeDescendants = true) {
                            customActions = listOf(CustomAccessibilityAction(store.t("Cerrar")) { store.notices.dismiss(notice.serial); true })
                        }.clickable { store.launch { store.notices.open() } },
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(12.dp),
                    ) {
                        val sender = avatarOf(store, notice)
                        if (sender != null) TGModernChatAvatar(store, sender, 40.dp)
                        else Box(Modifier.size(40.dp).clip(CircleShape).background(theme.strong.copy(alpha = 0.16f)),
                            contentAlignment = Alignment.Center) {
                            Icon(TGModernIcons.Chat, null, tint = theme.strong, modifier = Modifier.size(20.dp))
                        }
                        Column(Modifier.weight(1f)) {
                            Text(notice.title, style = theme.style(TGTextStyle.HEADLINE, bold = true), maxLines = tgReadableLines(), overflow = TextOverflow.Ellipsis)
                            if (notice.conversation.isNotEmpty()) {
                                Text(notice.conversation, style = theme.style(TGTextStyle.CAPTION, color = theme.muted), maxLines = 1,
                                    overflow = TextOverflow.Ellipsis)
                            }
                            TGInlineLabel(store, notice.body, notice.emoji, account = notice.account, style = theme.style(TGTextStyle.SUBHEADLINE), maxLines = tgReadableLines(2), overflow = TextOverflow.Ellipsis)
                        }
                    }
                    if (notice.reply != null) {
                        val reply = store.t("Reply")
                        Box(
                            Modifier.size(40.dp).clip(CircleShape).background(theme.fill(theme.background))
                                .clickable(onClickLabel = reply) { store.notices.startReply() }
                                .semantics { contentDescription = reply },
                            contentAlignment = Alignment.Center,
                        ) {
                            Icon(TGModernIcons.Reply, null, tint = theme.strong, modifier = Modifier.size(20.dp))
                        }
                    }
                }
            }
        }
    }
}
