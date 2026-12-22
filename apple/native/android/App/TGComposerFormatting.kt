// Shared by Classic and Modern. Keep Android's native selection menu, clipboard and text handles.
package org.tgas.nativeui

import androidx.compose.foundation.gestures.awaitEachGesture
import androidx.compose.foundation.gestures.awaitFirstDown
import androidx.compose.foundation.text.contextmenu.builder.item
import androidx.compose.foundation.text.contextmenu.modifier.appendTextContextMenuComponents
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.focus.onFocusChanged
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.input.pointer.PointerEventPass
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.text.TextRange
import androidx.compose.ui.text.input.TextFieldValue
import kotlinx.coroutines.delay

internal class TGComposerFormatting(
    val modifier: Modifier,
    val focused: Boolean,
    val visible: Boolean,
    val apply: (String) -> Unit,
)

private object TGFormatKey

/** Observe the final pass without consuming down/up or taking gestures from the text field. */
private fun Modifier.tgTripleTap(chooseAll: () -> Unit): Modifier = pointerInput(Unit) {
    var count = 0
    var last = 0L
    var at = Offset.Zero
    awaitEachGesture {
        val down = awaitFirstDown(requireUnconsumed = false, pass = PointerEventPass.Initial)
        var up = down
        var valid = true
        do {
            val event = awaitPointerEvent(PointerEventPass.Final)
            val change = event.changes.singleOrNull { it.id == down.id }
            if (change == null || event.changes.size > 1 || (change.position - down.position).getDistance() > viewConfiguration.touchSlop) {
                valid = false
                break
            }
            up = change
        } while (up.pressed)
        if (!valid || up.uptimeMillis - down.uptimeMillis >= viewConfiguration.longPressTimeoutMillis) {
            count = 0
            return@awaitEachGesture
        }
        val close = down.uptimeMillis - last <= viewConfiguration.doubleTapTimeoutMillis &&
            (down.position - at).getDistance() <= viewConfiguration.touchSlop * 2
        count = if (close) count + 1 else 1
        last = up.uptimeMillis
        at = down.position
        if (count == 3) {
            count = 0
            chooseAll()
        }
    }
}

private val exclusiveFormats = setOf("code", "pre", "date")
private val quoteFormats = setOf("quote", "collapsed_quote")

private fun TGConversationState.conflict(style: String, start: Int, end: Int): Boolean {
    if (style in exclusiveFormats && composerEmoji.any { start < it.at + it.alt.length && end > it.at }) return true
    return composerFormats.any { span ->
        if (span.start >= end || span.end <= start) false
        else if (start == span.start && end == span.end && span.style == style) false
        else style in exclusiveFormats || span.style in exclusiveFormats ||
            style in quoteFormats && span.style in quoteFormats || style == "link" && span.style == "link" ||
            !(start <= span.start && end >= span.end || span.start <= start && span.end >= end)
    }
}

@Composable
internal fun tgComposerFormatting(store: TGStore, conversation: TGConversationState, field: TextFieldValue,
                                 onField: (TextFieldValue) -> Unit): TGComposerFormatting {
    val presentation = LocalTGTheme.current.presentation
    val enabled = LocalTGTextLinks.current.formats && !conversation.savingEdit
    val current by rememberUpdatedState(field)
    val update by rememberUpdatedState(onField)
    var focused by remember { mutableStateOf(false) }
    var menu by remember(conversation.account, conversation.peer, field.text) { mutableStateOf<TextFieldValue?>(null) }
    var date by remember(conversation.account, conversation.peer, field.text) { mutableStateOf<TextFieldValue?>(null) }
    val modifier = Modifier.onFocusChanged { focused = it.isFocused }
        .tgTripleTap {
            val draft = current
            if (draft.text.isNotEmpty()) {
                // Commit Gboard's composing word without changing any characters.
                update(draft.copy(selection = TextRange(0, draft.text.length), composition = null))
            }
        }
        .appendTextContextMenuComponents {
            if (enabled && !current.selection.collapsed) {
                item(TGFormatKey, store.t("Format")) {
                    menu = current
                    close()
                }
            }
        }

    fun apply(style: String, selected: TextFieldValue) {
        if (!enabled || selected.text != current.text) return
        val start = selected.selection.min
        val end = selected.selection.max
        when {
            start == end && style != "clear" -> store.showToast(store.t("Select the text to format first."))
            style != "clear" && conversation.conflict(style, start, end) ->
                store.showToast(store.t("Remove overlapping formatting first."))
            style == "link" -> store.conversation.showTool(TGMessageTool.FormatLink(start, end))
            style == "date" && end - start > 127 -> store.showToast(store.t("Select up to 127 characters for a date."))
            style == "date" -> date = selected
            store.conversation.format(style, start, end, caret = false) -> update(selected.copy(selection = TextRange(end)))
        }
    }

    menu?.let { selected ->
        TGChoices(store.t("Format"), { menu = null }, TGDraftFormat.STYLES.map { (style, name) ->
            TGChoice(store.t(name)) { apply(style, selected) }
        })
    }
    date?.let { draft ->
        val start = draft.selection.min
        val end = draft.selection.max
        TGFormatDateDialog(store, draft.text.substring(start, end), { date = null }) { value ->
            date = null
            if (draft.text == current.text) store.conversation.format("date", start, end, argument = value)
        }
    }

    val selected = focused && !field.selection.collapsed
    var stableSelection by remember { mutableStateOf(false) }
    val waitForTripleTap = presentation.formatPosition == "below" && presentation.formatVisibility == "selection"
    val tapInterval = if (presentation.doubleTapMs > 0) presentation.doubleTapMs.toLong() else 300L
    LaunchedEffect(selected, waitForTripleTap, tapInterval) {
        // Do not move the field from under the finger between the second and third taps.
        if (selected && waitForTripleTap) delay(tapInterval)
        stableSelection = selected
    }
    val visible = enabled && presentation.formatPosition != "menu" && when (presentation.formatVisibility) {
        "always" -> true
        "keyboard" -> focused && tgKeyboardUp()
        "typing" -> field.text.isNotEmpty()
        else -> selected && (!waitForTripleTap || stableSelection)
    }
    return TGComposerFormatting(modifier, focused, visible) { style -> apply(style, current) }
}
