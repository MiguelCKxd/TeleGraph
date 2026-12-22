// 4.0 phase 3f: what the native chat on Android sends besides text and files, and the polls it shows, as
// app.js and native/ios/App/TGCompose.swift: «Adjuntar»'s Poll, Contact, Article and Checklist (pollSheet,
// shareContactSheet, articleSheet, checklistSheet), holding «Enviar» (sendOptions: without sound,
// scheduleSheet, scheduledList), a poll in a message (pollNode: vote, results, take the vote back, add an
// answer, close it) and an article read whole (articleView). The calls live in TGConversation.kt.
package org.tgas.nativeui

import android.content.res.Configuration
import androidx.compose.foundation.ExperimentalFoundationApi
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.interaction.collectIsFocusedAsState
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.asPaddingValues
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.lazy.LazyColumn
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.map
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.layout.statusBars
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.layout.wrapContentHeight
import androidx.compose.foundation.pager.HorizontalPager
import androidx.compose.foundation.pager.rememberPagerState
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.toggleable
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.text.selection.SelectionContainer
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.filled.Search
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.Send
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.Delete
import androidx.compose.material.icons.filled.Edit
import androidx.compose.material.icons.filled.KeyboardArrowDown
import androidx.compose.material.icons.filled.KeyboardArrowUp
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.BottomSheetDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.DatePicker
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.SelectableDates
import androidx.compose.material3.SheetState
import androidx.compose.material3.SheetValue
import androidx.compose.material3.Switch
import androidx.compose.material3.SwitchDefaults
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TimePicker
import androidx.compose.material3.TimePickerDefaults
import androidx.compose.material3.DatePickerDefaults
import androidx.compose.material3.rememberDatePickerState
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.material3.rememberTimePickerState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.key
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.produceState
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.runtime.withFrameNanos
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.hapticfeedback.HapticFeedbackType
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalClipboardManager
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalHapticFeedback
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.stateDescription
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.input.KeyboardCapitalization
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.launch
import java.text.DateFormat
import java.text.SimpleDateFormat
import java.util.Calendar
import java.util.Date
import java.util.TimeZone

// ---- a form in a sheet

/**
 * A sheet that makes a message (app.js formSheet): its fields, «Create» or «Enviar» and «Cancelar». What
 * failed shows inside it (the app's short message would stay under the sheet). The fields scroll over the
 * keyboard, so the buttons stay above it. [onGone] runs once it has gone.
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
internal fun TGComposeForm(
    store: TGStore, title: String, action: String, modern: Boolean, ready: Boolean,
    submit: suspend () -> Boolean, onGone: () -> Unit, content: @Composable ColumnScope.() -> Unit,
) {
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    var busy by remember { mutableStateOf(false) }
    var problem by remember { mutableStateOf<String?>(null) }
    val sheet = rememberModalBottomSheetState(skipPartiallyExpanded = true, confirmValueChange = { !busy })
    val leave: () -> Unit = { scope.launch { sheet.hide() }.invokeOnCompletion { onGone() } }
    val run: () -> Unit = run@{
        if (!ready || busy) return@run
        busy = true
        problem = null
        store.dismissToast()
        scope.launch {
            // 5.1: a form that went stays busy while it goes down (its button came back and a second tap sent it
            // twice); an unexpected failure no longer leaves it spinning for ever.
            val done = try { submit() } catch (error: Exception) {
                if (error is kotlinx.coroutines.CancellationException) throw error
                false
            }
            if (done) { leave(); return@launch }
            busy = false
            store.state.value.toast?.let { text ->
                problem = text
                store.dismissToast(text)
            }
        }
    }
    if (!modern) {
        TGSheet({ if (!busy) onGone() }, sheet, title) {
            TGSheetRoom(theme.emDp(3f)) {
                Column(Modifier.weight(1f, fill = false).verticalScroll(rememberScrollState()).padding(horizontal = theme.emDp(0.4f))
                    .padding(bottom = theme.emDp(0.4f)), verticalArrangement = Arrangement.spacedBy(theme.emDp(0.6f)), content = content)
                problem?.let { Text(it, style = theme.small(0.9f, theme.danger), modifier = Modifier.padding(horizontal = theme.emDp(0.4f))) }
                Row(Modifier.fillMaxWidth().padding(top = theme.emDp(0.4f)),
                    horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.4f), Alignment.CenterHorizontally),
                    verticalAlignment = Alignment.CenterVertically) {
                    if (busy) TGSpinner(theme.strong)
                    TGButton(action, run, primary = true, enabled = ready && !busy)
                    TGButton(store.t("Cancelar"), leave, enabled = !busy)
                }
            }
        }
    } else {
        TGModernMaterial {
            ModalBottomSheet(onDismissRequest = onGone, sheetState = sheet, containerColor = theme.fill(theme.panel),
                shape = theme.modernSheetShape, dragHandle = { BottomSheetDefaults.DragHandle(color = theme.muted) }) {
                TGSheetRoom(56.dp) {
                    Row(Modifier.fillMaxWidth().padding(horizontal = 8.dp), verticalAlignment = Alignment.CenterVertically) {
                        TextButton(leave, enabled = !busy) {
                            Text(store.t("Cancelar"), style = theme.style(TGTextStyle.BODY, color = theme.controlStrong, brush = theme.controlStrongBrush))
                        }
                        Text(title, style = theme.style(TGTextStyle.HEADLINE, bold = true, color = theme.title, brush = theme.titleBrush), maxLines = tgReadableLines(),
                            overflow = TextOverflow.Ellipsis, textAlign = theme.presentation.sheetAlign.orCentered, modifier = Modifier.tgHeading().weight(1f))
                        if (busy) {
                            CircularProgressIndicator(color = theme.strong, strokeWidth = 2.dp,
                                modifier = Modifier.padding(horizontal = 20.dp).size(20.dp))
                        } else {
                            TextButton(run, enabled = ready) {
                                Text(action, style = theme.style(TGTextStyle.BODY, bold = true, color = if (ready) theme.controlStrong else theme.muted))
                            }
                        }
                    }
                    Column(Modifier.weight(1f, fill = false).verticalScroll(rememberScrollState()).padding(horizontal = 20.dp)
                        .padding(top = 6.dp, bottom = 24.dp), verticalArrangement = Arrangement.spacedBy(14.dp)) {
                        content()
                        problem?.let { Text(it, style = theme.style(TGTextStyle.FOOTNOTE, color = theme.danger)) }
                    }
                }
            }
        }
    }
}

/**
 * A sheet's content with the keyboard's room under it: it shrinks (its fields scroll) instead of rising
 * under the status bar. [reserve] is what the sheet draws above it (its title or handle).
 */
@Composable
private fun TGSheetRoom(reserve: Dp, content: @Composable ColumnScope.() -> Unit) {
    val top = WindowInsets.statusBars.asPaddingValues().calculateTopPadding()
    BoxWithConstraints {
        Column(Modifier.heightIn(max = (maxHeight - top - reserve).coerceAtLeast(160.dp)).imePadding(), content = content)
    }
}

/**
 * After [key] changes (what the sheet shows arrived while it rose), the sheet settles at its new size:
 * Material keeps the old one when the size changes in the middle of its animation.
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun TGSheetSettle(sheet: SheetState, key: Any?) {
    LaunchedEffect(key) {
        withFrameNanos {}
        runCatching {
            when (sheet.targetValue) {
                SheetValue.Expanded -> sheet.expand()
                SheetValue.PartiallyExpanded -> sheet.partialExpand()
                SheetValue.Hidden -> {}
            }
        }
    }
}

/** A field of a form: its label above in «Clásico»; in «Moderno» the label is the prompt (or above it). */
@Composable
internal fun TGComposeField(
    label: String, value: String, onChange: (String) -> Unit, modern: Boolean, prompt: String? = null,
    lines: Int = 1, keyboard: KeyboardType = KeyboardType.Text, capitalize: Boolean = true,
    /** Phase 3o: hides what is typed (the app lock's password). */
    secure: Boolean = false,
    /** Over a surface matching the field background, show the editable area even before focus. */
    outlined: Boolean = false,
) {
    val theme = LocalTGTheme.current
    val placeholder = prompt ?: if (modern) label else ""
    val interaction = remember { MutableInteractionSource() }
    val focused by interaction.collectIsFocusedAsState()
    val field: @Composable () -> Unit = {
        BasicTextField(
            value = value,
            onValueChange = onChange,
            singleLine = lines == 1,
            minLines = lines,
            maxLines = if (lines == 1) 1 else lines * 2,
            textStyle = theme.style(TGTextStyle.BODY),
            cursorBrush = SolidColor(if (modern) theme.strong else theme.text),
            keyboardOptions = KeyboardOptions(keyboardType = if (secure) KeyboardType.Password else keyboard,
                capitalization = if (capitalize && !secure) KeyboardCapitalization.Sentences else KeyboardCapitalization.None,
                autoCorrectEnabled = capitalize && !secure),
            visualTransformation = if (secure) PasswordVisualTransformation() else VisualTransformation.None,
            interactionSource = interaction,
            modifier = Modifier.fillMaxWidth().semantics { contentDescription = label },
            decorationBox = { inner ->
                Box(
                    if (modern) Modifier.fillMaxWidth().clip(theme.modernFieldShape).tgBackground(theme)
                        .then(if (outlined) Modifier.border(1.dp, if (focused) theme.controlStrong else theme.line,
                            theme.modernFieldShape) else Modifier).padding(14.dp)
                    else Modifier.fillMaxWidth().clip(theme.buttonShape).background(theme.fill(theme.panel))
                        .border(1.dp, if (focused) theme.text else theme.line, theme.buttonShape)
                        .padding(horizontal = theme.emDp(0.6f), vertical = theme.emDp(0.55f)),
                ) {
                    if (value.isEmpty() && placeholder.isNotEmpty()) {
                        Text(placeholder, style = theme.style(TGTextStyle.BODY, color = if (modern) theme.secondary else theme.muted))
                    }
                    inner()
                }
            },
        )
    }
    if (modern) {
        Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
            if (prompt != null) Text(label, style = theme.style(TGTextStyle.FOOTNOTE, color = theme.secondary, brush = theme.secondaryBrush))
            field()
        }
    } else {
        TGLabeledField(label, null, field)
    }
}

/** A choice that is on or off: «[x] Text» in «Clásico», the system's switch in «Moderno». Phase 3m: one the
 *  account may not change shows dimmed ([enabled]). */
@Composable
internal fun TGComposeToggle(label: String, checked: Boolean, onChange: (Boolean) -> Unit, modern: Boolean, enabled: Boolean = true) {
    val theme = LocalTGTheme.current
    if (modern) {
        Row(Modifier.fillMaxWidth().heightIn(min = 44.dp).alpha(if (enabled) 1f else 0.45f)
            .toggleable(checked, enabled = enabled, role = Role.Switch, onValueChange = onChange),
            verticalAlignment = Alignment.CenterVertically) {
            Text(label, style = theme.style(TGTextStyle.BODY), modifier = Modifier.weight(1f))
            Spacer(Modifier.width(12.dp))
            Switch(checked, null, enabled = enabled, colors = SwitchDefaults.colors(checkedTrackColor = theme.controlStrong,
                checkedThumbColor = Color.White, uncheckedTrackColor = theme.secondary.copy(alpha = 0.4f), uncheckedThumbColor = Color.White,
                uncheckedBorderColor = Color.Transparent))
        }
    } else {
        Row(Modifier.alpha(if (enabled) 1f else 0.45f), verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.5f))) {
            TGToggle(checked, label, enabled = enabled, onChange = onChange)
            Text(label, style = theme.small(0.9f, theme.text, brush = theme.textBrush),
                modifier = Modifier.weight(1f).clickable(enabled = enabled, role = Role.Switch) { onChange(!checked) })
        }
    }
}

/** A button of a form or a poll: TeleGraph's in «Clásico», a quiet capsule in «Moderno». */
@Composable
internal fun TGComposeButton(title: String, modern: Boolean, onClick: () -> Unit, primary: Boolean = false, danger: Boolean = false,
                             enabled: Boolean = true, ink: Color? = null, modifier: Modifier = Modifier, label: String = title) {
    val theme = LocalTGTheme.current
    if (modern) {
        val color = ink ?: theme.controlStrong
        Text(title, style = theme.style(TGTextStyle.SUBHEADLINE, bold = primary, color = if (danger) theme.danger else color),
            modifier = modifier.then(if (label == title) Modifier else Modifier.semantics { contentDescription = label })
                .alpha(if (enabled) 1f else 0.45f).clip(CircleShape)
                .background(color.copy(alpha = if (primary) 0.18f else 0.08f))
                .clickable(enabled = enabled, role = Role.Button, onClick = onClick)
                .wrapContentHeight(Alignment.CenterVertically)
                .padding(horizontal = 12.dp, vertical = 7.dp))
    } else {
        TGButton(title, onClick, modifier, primary = primary, danger = danger, enabled = enabled, label = label)
    }
}

// ---- the sheets of «Adjuntar»

/** The sheet a choice of «Adjuntar» that is not a file raises. */
@Composable
internal fun TGComposeSheet(store: TGStore, kind: TGAttachKind, modern: Boolean, onGone: () -> Unit) {
    when (kind) {
        TGAttachKind.POLL -> TGPollForm(store, modern, onGone)
        TGAttachKind.CHECKLIST -> TGChecklistForm(store, modern, onGone)
        TGAttachKind.ARTICLE -> TGArticleForm(store, modern, onGone)
        else -> TGContactCardSheet(store, modern, onGone)
    }
}

/**
 * «Poll» (app.js pollSheet): the question, two to twelve answers, quiz with its right answers and
 * explanation, anonymous and several answers; «More options» holds the rest.
 */
@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun TGPollForm(store: TGStore, modern: Boolean, onGone: () -> Unit) {
    val theme = LocalTGTheme.current
    var draft by remember { mutableStateOf(TGPollDraft()) }
    var more by remember { mutableStateOf(false) }
    TGComposeForm(store, store.t("Poll"), store.t("Create"), modern, draft.ready, { store.conversation.sendPoll(draft) }, onGone) {
        TGComposeField(store.t("Question"), draft.question, { draft = draft.copy(question = it) }, modern, lines = 2)
        TGComposeToggle(store.t("Quiz"), draft.quiz, { draft = draft.copy(quiz = it) }, modern)
        draft.answers.forEachIndexed { index, answer ->
            key(index) {
                TGComposeField(store.t("Answer") + " ${index + 1}", answer, { text ->
                    draft = draft.copy(answers = draft.answers.toMutableList().also { it[index] = text })
                }, modern)
                if (draft.quiz) {
                    TGComposeToggle(store.t("Correct answer"), index in draft.correct, { on ->
                        draft = draft.copy(correct = if (on) draft.correct + index else draft.correct - index)
                    }, modern)
                }
            }
        }
        // «Add answer» and «Remove last answer» (two at least, twelve at most).
        val add = { draft = draft.copy(answers = draft.answers + "") }
        val remove = {
            val left = draft.answers.dropLast(1)
            draft = draft.copy(answers = left, correct = draft.correct.filter { it < left.size }.toSet())
        }
        if (modern) {
            Row(horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                listOf(
                    Triple(store.t("Add answer"), Icons.Filled.Add, draft.answers.size < 12) to add,
                    Triple(store.t("Remove last answer"), Icons.Filled.Close, draft.answers.size > 2) to remove,
                ).forEach { (button, action) ->
                    val (label, icon, enabled) = button
                    val tint = if (enabled) theme.controlStrong else theme.controlStrong.copy(alpha = 0.38f)
                    TextButton(action, enabled = enabled) {
                        Icon(icon, null, tint = tint, modifier = Modifier.size(18.dp))
                        Spacer(Modifier.width(4.dp))
                        Text(label, style = theme.style(TGTextStyle.SUBHEADLINE, color = tint))
                    }
                }
            }
        } else {
            FlowRow(horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.3f))) {
                TGButton(store.t("Add answer"), add, enabled = draft.answers.size < 12)
                TGButton(store.t("Remove last answer"), remove, enabled = draft.answers.size > 2)
            }
        }
        if (draft.quiz) {
            TGComposeField(store.t("Quiz explanation"), draft.solution, { draft = draft.copy(solution = it) }, modern, lines = 2)
        }
        TGComposeToggle(store.t("Anonymous votes"), draft.anonymous, { draft = draft.copy(anonymous = it) }, modern)
        TGComposeToggle(store.t("Multiple answers"), draft.multiple, { draft = draft.copy(multiple = it) }, modern)
        // «More options» (the web's <details>).
        if (modern) {
            TextButton({ more = !more }) {
                Text(store.t("More options"), style = theme.style(TGTextStyle.SUBHEADLINE, bold = true, color = theme.controlStrong, brush = theme.controlStrongBrush))
                Spacer(Modifier.width(4.dp))
                Icon(if (more) Icons.Filled.KeyboardArrowUp else Icons.Filled.KeyboardArrowDown, null, tint = theme.controlStrong)
            }
        } else {
            TGButton((if (more) "▾ " else "▸ ") + store.t("More options"), { more = !more })
        }
        if (more) {
            if (!draft.quiz) {
                TGComposeToggle(store.t("Participants can add answers"), draft.openAnswers, { draft = draft.copy(openAnswers = it) }, modern)
                TGComposeToggle(store.t("Allow changing the vote"), draft.revoting, { draft = draft.copy(revoting = it) }, modern)
            }
            TGComposeToggle(store.t("Shuffle answer order"), draft.shuffle, { draft = draft.copy(shuffle = it) }, modern)
            TGComposeToggle(store.t("Hide results until the poll closes"), draft.hiddenResults, { draft = draft.copy(hiddenResults = it) }, modern)
            TGComposeToggle(store.t("Only eligible subscribers can vote"), draft.subscribersOnly, { draft = draft.copy(subscribersOnly = it) }, modern)
            TGComposeField(store.t("Allowed country codes, comma-separated (optional)"), draft.countries,
                { draft = draft.copy(countries = it) }, modern, prompt = "ES, MX", capitalize = false)
            TGComposeField(store.t("Close after this many seconds (optional)"), draft.closePeriod,
                { text -> draft = draft.copy(closePeriod = text.filter(Char::isDigit)) }, modern, prompt = "3600", keyboard = KeyboardType.Number)
        }
    }
}

/** «Checklist» (app.js checklistSheet): a title and one task per line. */
@Composable
private fun TGChecklistForm(store: TGStore, modern: Boolean, onGone: () -> Unit) {
    var title by remember { mutableStateOf("") }
    var tasks by remember { mutableStateOf("") }
    val ready = title.isNotBlank() && tasks.lines().any { it.isNotBlank() }
    TGComposeForm(store, store.t("Checklist"), store.t("Enviar"), modern, ready, { store.conversation.sendChecklist(title, tasks) }, onGone) {
        TGComposeField(store.t("Title"), title, { title = it }, modern)
        TGComposeField(store.t("Tasks"), tasks, { tasks = it }, modern, prompt = store.t("One task per line"), lines = 4)
    }
}

/** «Article» (app.js articleSheet): Markdown or HTML, right to left, addresses left as they are. */
@Composable
private fun TGArticleForm(store: TGStore, modern: Boolean, onGone: () -> Unit) {
    val theme = LocalTGTheme.current
    var source by remember { mutableStateOf("") }
    var html by remember { mutableStateOf(false) }
    var rtl by remember { mutableStateOf(false) }
    var noLinks by remember { mutableStateOf(false) }
    val example = "# " + store.t("Title") + "\n\n" + store.t("Text") + " **" + store.t("Bold") + "** _" + store.t("Italic") + "_"
    TGComposeForm(store, store.t("Article"), store.t("Enviar"), modern, source.isNotBlank(),
        { store.conversation.sendArticle(source, html, rtl, noLinks) }, onGone) {
        TGComposeField(store.t("Article"), source, { source = it }, modern, prompt = example, lines = 8, capitalize = false)
        if (modern) {
            // A segmented choice, as the system's.
            Row(Modifier.fillMaxWidth().clip(theme.modernFieldShape).tgBackground(theme).padding(3.dp)) {
                listOf(false to "Markdown", true to "HTML").forEach { (value, name) ->
                    Text(name, style = theme.style(TGTextStyle.SUBHEADLINE, bold = html == value,
                        color = if (html == value) theme.background else theme.text), textAlign = TextAlign.Center,
                        modifier = Modifier.weight(1f).clip(theme.modernFieldShape)
                            .background(if (html == value) theme.strong else Color.Transparent)
                            .semantics { selected = html == value }
                            .clickable(role = Role.Tab) { html = value }.padding(vertical = 8.dp))
                }
            }
        } else {
            TGLabeledField(store.t("Format"), null) {
                Row(horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.3f))) {
                    TGButton((if (!html) "● " else "") + "Markdown", { html = false }, primary = !html)
                    TGButton((if (html) "● " else "") + "HTML", { html = true }, primary = html)
                }
            }
        }
        TGComposeToggle(store.t("Right to left"), rtl, { rtl = it }, modern)
        TGComposeToggle(store.t("Do not turn addresses into links"), noLinks, { noLinks = it }, modern)
    }
}

/** «Share contact» (app.js shareContactSheet): any name and number, or one of the contacts that has a phone. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun TGContactCardSheet(store: TGStore, modern: Boolean, onGone: () -> Unit) {
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    val contacts by store.contacts.state.collectAsState()
    var manual by remember { mutableStateOf(false) }
    var first by remember { mutableStateOf("") }
    var last by remember { mutableStateOf("") }
    var phone by remember { mutableStateOf("") }
    // 5.1: a failed list said nothing and spun for ever; now it says why and offers «Reintentar».
    var tries by remember { mutableIntStateOf(0) }
    var asking by remember { mutableStateOf(store.contacts.state.value.items == null) }
    LaunchedEffect(tries) {
        if (store.contacts.state.value.items != null) return@LaunchedEffect
        asking = true
        try { store.contacts.load() } finally { asking = false }
    }
    val failure = contacts.failed?.takeIf { contacts.items == null && !asking }
    if (manual) {
        TGComposeForm(store, store.t("Share contact"), store.t("Enviar"), modern,
            (first + last).isNotBlank() && phone.count(Char::isDigit) >= 5,
            { store.conversation.sendContact(first, last, phone) }, onGone) {
            TGComposeField(store.t("First name"), first, { first = it }, modern)
            TGComposeField(store.t("Last name"), last, { last = it }, modern)
            TGComposeField(store.t("Phone number"), phone, { phone = it }, modern, prompt = "+34…", keyboard = KeyboardType.Phone)
        }
        return
    }
    val sheet = rememberModalBottomSheetState(skipPartiallyExpanded = !modern)
    val leave: () -> Unit = { scope.launch { sheet.hide() }.invokeOnCompletion { onGone() } }
    // 5.1: drawn lazily, by id (the whole address book was composed at once); an id appears once.
    val people = remember(contacts.items) { contacts.items.orEmpty().filter { it.phone.isNotEmpty() }.distinctBy { it.id } }
    TGSheetSettle(sheet, contacts.items?.size)
    // 5.1: one card per sheet: a second tap while it went down sent another contact.
    var sent by remember { mutableStateOf(false) }
    val send: (TGContact) -> Unit = send@{ person ->
        if (sent) return@send
        sent = true
        leave()
        // In the store's scope: this sheet's ends as it closes.
        store.launch { store.conversation.sendContact(person.first.ifEmpty { person.name }, person.last, person.phone) }
    }
    val manualLabel = store.t("First name") + " / " + store.t("Phone number") + "…"
    if (!modern) {
        TGSheet(onGone, sheet, store.t("Share contact")) {
            TGSheetItem(manualLabel) { manual = true }
            LazyColumn(Modifier.heightIn(max = 380.dp)) {
                if (failure != null) item(key = "failed") {
                    Column(Modifier.padding(theme.emDp(0.6f)), verticalArrangement = Arrangement.spacedBy(theme.emDp(0.3f))) {
                        Text(failure, style = theme.small(0.9f, theme.danger))
                        TGButton(store.t("Reintentar"), { tries++ })
                    }
                } else if (contacts.items == null) item(key = "loading") { Box(Modifier.padding(theme.emDp(0.6f))) { TGSpinner() } }
                items(people, key = { it.id }) { person -> TGSheetItem(person.name + " · +" + person.phone) { send(person) } }
            }
            TGSheetItem(store.t("Cancelar"), onClick = leave)
        }
    } else {
        TGModernMaterial {
            ModalBottomSheet(onDismissRequest = onGone, sheetState = sheet, containerColor = theme.fill(theme.panel),
                shape = theme.modernSheetShape, dragHandle = { BottomSheetDefaults.DragHandle(color = theme.muted) }) {
                Row(Modifier.fillMaxWidth().padding(start = 20.dp, end = 8.dp), verticalAlignment = Alignment.CenterVertically) {
                    Text(store.t("Share contact"), style = theme.style(TGTextStyle.TITLE3, bold = true, color = theme.title, brush = theme.titleBrush),
                        modifier = Modifier.tgHeading().weight(1f))
                    TextButton(leave) { Text(store.t("Cancelar"), style = theme.style(TGTextStyle.BODY, color = theme.controlStrong, brush = theme.controlStrongBrush)) }
                }
                LazyColumn(contentPadding = PaddingValues(bottom = 24.dp)) {
                    item(key = "manual") {
                    Row(Modifier.fillMaxWidth().heightIn(min = 52.dp).clickable(role = Role.Button) { manual = true }
                        .padding(horizontal = 20.dp), verticalAlignment = Alignment.CenterVertically) {
                        Icon(Icons.Filled.Edit, null, tint = theme.controlStrong, modifier = Modifier.size(22.dp))
                        Spacer(Modifier.width(16.dp))
                        Text(manualLabel, style = theme.style(TGTextStyle.BODY, color = theme.controlStrong, brush = theme.controlStrongBrush))
                    }
                    }
                    if (failure != null) item(key = "failed") {
                        Row(Modifier.fillMaxWidth().padding(horizontal = 20.dp, vertical = 8.dp), verticalAlignment = Alignment.CenterVertically) {
                            Text(failure, style = theme.style(TGTextStyle.FOOTNOTE, color = theme.danger), modifier = Modifier.weight(1f))
                            TextButton({ tries++ }) {
                                Text(store.t("Reintentar"), style = theme.style(TGTextStyle.BODY, color = theme.controlStrong, brush = theme.controlStrongBrush))
                            }
                        }
                    } else if (contacts.items == null) item(key = "loading") {
                        Box(Modifier.fillMaxWidth().padding(16.dp), contentAlignment = Alignment.Center) {
                            CircularProgressIndicator(color = theme.secondary, strokeWidth = 2.dp, modifier = Modifier.size(22.dp))
                        }
                    }
                    items(people, key = { it.id }) { person ->
                        Row(Modifier.fillMaxWidth().heightIn(min = 60.dp).clickable(role = Role.Button) { send(person) }
                            .padding(horizontal = 20.dp, vertical = 8.dp), verticalAlignment = Alignment.CenterVertically) {
                            TGModernChatAvatar(store, person.chat, 40.dp)
                            Spacer(Modifier.width(14.dp))
                            Column {
                                Text(person.name, style = theme.style(TGTextStyle.BODY), maxLines = 1, overflow = TextOverflow.Ellipsis)
                                Text("+" + person.phone, style = theme.style(TGTextStyle.FOOTNOTE, color = theme.secondary, brush = theme.secondaryBrush), maxLines = 1)
                            }
                        }
                    }
                }
            }
        }
    }
}

// ---- holding «Enviar»

/** What holding «Enviar» leads to: its choices, the time for later and the chat's messages for later. */
enum class TGSendSheet { OPTIONS, SCHEDULE, AI, ONLINE, PREVIEW, EFFECTS, BOT, ABOVE, BELOW }

/**
 * app.js sendOptions: «Send without sound» ([TGSendSheet.OPTIONS]) and «Schedule message» when there is
 * something to send. 4.3: «Scheduled messages» is in the chat's menus instead ([TGMessageTool.Scheduled]).
 */
internal fun TGConversationState.sendChoices(chat: TGChat): List<TGSendSheet> {
    val secret = chat.kind == "secret"
    val sending = canSubmit && editing == null
    // 4.3: «Send when online» (Telegram's): a person offline whose last seen shows, not in a topic or a thread.
    val online = sending && chat.kind == "user" && chat.sendWhenOnline && topic == null && threadRoot == null
    val panel = sending && !secret && !draftUnsupported && discussion == null && !preview && attachments.isEmpty()
    return listOfNotNull(TGSendSheet.AI.takeIf { !secret }, TGSendSheet.OPTIONS.takeIf { sending },
        TGSendSheet.SCHEDULE.takeIf { sending && !secret }, TGSendSheet.ONLINE.takeIf { online },
        TGSendSheet.PREVIEW.takeIf { panel && (composerText.contains('.') || composerFormats.any { it.style == "link" }) },
        TGSendSheet.EFFECTS.takeIf { panel && chat.kind == "user" && !chat.isSelf },
        TGSendSheet.BOT.takeIf { panel && tgInlineQuery(composerText) },
        (if (captionAbove) TGSendSheet.BELOW else TGSendSheet.ABOVE).takeIf { sending && !secret && movableCaption })
}

/** The label and icon of a choice of holding «Enviar». */
internal fun TGSendSheet.label(store: TGStore): String = store.t(when (this) {
    TGSendSheet.PREVIEW -> "Link preview"
    TGSendSheet.EFFECTS -> "Message effects"
    TGSendSheet.BOT -> "Search with bot"
    TGSendSheet.ABOVE -> "Caption above"
    TGSendSheet.BELOW -> "Caption below"
    TGSendSheet.OPTIONS -> "Send without sound"
    TGSendSheet.SCHEDULE -> if (store.conversation.state.value.peer?.let { store.chats.state.value.chat(it)?.isSelf } == true)
        "Create a reminder" else "Schedule message"
    TGSendSheet.AI -> "Telegram AI"
    TGSendSheet.ONLINE -> "Send when online"
})

internal val TGSendSheet.icon get() = when (this) {
    TGSendSheet.PREVIEW -> TGModernIcons.OpenFile
    TGSendSheet.EFFECTS -> TGModernIcons.Smiley
    TGSendSheet.BOT -> Icons.Filled.Search
    TGSendSheet.ABOVE, TGSendSheet.BELOW -> Icons.Filled.Edit
    TGSendSheet.OPTIONS -> TGModernIcons.Muted
    TGSendSheet.SCHEDULE -> TGModernIcons.Clock
    TGSendSheet.AI -> Icons.Filled.Edit
    TGSendSheet.ONLINE -> TGModernIcons.Person
}

/** 4.3: what a choice that sends at once does: without sound, or to wait for the other person to come online.
 *  False for a choice that raises a sheet of its own. */
internal fun TGSendSheet.sendsAtOnce(store: TGStore, scope: kotlinx.coroutines.CoroutineScope): Boolean = when (this) {
    TGSendSheet.PREVIEW, TGSendSheet.EFFECTS, TGSendSheet.BOT -> true.also { store.composePanel(name.lowercase()) }
    TGSendSheet.ABOVE, TGSendSheet.BELOW -> true.also { store.conversation.toggleCaption() }
    TGSendSheet.OPTIONS -> true.also { scope.launch { store.conversation.submit(silent = true) } }
    TGSendSheet.ONLINE -> true.also { scope.launch { store.conversation.submit(schedule = SCHEDULE_WHEN_ONLINE) } }
    else -> false
}

/**
 * What a choice of holding «Enviar» does: [TGSendSheet.OPTIONS] sends at once without sound; the others
 * raise their sheet. In «Clásico» holding it first raises the sheet of choices ([sheet] OPTIONS).
 */
@Composable
internal fun TGSendSheets(store: TGStore, chat: TGChat, conversation: TGConversationState, modern: Boolean,
                          sheet: TGSendSheet?, set: (TGSendSheet?) -> Unit) {
    val scope = rememberCoroutineScope()
    when (sheet) {
        TGSendSheet.OPTIONS -> if (!modern) {
            TGChoices(store.t("Enviar"), { set(null) }, conversation.sendChoices(chat).map { choice ->
                TGChoice(choice.label(store)) {
                    if (!choice.sendsAtOnce(store, scope)) set(choice)
                }
            } + TGChoice(store.t("Cancelar")) {})
        }
        TGSendSheet.SCHEDULE -> if (chat.isSelf && conversation.attachments.isEmpty()) {
            TGDateDialog(store, System.currentTimeMillis() + 300000L, true, { set(null) }) { seconds, period, silent ->
                val current = store.conversation.state.value
                current.peer == chat.id && current.account == conversation.account &&
                    store.conversation.submit(silent = silent, reminder = seconds, period = period)
            }
        } else TGScheduleSheet(store, modern, send = { stamp ->
            // Sent from the composer's scope: the sheet's own ends as it goes down.
            scope.launch { store.conversation.submit(schedule = stamp) }
            true
        }, onGone = { set(null) })
        TGSendSheet.AI -> TGComposeAISheet(store, chat, modern) { set(null) }
        TGSendSheet.ONLINE, TGSendSheet.PREVIEW, TGSendSheet.EFFECTS, TGSendSheet.BOT, TGSendSheet.ABOVE,
        TGSendSheet.BELOW, null -> {}
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun TGComposeAISheet(store: TGStore, chat: TGChat, modern: Boolean, close: () -> Unit) {
    val model = store.conversation
    val input = remember { model.composeInput(chat) }
    val shell by store.state.collectAsState()
    val conversation by model.state.collectAsState()
    val current = input != null && shell.revision == input.revision && conversation.peer == chat.id && model.composeCurrent(input)
    if (!current || input == null || input.text.isBlank()) {
        LaunchedEffect(Unit) {
            if (current && input?.text.isNullOrBlank()) store.showToast(store.t("Escribe un mensaje"))
            close()
        }
        return
    }

    // 5.0.1.1: «Telegram AI» from the send button opens the same writer as the «Ai» button; the older list of
    // proofread, emojis and translation also offers the writer while editing.
    var writing by remember { mutableStateOf(if (input.editing == null) TGAIOptions() else null) }
    writing?.let { options ->
        TGAIWriterSheet(store, chat, modern, input, options, close)
        return
    }
    var languages by remember { mutableStateOf(false) }
    var busy by remember { mutableStateOf(false) }
    var answer by remember { mutableStateOf<TGComposeResult?>(null) }
    var problem by remember { mutableStateOf<String?>(null) }
    val scope = rememberCoroutineScope()
    val sheet = rememberModalBottomSheetState(skipPartiallyExpanded = true)
    val theme = LocalTGTheme.current
    val clipboard = LocalClipboardManager.current
    val run: (String, String) -> Unit = { mode, language ->
        if (input.editing != null || input.formats.isNotEmpty() || input.emoji.isNotEmpty()) {
            writing = TGAIOptions(proofread = mode == "proofread", emojify = mode == "emojify",
                language = if (mode == "translate") language else "")
        } else if (!busy) {
            busy = true
            languages = false
            scope.launch {
                try {
                    answer = model.composeAI(input, mode, language)
                    if (answer == null) problem = store.t("No disponible")
                } catch (error: Exception) {
                    if (error is kotlinx.coroutines.CancellationException) throw error
                    problem = (error as? TGClientError.Core)?.message ?: store.t("No disponible")
                } finally {
                    busy = false
                }
            }
        }
    }
    val title = if (languages) store.t("Translation") else store.t("Telegram AI")
    val result = answer
    if (result == null && !busy && problem == null) {
        val choices = if (languages) model.translationLanguages.map { (code, name) ->
            name to { run("translate", code) }
        } else listOf(store.t("Proofread") to { run("proofread", model.interfaceLanguage) },
            store.t("Add emojis") to { run("emojify", model.interfaceLanguage) },
            store.t("Translation") to {
                val target = model.translationTarget
                if (target == null) languages = true else run("translate", target)
            })
            .plus(listOf(store.t("Writing style") to { writing = TGAIOptions() }))
        TGToolChoices(store, sheet, modern, title, choices, close, close)
        return
    }
    val body: @Composable ColumnScope.() -> Unit = {
        Column(Modifier.weight(1f, fill = false).tgSheetCap(0.65f).verticalScroll(rememberScrollState())
            .padding(horizontal = if (modern) 24.dp else 16.dp, vertical = 16.dp)) {
            if (result != null) {
                TGRichText(theme, result.text, result.formats, theme.style(TGTextStyle.BODY))
            } else {
                Text(problem ?: store.t("Cargando..."), style = theme.style(TGTextStyle.BODY))
            }
        }
        if (result != null) {
            val apply = { model.applyComposeAI(input, result); close() }
            val copy = {
                if (model.composeCurrent(input)) {
                    clipboard.setText(AnnotatedString(result.text))
                    store.showToast(store.t("Copiado."))
                }
            }
            if (modern) {
                // The same rows as the sheet's choices (TGToolChoices), in the theme's font.
                Column(Modifier.padding(horizontal = 16.dp).padding(bottom = 24.dp)) {
                    listOf(store.t("Use in draft") to apply, store.t("Copy") to copy).forEach { (text, action) ->
                        Text(text, style = theme.style(TGTextStyle.BODY), modifier = Modifier.fillMaxWidth()
                            .clip(RoundedCornerShape(12.dp)).clickable(role = Role.Button, onClick = action)
                            .padding(horizontal = 8.dp, vertical = 13.dp))
                    }
                }
            } else {
                TGSheetItem(store.t("Use in draft"), onClick = apply)
                TGSheetItem(store.t("Copy"), onClick = copy)
            }
        }
        if (!modern) TGSheetItem(store.t("Cancelar"), onClick = close)
    }
    if (modern) TGToolModernSheet(sheet, title, store.t("Cancelar"), close, close, content = body)
    else TGSheet(close, sheet, title, content = body)
}

/** The day of [calendar] (its own time zone) at midnight in UTC, as the date picker counts days. */
private fun utcDay(calendar: Calendar): Long = Calendar.getInstance(TimeZone.getTimeZone("UTC")).run {
    clear()
    set(calendar.get(Calendar.YEAR), calendar.get(Calendar.MONTH), calendar.get(Calendar.DAY_OF_MONTH))
    timeInMillis
}


/**
 * «Schedule message» (app.js scheduleSheet): a day and a time, an hour from now to begin with. «Clásico»
 * steps them with ‹ › (no keyboard); «Moderno» has the system's calendar and clock.
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun TGScheduleSheet(
    /** 5.1: [send] answers whether the sheet is done: it then slides away before [onGone]. Before, the callers
     *  dropped the sheet at once and it vanished in one frame instead of going down. */
    store: TGStore, modern: Boolean, send: suspend (String) -> Boolean, onGone: () -> Unit,
    /** 4.3: editing a message for later: its title, its time (epoch seconds), the button, the words above. */
    title: String = store.t("Schedule message"), initial: Long? = null, action: String = store.t("Enviar"),
    allowed: Boolean = true, header: (@Composable ColumnScope.() -> Unit)? = null,
) {
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    val shell by store.state.collectAsState()
    val sheet = rememberModalBottomSheetState(skipPartiallyExpanded = true)
    val leave: () -> Unit = { scope.launch { sheet.hide() }.invokeOnCompletion { onGone() } }
    val start = remember {
        Calendar.getInstance().apply { if (initial != null) timeInMillis = initial * 1000 else add(Calendar.HOUR_OF_DAY, 1) }
    }
    val today = remember { utcDay(Calendar.getInstance()) }
    val locale = TGJoined.locale(shell.language)
    // «Clásico»: days from today, the hour and the minute.
    var day by remember { mutableIntStateOf(((utcDay(start) - today) / 86_400_000L).toInt()) }
    var hour by remember { mutableIntStateOf(start.get(Calendar.HOUR_OF_DAY)) }
    var minute by remember { mutableIntStateOf(start.get(Calendar.MINUTE)) }
    // «Moderno»: the system's pickers.
    val year = remember { Calendar.getInstance().get(Calendar.YEAR) }
    val dates = rememberDatePickerState(
        initialSelectedDateMillis = utcDay(start),
        yearRange = year..year + 1,
        selectableDates = object : SelectableDates {
            override fun isSelectableDate(utcTimeMillis: Long) = utcTimeMillis >= today
            override fun isSelectableYear(year: Int) = year >= Calendar.getInstance().get(Calendar.YEAR)
        },
    )
    val context = LocalContext.current
    val time = rememberTimePickerState(start.get(Calendar.HOUR_OF_DAY), start.get(Calendar.MINUTE),
        android.text.format.DateFormat.is24HourFormat(context))
    val chosen: Date? = if (!modern) {
        Calendar.getInstance().apply {
            add(Calendar.DAY_OF_YEAR, day)
            set(Calendar.HOUR_OF_DAY, hour)
            set(Calendar.MINUTE, minute)
            set(Calendar.SECOND, 0)
            set(Calendar.MILLISECOND, 0)
        }.time
    } else dates.selectedDateMillis?.let { utc ->
        // The day chosen (in UTC) at the time chosen, here.
        val picked = Calendar.getInstance(TimeZone.getTimeZone("UTC")).apply { timeInMillis = utc }
        Calendar.getInstance().apply {
            clear()
            set(picked.get(Calendar.YEAR), picked.get(Calendar.MONTH), picked.get(Calendar.DAY_OF_MONTH), time.hour, time.minute)
        }.time
    }
    val ready = allowed && chosen != null && chosen.time > System.currentTimeMillis() + 60_000
    var sending by remember { mutableStateOf(false) }
    val go: () -> Unit = {
        if (ready && !sending) {
            val stamp = tgScheduleStamp(chosen!!)
            sending = true
            scope.launch {
                try {
                    if (send(stamp)) {
                        sheet.hide()
                        onGone()
                    }
                } finally { sending = false }
            }
        }
    }
    if (!modern) {
        val dayLabel = remember(day, locale) {
            SimpleDateFormat("EEE d MMM yyyy", locale).format(Calendar.getInstance().apply { add(Calendar.DAY_OF_YEAR, day) }.time)
        }
        val two: (Int) -> String = { "%02d".format(it) }
        TGSheet(onGone, sheet, title) {
            header?.let { Column(Modifier.fillMaxWidth().padding(horizontal = theme.emDp(0.4f)), content = it) }
            Column(Modifier.fillMaxWidth().padding(vertical = theme.emDp(0.4f)), horizontalAlignment = Alignment.CenterHorizontally,
                verticalArrangement = Arrangement.spacedBy(theme.emDp(0.4f))) {
                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.5f))) {
                    TGSymbolButton("‹", "$dayLabel −1", { day -= 1 }, enabled = day > 0)
                    Text(dayLabel, style = theme.small(1f, theme.strong, bold = true), modifier = Modifier.widthIn(min = theme.emDp(9f)),
                        textAlign = TextAlign.Center)
                    TGSymbolButton("›", "$dayLabel +1", { day += 1 }, enabled = day < 365)
                }
                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.3f))) {
                    TGSymbolButton("‹", two(hour) + " −1", { hour = (hour + 23) % 24 })
                    Text(two(hour), style = theme.small(1.3f, theme.strong, bold = true))
                    TGSymbolButton("›", two(hour) + " +1", { hour = (hour + 1) % 24 })
                    Text(":", style = theme.small(1.3f, theme.muted))
                    // Minutes in steps of five (the first step lands on one).
                    TGSymbolButton("‹", ":" + two(minute) + " −5", { minute = if (minute % 5 != 0) minute / 5 * 5 else (minute + 55) % 60 })
                    Text(two(minute), style = theme.small(1.3f, theme.strong, bold = true))
                    TGSymbolButton("›", ":" + two(minute) + " +5", { minute = (minute / 5 * 5 + 5) % 60 })
                }
            }
            TGSheetItem(action + (chosen?.let { " · " + DateFormat.getDateTimeInstance(DateFormat.SHORT, DateFormat.SHORT, locale).format(it) }
                ?: "")) { go() }
            TGSheetItem(store.t("Cancelar"), onClick = leave)
        }
    } else {
        // The pickers in the app's language, not the device's.
        val configuration = LocalConfiguration.current
        val localized = remember(configuration, locale) { Configuration(configuration).apply { setLocale(locale) } }
        TGModernMaterial {
            ModalBottomSheet(onDismissRequest = onGone, sheetState = sheet, containerColor = theme.fill(theme.panel),
                shape = theme.modernSheetShape, dragHandle = { BottomSheetDefaults.DragHandle(color = theme.muted) }) {
                TGSheetRoom(56.dp) {
                    Row(Modifier.fillMaxWidth().padding(horizontal = 8.dp), verticalAlignment = Alignment.CenterVertically) {
                        TextButton(leave) { Text(store.t("Cancelar"), style = theme.style(TGTextStyle.BODY, color = theme.controlStrong, brush = theme.controlStrongBrush)) }
                        Text(title, style = theme.style(TGTextStyle.HEADLINE, bold = true, color = theme.title, brush = theme.titleBrush),
                            maxLines = tgReadableLines(), textAlign = theme.presentation.sheetAlign.orCentered, modifier = Modifier.tgHeading().weight(1f))
                        Spacer(Modifier.width(72.dp))
                    }
                    Column(Modifier.weight(1f, fill = false).verticalScroll(rememberScrollState()),
                        horizontalAlignment = Alignment.CenterHorizontally) {
                        header?.let { Column(Modifier.fillMaxWidth().padding(horizontal = 20.dp, vertical = 8.dp), content = it) }
                        CompositionLocalProvider(LocalConfiguration provides localized) {
                            DatePicker(dates, title = null, headline = null, showModeToggle = false,
                                colors = DatePickerDefaults.colors(containerColor = Color.Transparent))
                            TimePicker(time, Modifier.padding(top = 4.dp), colors = TimePickerDefaults.colors(
                                clockDialColor = theme.background, selectorColor = theme.strong, containerColor = theme.panel,
                                clockDialSelectedContentColor = theme.background, clockDialUnselectedContentColor = theme.text,
                                periodSelectorBorderColor = theme.line, periodSelectorSelectedContainerColor = theme.strong.copy(alpha = 0.2f),
                                periodSelectorUnselectedContainerColor = Color.Transparent, periodSelectorSelectedContentColor = theme.strong,
                                periodSelectorUnselectedContentColor = theme.text, timeSelectorSelectedContainerColor = theme.strong.copy(alpha = 0.2f),
                                timeSelectorUnselectedContainerColor = theme.background, timeSelectorSelectedContentColor = theme.strong,
                                timeSelectorUnselectedContentColor = theme.text))
                        }
                    }
                    TGModernPrimaryButton(go, Modifier.fillMaxWidth().padding(horizontal = 20.dp, vertical = 12.dp).heightIn(min = 48.dp),
                        enabled = ready) {
                        Text(action, style = theme.style(TGTextStyle.HEADLINE, color = theme.accentInk))
                    }
                }
            }
        }
    }
}

/** 4.3: whether a message for later's words can change: a text, or a caption (not a sticker's nor a poll's). */
internal fun tgScheduledWordsEditable(message: TGMessage): Boolean = message.words != null

/**
 * «Scheduled messages» (app.js scheduledList): the chat's messages for later, soonest first; each one can
 * go now or be deleted. With none, «No scheduled messages.» and nothing rises.
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
internal fun TGScheduledSheet(store: TGStore, modern: Boolean, onGone: () -> Unit) {
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    val shell by store.state.collectAsState()
    val origin = remember { store.conversation.state.value }
    val saved = origin.peer?.let { store.chats.state.value.chat(it)?.isSelf } == true
    val title = store.t(if (saved) "Reminders" else "Scheduled messages")
    var items by remember { mutableStateOf<List<TGMessage>?>(null) }
    var chosen by remember { mutableStateOf<TGMessage?>(null) }
    var deleting by remember { mutableStateOf<TGMessage?>(null) }
    // 4.3: the message for later whose time changes («Schedule message»); its words change in the composer.
    var rescheduling by remember { mutableStateOf<TGMessage?>(null) }
    val sheet = rememberModalBottomSheetState(skipPartiallyExpanded = !modern)
    val leave: () -> Unit = { scope.launch { sheet.hide() }.invokeOnCompletion { onGone() } }
    LaunchedEffect(Unit) {
        val list = store.conversation.scheduledMessages()
        when {
            list == null -> onGone()
            list.isEmpty() && !saved -> {
                store.showToast(store.t("No scheduled messages."))
                onGone()
            }
            else -> items = list
        }
    }
    val format = remember(shell.language) { DateFormat.getDateTimeInstance(DateFormat.SHORT, DateFormat.SHORT, TGJoined.locale(shell.language)) }
    val whenSent: (TGMessage) -> String = { message ->
        val date = if (message.whenOnline) store.t("Send when online") else message.scheduled?.let { format.format(Date(it * 1000)) }.orEmpty()
        if (saved || message.sender.isBlank()) date else date + " · " + message.sender
    }
    // 5.1: the messages on their way: a second tap on «Send now» or «Delete» asked again and showed an error.
    var acting by remember { mutableStateOf(emptySet<Long>()) }
    val act: (TGMessage, Boolean) -> Unit = act@{ message, now ->
        chosen = null
        deleting = null
        if (message.id in acting) return@act
        acting = acting + message.id
        scope.launch {
            try {
                store.conversation.scheduledAction(message.id, now)?.let { left ->
                    items = left
                    if (left.isEmpty() && !saved) leave()
                }
            } finally { acting = acting - message.id }
        }
    }
    // A message for later is written again in the composer, as a new one (Telegram's); one without words (a
    // sticker, a poll) only changes its time.
    val edit: (TGMessage) -> Unit = { message ->
        chosen = null
        if (tgScheduledWordsEditable(message)) {
            store.conversation.startEditingScheduled(message)
            leave()
        } else rescheduling = message
    }
    val reschedule: (TGMessage) -> Unit = { message ->
        chosen = null
        rescheduling = message
    }
    rescheduling?.let { message ->
        // One that waits for the other person starts an hour from now; a time already past, a little ahead.
        val start = if (message.whenOnline) null else message.scheduled?.coerceAtLeast(System.currentTimeMillis() / 1000 + 120)
        TGScheduleSheet(store, modern, send = { stamp ->
            // A failed change keeps the sheet up to try again; a done one lets it slide away.
            store.conversation.scheduledEdit(message.id, null, stamp)?.let { left ->
                items = left
                true
            } ?: false
        }, onGone = { rescheduling = null }, initial = start, action = store.t("Guardar"))
    }
    // Nothing shows until the list has come (an empty one only says so).
    val list = items ?: return
    if (!modern) {
        val picked = chosen
        TGSheet(onGone, sheet, picked?.let(whenSent) ?: title) {
            if (picked != null) {
                TGInlineLabel(store, picked.quote().take(200), picked.emoji, style = theme.small(0.9f, theme.muted),
                    modifier = Modifier.padding(horizontal = theme.emDp(0.6f)).padding(bottom = theme.emDp(0.4f)))
                if (tgScheduledWordsEditable(picked)) TGSheetItem(store.t("Editar")) { edit(picked) }
                TGSheetItem(store.t("Schedule message")) { reschedule(picked) }
                TGSheetItem(store.t("Send now")) { act(picked, true) }
                TGSheetItem(store.t("Delete"), danger = true) { deleting = picked }
                TGSheetItem(store.t("Volver")) { chosen = null }
            } else {
                if (saved) TGReminderInput(store, origin) { items = it }
                Column(Modifier.heightIn(max = 380.dp).verticalScroll(rememberScrollState())) {
                    list.forEach { message -> TGSheetItem(whenSent(message) + " · " + message.quote().take(70), store = store, emoji = message.emoji) { chosen = message } }
                }
                TGSheetItem(store.t("Cancelar"), onClick = leave)
            }
        }
        deleting?.let { message ->
            TGChoices(store.t("Delete") + "?", { deleting = null }, listOf(
                TGChoice(store.t("Delete"), danger = true) { act(message, false) },
                TGChoice(store.t("Cancelar")) {},
            ), note = message.quote().take(90))
        }
    } else {
        TGModernMaterial {
            ModalBottomSheet(onDismissRequest = onGone, sheetState = sheet, containerColor = theme.fill(theme.panel),
                shape = theme.modernSheetShape, dragHandle = { BottomSheetDefaults.DragHandle(color = theme.muted) }) {
                Row(Modifier.fillMaxWidth().padding(start = 20.dp, end = 8.dp), verticalAlignment = Alignment.CenterVertically) {
                    Text(title, style = theme.style(TGTextStyle.TITLE3, bold = true, color = theme.title, brush = theme.titleBrush),
                        modifier = Modifier.tgHeading().weight(1f))
                    TextButton(leave) { Text(store.t("Cerrar"), style = theme.style(TGTextStyle.BODY, color = theme.controlStrong, brush = theme.controlStrongBrush)) }
                }
                if (saved) TGReminderInput(store, origin) { items = it }
                Column(Modifier.verticalScroll(rememberScrollState()).padding(bottom = 24.dp)) {
                    list.forEach { message ->
                        // 4.3: a tap edits it in the composer, as in Telegram; the clock changes when it goes.
                        Row(Modifier.fillMaxWidth().heightIn(min = 60.dp)
                            .clickable(role = Role.Button, onClickLabel = store.t("Editar")) { edit(message) }
                            .padding(start = 20.dp, end = 8.dp, top = 6.dp, bottom = 6.dp),
                            verticalAlignment = Alignment.CenterVertically) {
                            Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(3.dp)) {
                                TGInlineLabel(store, message.quote(), message.emoji, style = theme.style(TGTextStyle.BODY), maxLines = 2, overflow = TextOverflow.Ellipsis)
                                Row(verticalAlignment = Alignment.CenterVertically) {
                                    Icon(TGModernIcons.Clock, null, tint = theme.secondary, modifier = Modifier.size(14.dp))
                                    Spacer(Modifier.width(4.dp))
                                    Text(whenSent(message), style = theme.style(TGTextStyle.FOOTNOTE, color = theme.secondary, brush = theme.secondaryBrush),
                                        maxLines = 3, overflow = TextOverflow.Ellipsis)
                                }
                            }
                            IconButton({ reschedule(message) }) {
                                Icon(TGModernIcons.Calendar, store.t("Schedule message"), tint = theme.controlStrong)
                            }
                            IconButton({ act(message, true) }) {
                                Icon(Icons.AutoMirrored.Filled.Send, store.t("Send now"), tint = theme.controlStrong)
                            }
                            IconButton({ deleting = message }) {
                                Icon(Icons.Filled.Delete, store.t("Delete"), tint = theme.danger)
                            }
                        }
                    }
                }
            }
            deleting?.let { message ->
                AlertDialog(onDismissRequest = { deleting = null }, containerColor = theme.fill(theme.panel),
                    title = { Text(store.t("Delete") + "?", style = theme.style(TGTextStyle.BODY, bold = true, color = theme.title, brush = theme.titleBrush)) },
                    text = { TGInlineLabel(store, message.quote().take(120), message.emoji, style = theme.style(TGTextStyle.BODY)) },
                    confirmButton = { TextButton({ act(message, false) }) { Text(store.t("Delete"), color = theme.danger) } },
                    dismissButton = { TextButton({ deleting = null }) { Text(store.t("Cancelar"), color = theme.muted) } })
            }
        }
    }
}

// ---- a poll in a message

/** A shuffled poll's order, its own for this run of the app (as iOS's Hasher). */
private val shuffleSeed = java.util.Random().nextInt()

/**
 * A poll as app.js pollNode draws it: the question, its picture, the answers (a tap votes; with several
 * answers they are marked and «Vote» sends them), the shares once it may show them, «Quiz · 12» or
 * «Poll · 12», and «Retract vote», the explanation, «Add answer» and «Close poll» when they apply.
 */
@OptIn(ExperimentalLayoutApi::class, ExperimentalFoundationApi::class)
@Composable
internal fun TGPollBox(store: TGStore, peer: Long, message: TGMessage, poll: TGPoll, modern: Boolean, ink: Color? = null,
                       quiet: Color? = null) {
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    val haptic = LocalHapticFeedback.current
    var picked by remember(message.id) { mutableStateOf(emptySet<String>()) }
    var adding by remember { mutableStateOf(false) }
    var closing by remember { mutableStateOf(false) }
    // 5.1: a vote on its way: a quick second tap voted twice (or for two answers of a one-answer poll).
    var voting by remember(message.id) { mutableStateOf(false) }
    val voteFor: (List<String>, () -> Unit) -> Unit = { options, after ->
        if (!voting) {
            voting = true
            scope.launch {
                try { if (store.conversation.vote(message.id, options)) after() } finally { voting = false }
            }
        }
    }
    val text = ink ?: theme.text
    val muted = quiet ?: theme.muted
    val answers = remember(poll, message.id) {
        if (!poll.shuffle) poll.answers else poll.answers.sortedBy { java.util.Objects.hash(shuffleSeed, message.id, it.option) }
    }
    Column(
        (if (modern) Modifier.padding(vertical = 4.dp).widthIn(min = 220.dp)
        // app.css .poll: a box in the line colour in «Clásico».
        else Modifier.padding(vertical = theme.emDp(0.2f)).border(1.dp, theme.line).padding(theme.emDp(0.4f))),
        verticalArrangement = Arrangement.spacedBy(if (modern) 8.dp else theme.emDp(0.3f)),
    ) {
        if (modern) Text(poll.question, style = theme.style(TGTextStyle.HEADLINE, bold = true, color = text), modifier = Modifier.tgHeading())
        else Text((if (poll.quiz) "? " else "≡ ") + poll.question, style = theme.small(1f, ink ?: theme.strong, bold = true))
        TGPollAttachment(store, peer, message, poll.attachedMedia, "attached", modern, muted)
        answers.forEach { answer ->
            val share = poll.share(answer)
            val marked = answer.chosen || answer.option in picked
            val tap: () -> Unit = {
                if (poll.multiple) {
                    picked = if (answer.option in picked) picked - answer.option else picked + answer.option
                    haptic.performHapticFeedback(HapticFeedbackType.TextHandleMove)
                } else voteFor(listOf(answer.option)) {}
            }
            // Once voted or closed the answers stay readable, only no longer buttons (a hold opens the message's menu).
            val press = if (poll.settled) Modifier else Modifier.clickable(role = if (poll.multiple) Role.Checkbox else Role.RadioButton, onClick = tap)
            val described = Modifier.semantics {
                selected = marked
                if (poll.showsResults) stateDescription = "$share%"
            }
            if (modern) {
                Column(Modifier.fillMaxWidth().clip(RoundedCornerShape(10.dp))
                    .background(text.copy(alpha = if (answer.option in picked) 0.14f else 0.06f))
                    .then(press).then(described).padding(horizontal = 10.dp, vertical = 7.dp),
                    verticalArrangement = Arrangement.spacedBy(4.dp)) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        if (answer.correct) {
                            Icon(Icons.Filled.CheckCircle, null, tint = theme.strong, modifier = Modifier.size(20.dp))
                        } else {
                            val shape = if (poll.multiple) RoundedCornerShape(5.dp) else CircleShape
                            Box(Modifier.size(18.dp).border(2.dp, if (marked) text else muted, shape), contentAlignment = Alignment.Center) {
                                if (marked) Box(Modifier.size(9.dp).clip(shape).background(text))
                            }
                        }
                        Spacer(Modifier.width(8.dp))
                        Text(answer.text, style = theme.style(TGTextStyle.BODY, color = text), modifier = Modifier.weight(1f))
                        if (poll.showsResults) Text("$share%", style = theme.style(TGTextStyle.FOOTNOTE, bold = true, color = text))
                    }
                    if (poll.showsResults) {
                        Box(Modifier.fillMaxWidth().height(4.dp).clip(CircleShape).background(muted.copy(alpha = 0.2f))) {
                            Box(Modifier.fillMaxWidth((share / 100f).coerceIn(0f, 1f)).height(4.dp).clip(CircleShape)
                                .background(if (answer.correct) theme.strong else text.copy(alpha = 0.75f)))
                        }
                    }
                }
            } else {
                Row(Modifier.fillMaxWidth()
                    // app.css .poll .answer .fill: the share in the selection colour.
                    .drawBehind { if (poll.showsResults) drawRect(theme.selected, size = Size(size.width * (share / 100f).coerceIn(0f, 1f), size.height)) }
                    .border(1.dp, when {
                        answer.correct || answer.option in picked -> theme.strong
                        answer.chosen -> text
                        else -> theme.line
                    })
                    .then(press).then(described)
                    .padding(horizontal = theme.emDp(0.4f), vertical = theme.emDp(0.3f)),
                    verticalAlignment = Alignment.CenterVertically) {
                    Text((if (marked) "[x] " else "[ ] ") + answer.text, style = theme.small(0.95f, text), modifier = Modifier.weight(1f))
                    if (poll.showsResults) Text("$share%", style = theme.small(0.85f, muted))
                }
            }
        }
        Text(store.t(if (poll.quiz) "Quiz" else "Poll") + (if (poll.hiddenResults && !poll.closed) "" else " · ${poll.total}"),
            style = if (modern) theme.style(TGTextStyle.CAPTION, color = muted) else theme.small(0.8f, muted))
        // «Vote» (several answers), «Retract vote», «Add answer» and «Close poll», as they apply.
        val vote = !poll.settled && poll.multiple
        val retract = poll.voted && !poll.closed && poll.revoting
        val add = !poll.closed && poll.openAnswers
        val close = !poll.closed && (message.out || poll.creator)
        if (vote || retract || add || close) {
            FlowRow(horizontalArrangement = Arrangement.spacedBy(if (modern) 8.dp else theme.emDp(0.3f)),
                verticalArrangement = Arrangement.spacedBy(if (modern) 6.dp else theme.emDp(0.2f))) {
                if (vote) TGComposeButton(store.t("Vote"), modern, {
                    val options = poll.answers.map { it.option }.filter { it in picked }
                    if (options.isNotEmpty()) voteFor(options) { picked = emptySet() }
                }, primary = true, enabled = picked.isNotEmpty() && !voting, ink = ink)
                if (retract) TGComposeButton(store.t("Retract vote"), modern, {
                    voteFor(emptyList()) {}
                }, enabled = !voting, ink = ink)
                if (add) TGComposeButton(store.t("Add answer"), modern, { adding = true }, ink = ink)
                if (close) TGComposeButton(store.t("Close poll"), modern, { closing = true }, danger = true, ink = ink)
            }
        }
        if ((poll.settled || poll.creator) && poll.solution.isNotEmpty()) {
            Text(poll.solution, style = if (modern) theme.style(TGTextStyle.FOOTNOTE, color = text) else theme.small(0.88f, text))
        }
        if (poll.settled || poll.creator) TGPollAttachment(store, peer, message, poll.solutionMedia, "solution", modern, muted)
    }
    if (adding) {
        var answer by remember { mutableStateOf("") }
        TGComposeForm(store, store.t("Add answer"), store.t("Add answer"), modern, answer.isNotBlank(),
            { store.conversation.addPollAnswer(message.id, answer.trim()) }, { adding = false }) {
            TGComposeField(store.t("Answer"), answer, { answer = it }, modern)
        }
    }
    if (closing) {
        val shut: () -> Unit = { scope.launch { store.conversation.closePoll(message.id) } }
        if (!modern) {
            TGChoices(store.t("Close poll") + "?", { closing = false }, listOf(
                TGChoice(store.t("Close poll"), danger = true, action = shut),
                TGChoice(store.t("Cancelar")) {},
            ))
        } else TGModernMaterial {
            AlertDialog(onDismissRequest = { closing = false }, containerColor = theme.fill(theme.panel),
                title = { Text(store.t("Close poll") + "?", style = theme.style(TGTextStyle.BODY, bold = true, color = theme.title, brush = theme.titleBrush)) },
                confirmButton = { TextButton({ closing = false; shut() }) { Text(store.t("Close poll"), color = theme.danger) } },
                dismissButton = { TextButton({ closing = false }) { Text(store.t("Cancelar"), color = theme.muted) } })
        }
    }
}

/** A picture that goes with a poll's question or explanation (/media?…&poll=attached|solution). */
@Composable
private fun TGPollAttachment(store: TGStore, peer: Long, message: TGMessage, kind: String?, part: String, modern: Boolean, muted: Color) {
    val theme = LocalTGTheme.current
    if (kind == null) return
    // 5.1: only the setting it uses, and only when there is an attachment: every poll on screen was composed
    // again on any change of the whole state (a toast, a setting).
    val inlineMedia by remember(store) { store.state.map { it.inlineMedia }.distinctUntilChanged() }
        .collectAsState(store.state.value.inlineMedia)
    if (kind == "photo" && inlineMedia) {
        val url = store.client.resource("/media", mapOf("peer" to peer.toString(), "id" to message.id.toString(), "thumb" to "1", "poll" to part))
        val decodeSide = tgPreviewSide(if (modern) 260.dp else theme.emDp(18f))
        val picture by produceState(mediaCache.get(url), url) {
            if (value == null) value = fetchImage(url, decodeSide, fit = true)?.also { mediaCache.keep(url, it) }
        }
        val shape = RoundedCornerShape(if (modern) 10.dp else 0.dp)
        // 5.1: the box takes its final size at once (it grew from 60 dp to 200 dp when the picture came, moving the
        // chat); the picture fits inside it.
        Box(Modifier.widthIn(max = if (modern) 260.dp else theme.emDp(18f)).fillMaxWidth().aspectRatio(4f / 3f)
            .clip(shape).background(muted.copy(alpha = 0.15f)).semantics { contentDescription = store.t("Attachment") }) {
            picture?.let { Image(it, null, contentScale = ContentScale.Fit, modifier = Modifier.matchParentSize()) }
        }
    } else {
        Text((if (kind == "video") "▶ " else "▣ ") + store.t("Attachment"),
            style = if (modern) theme.style(TGTextStyle.FOOTNOTE, color = muted) else theme.small(0.85f, muted))
    }
}

// ---- an article

/** «📰 Read article» under an article's preview (app.js: the comments-button style). */
@Composable
internal fun TGArticleButton(store: TGStore, message: TGMessage, modern: Boolean, ink: Color? = null) {
    val theme = LocalTGTheme.current
    if (modern) {
        Row(Modifier.clip(RoundedCornerShape(8.dp)).clickable(role = Role.Button) { store.conversation.read(message) }
            .padding(vertical = 4.dp), verticalAlignment = Alignment.CenterVertically) {
            Icon(TGModernIcons.Article, null, tint = ink ?: theme.strong, modifier = Modifier.size(18.dp))
            Spacer(Modifier.width(6.dp))
            Text(store.t("Read article"), style = theme.style(TGTextStyle.SUBHEADLINE, bold = true, color = ink ?: theme.strong))
        }
    } else {
        Text("📰 " + store.t("Read article"), style = theme.small(0.9f, ink ?: theme.control),
            modifier = Modifier.clickable(role = Role.Button) { store.conversation.read(message) }.padding(vertical = theme.emDp(0.2f)))
    }
}

/** An article whole (app.js articleView): its photos one by one, its text, «Copy». */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
internal fun TGArticleSheet(store: TGStore, peer: Long, message: TGMessage, modern: Boolean, onGone: () -> Unit) {
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    val clipboard = LocalClipboardManager.current
    val sheet = rememberModalBottomSheetState(skipPartiallyExpanded = true)
    val leave: () -> Unit = { scope.launch { sheet.hide() }.invokeOnCompletion { onGone() } }
    var text by remember(message.id) { mutableStateOf<String?>(null) }
    var photos by remember(message.id) { mutableIntStateOf(0) }
    LaunchedEffect(message.id) {
        val article = store.conversation.article(message.id)
        if (article == null) onGone()
        else {
            photos = article.second
            text = article.first
        }
    }
    val copy: () -> Unit = {
        clipboard.setText(AnnotatedString(text.orEmpty()))
        store.showToast(store.t("Copiado."))
    }
    TGSheetSettle(sheet, (text != null) to photos)
    val pager = rememberPagerState { photos }
    val carousel: @Composable () -> Unit = {
        if (photos > 0) {
            Column(Modifier.fillMaxWidth(), horizontalAlignment = Alignment.CenterHorizontally,
                verticalArrangement = Arrangement.spacedBy(if (modern) 8.dp else theme.emDp(0.3f))) {
                HorizontalPager(pager, Modifier.fillMaxWidth().height(220.dp)) { place ->
                    val url = store.client.resource("/media", mapOf("peer" to peer.toString(), "id" to message.id.toString(),
                        "thumb" to "1", "photo" to place.toString()))
                    val picture by produceState(mediaCache.get(url), url) {
                        if (value == null) value = fetchImage(url)?.also { mediaCache.put(url, it) }
                    }
                    Box(Modifier.fillMaxWidth().height(220.dp).semantics { contentDescription = store.t("Foto") + " ${place + 1}/$photos" },
                        contentAlignment = Alignment.Center) {
                        picture?.let { Image(it, null, contentScale = ContentScale.Fit, modifier = Modifier.matchParentSize()) } ?: TGSpinner()
                    }
                }
                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.6f))) {
                    val page = pager.currentPage
                    TGSymbolButton("‹", store.t("Previous page"), { scope.launch { pager.animateScrollToPage(page - 1) } }, enabled = page > 0)
                    Text("${page + 1}/$photos", style = if (modern) theme.style(TGTextStyle.FOOTNOTE, color = theme.secondary, brush = theme.secondaryBrush)
                        else theme.small(0.85f, theme.muted))
                    TGSymbolButton("›", store.t("Next page"), { scope.launch { pager.animateScrollToPage(page + 1) } }, enabled = page < photos - 1)
                }
            }
        }
    }
    val reading: @Composable () -> Unit = {
        val body = text
        if (body == null) Box(Modifier.fillMaxWidth().padding(16.dp), contentAlignment = Alignment.Center) { TGSpinner() }
        else SelectionContainer { Text(body, style = if (modern) theme.style(TGTextStyle.BODY) else theme.small(1f, theme.text, brush = theme.textBrush)) }
    }
    if (!modern) {
        TGSheet(onGone, sheet, store.t("Article")) {
            Column(Modifier.weight(1f, fill = false).verticalScroll(rememberScrollState()).padding(horizontal = theme.emDp(0.4f)),
                verticalArrangement = Arrangement.spacedBy(theme.emDp(0.6f))) {
                carousel()
                reading()
            }
            Row(Modifier.fillMaxWidth().padding(top = theme.emDp(0.4f)),
                horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.4f), Alignment.CenterHorizontally)) {
                TGButton(store.t("Copy"), copy, enabled = text != null)
                TGButton(store.t("Cancelar"), leave)
            }
        }
    } else {
        TGModernMaterial {
            ModalBottomSheet(onDismissRequest = onGone, sheetState = sheet, containerColor = theme.fill(theme.panel),
                shape = theme.modernSheetShape, dragHandle = { BottomSheetDefaults.DragHandle(color = theme.muted) }) {
                Row(Modifier.fillMaxWidth().padding(horizontal = 8.dp), verticalAlignment = Alignment.CenterVertically) {
                    TextButton(leave) { Text(store.t("Cerrar"), style = theme.style(TGTextStyle.BODY, color = theme.controlStrong, brush = theme.controlStrongBrush)) }
                    Text(store.t("Article"), style = theme.style(TGTextStyle.HEADLINE, bold = true, color = theme.title, brush = theme.titleBrush),
                        textAlign = theme.presentation.sheetAlign.orCentered, modifier = Modifier.tgHeading().weight(1f))
                    IconButton(copy, enabled = text != null) {
                        Icon(TGModernIcons.Copy, store.t("Copy"), tint = theme.controlStrong)
                    }
                }
                Column(Modifier.weight(1f, fill = false).verticalScroll(rememberScrollState()).padding(horizontal = 20.dp)
                    .padding(bottom = 24.dp), verticalArrangement = Arrangement.spacedBy(14.dp)) {
                    carousel()
                    reading()
                }
            }
        }
    }
}
