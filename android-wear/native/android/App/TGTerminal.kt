// 4.0: TeleGraph's own controls in Compose, as web/app.css and presentation.css draw them: buttons
// between brackets «[ Text ]», square fields with a line, bars on the panel colour over a line,
// sheets «+-- Title --+» with «> items», dashed separators and the ASCII spinner. Each one follows
// Personalization (control style, corners, colours, decoration, sizes) through TGTheme.
@file:OptIn(ExperimentalMaterial3Api::class)

package org.tgas.nativeui

import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.combinedClickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.interaction.collectIsFocusedAsState
import androidx.compose.foundation.interaction.collectIsPressedAsState
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxScope
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.RowScope
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.defaultMinSize
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.SheetState
import androidx.compose.material3.Switch
import androidx.compose.material3.SwitchDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.withFrameNanos
import androidx.compose.runtime.key
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.draw.drawWithCache
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.PathEffect
import androidx.compose.ui.graphics.RectangleShape
import androidx.compose.ui.graphics.Shape
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.text
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.toggleableState
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.TextRange
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.TextFieldValue
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.TextUnit
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.delay

// ---- shapes, sizes and separators

/** Buttons, fields, tabs and photos: square unless «Button corners» says otherwise. */
val TGTheme.buttonShape: Shape get() = if (buttonRadius > 0) RoundedCornerShape(buttonRadius.dp) else RectangleShape

/** Menus and the toast: square unless «Menu corners» says otherwise. */
val TGTheme.menuShape: Shape get() = if (menuRadius > 0) RoundedCornerShape(menuRadius.dp) else RectangleShape

/** A sheet rises from the bottom edge: only its top corners follow «Menu corners». */
val TGTheme.sheetShape: Shape
    get() = if (menuRadius > 0) RoundedCornerShape(topStart = menuRadius.dp, topEnd = menuRadius.dp) else RectangleShape

/** The web's em-based sizes: a multiple of the interface's text size. */
fun TGTheme.ems(value: Float): TextUnit = (em * value).sp
/** Hit targets and gaps stay within the original layout range, even with very large text. */
fun TGTheme.emDp(value: Float): Dp = (TGTextStyle.BODY.size * scale.coerceIn(0.8f, 1.25f) * value).dp

/** A size from «Composición de la interfaz» in px, or the default when it is zero. */
fun TGTheme.sized(px: Int, fallback: TextUnit): TextUnit = if (px > 0) px.sp else fallback

/** The web's weights: «Title weight» for names and titles. */
val TGTheme.titleWeight: FontWeight get() = FontWeight(presentation.titleWeight.coerceIn(100, 900))

/** A separator line along the bottom edge: dashed (TeleGraph's), solid or none, as «Separadores de chats». */
fun Modifier.tgSeparator(theme: TGTheme, style: String = theme.presentation.separators, inset: Dp = 0.dp,
                         color: Color = theme.separator): Modifier =
    if (style == "none") this else drawBehind {
        val y = size.height - 0.5.dp.toPx()
        val start = if (layoutDirection == androidx.compose.ui.unit.LayoutDirection.Rtl) 0f else inset.toPx()
        val end = size.width - if (layoutDirection == androidx.compose.ui.unit.LayoutDirection.Rtl) inset.toPx() else 0f
        drawLine(color, Offset(start, y), Offset(end, y), strokeWidth = 1.dp.toPx(),
            pathEffect = if (style == "dashed") PathEffect.dashPathEffect(floatArrayOf(3.dp.toPx(), 3.dp.toPx())) else null)
    }

/** Local to the chat list. Draw on the last pixel without adding a component or intercepting touches. */
fun Modifier.tgChatSeparator(theme: TGTheme, inset: Dp): Modifier {
    val look = theme.presentation
    if (look.separators == "none" || look.separatorIntensity == 0) return this
    val intensity = look.separatorIntensity / 100f
    val color = theme.chatSeparatorColor.copy(alpha = intensity)
    val stops = theme.stops("p:separator_color")
    return drawWithCache {
        val rtl = layoutDirection == androidx.compose.ui.unit.LayoutDirection.Rtl
        val y = size.height - 0.5f
        val margin = inset.toPx().coerceIn(0f, size.width)
        val start = Offset(if (rtl) size.width - margin else margin, y)
        val end = Offset(if (rtl) 0f else size.width, y)
        val dots = if (look.separators == "dashed") PathEffect.dashPathEffect(floatArrayOf(0.01f, 2.dp.toPx())) else null
        val brush = if (stops.isEmpty() || margin >= size.width) null else androidx.compose.ui.graphics.Brush.linearGradient(stops, start, end)
        onDrawBehind {
            if (brush != null) drawLine(brush.tgFrame(), start, end, strokeWidth = 1f, cap = StrokeCap.Round, pathEffect = dots, alpha = intensity)
            else if (margin < size.width) drawLine(color, start, end, strokeWidth = 1f, cap = StrokeCap.Round, pathEffect = dots)
        }
    }
}

/** A solid 1 px line along the top edge (sheets, composer, section titles). */
fun Modifier.tgTopLine(color: Color): Modifier = drawBehind {
    drawLine(color, Offset(0f, 0.5.dp.toPx()), Offset(size.width, 0.5.dp.toPx()), strokeWidth = 1.dp.toPx())
}

// ---- controls

/** A control's face in the chosen style: «[ Text ]», «Text», or the web's line icon when it has one. */
@Composable
fun TGControlFace(text: String, color: Color, symbol: String? = null, bold: Boolean = false, size: TextUnit? = null,
                  brush: androidx.compose.ui.graphics.Brush? = null) {
    val theme = LocalTGTheme.current
    val compact = symbol != null || text.length == 1 || text.toIntOrNull() != null
    val style = theme.style(TGTextStyle.BODY, bold = bold, color = color, brush = brush)
        .copy(fontSize = size ?: (if (compact) theme.barEm else theme.em).sp)
    val icon = symbol?.let(TGIcons::of)
    when {
        theme.presentation.controls == "icons" && icon != null ->
            Icon(icon, contentDescription = null, tint = color, modifier = Modifier.size(24.dp).tgGlyph(brush))
        theme.presentation.controls == "brackets" -> {
            // Symbol buttons ([≡], [<]) sit tight; words get the space of «[ Text ]».
            val gap = if (symbol != null && text == symbol) "" else " "
            val bracket = if (bold && color == theme.accentPaint?.ink) color else theme.muted
            Text(buildAnnotatedString {
                withStyle(SpanStyle(color = bracket, fontWeight = FontWeight.Normal)) { append("[$gap") }
                append(text)
                withStyle(SpanStyle(color = bracket, fontWeight = FontWeight.Normal)) { append("$gap]") }
            }, style = style, maxLines = tgReadableLines(), overflow = TextOverflow.Ellipsis)
        }
        else -> Text(text, style = style, maxLines = tgReadableLines(), overflow = TextOverflow.Ellipsis)
    }
}

/** A TeleGraph button (`.btn`): no fill, the selection colour while pressed, «Minimum button height».
 *  [onLongClick] is what holding it does (phase 3f: holding «Enviar»). */
@OptIn(androidx.compose.foundation.ExperimentalFoundationApi::class)
@Composable
fun TGButton(
    text: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    primary: Boolean = false,
    danger: Boolean = false,
    enabled: Boolean = true,
    symbol: String? = null,
    label: String = text,
    onLongClick: (() -> Unit)? = null,
    longClickLabel: String? = null,
) {
    val theme = LocalTGTheme.current
    val interaction = remember { MutableInteractionSource() }
    val pressed by interaction.collectIsPressedAsState()
    val press by animateFloatAsState(if (pressed) 1f else 0f, theme.spring(), label = "press")
    val paint = theme.accentPaint?.takeIf { primary && !danger }
    Box(
        modifier
            .defaultMinSize(minWidth = theme.presentation.buttonHeight.dp, minHeight = theme.presentation.buttonHeight.dp)
            .alpha(if (enabled) 1f else 0.45f)
            .tgButtonEffects(theme, theme.buttonShape)
            .clip(theme.buttonShape)
            .then(if (paint != null) Modifier.tgBrush(paint.brush).background(paint.ink.copy(alpha = 0.1f * press))
                else Modifier.background(theme.selected.copy(alpha = press)))
            .then(if (onLongClick == null) Modifier.clickable(interaction, indication = null, enabled = enabled, role = Role.Button,
                onClickLabel = label, onClick = onClick)
            else Modifier.combinedClickable(interaction, indication = null, enabled = enabled, onClickLabel = label, role = Role.Button,
                onLongClickLabel = longClickLabel, onLongClick = onLongClick, onClick = onClick))
            .padding(horizontal = theme.emDp(0.35f))
            .semantics { if (label != text) contentDescription = label },
        contentAlignment = Alignment.Center,
    ) {
        TGControlFace(text, when {
            danger -> theme.danger
            primary -> paint?.ink ?: theme.controlStrong
            else -> theme.control
        }, symbol, bold = primary, brush = if (danger || paint != null) null else theme.controlBrush)
    }
}

/** A symbol button of a bar: «[≡]», «[<]», «[✎]» (or its line icon). */
@Composable
fun TGSymbolButton(symbol: String, label: String, onClick: () -> Unit, enabled: Boolean = true) =
    TGButton(symbol, onClick, symbol = symbol, label = label, enabled = enabled)

/** TeleGraph's switch: «[x]» and «[ ]», or a switch with the «Iconos» style (switchSetting). */
@Composable
fun TGToggle(checked: Boolean, label: String, enabled: Boolean = true, onChange: (Boolean) -> Unit) {
    val theme = LocalTGTheme.current
    if (theme.presentation.controls == "icons") {
        Switch(checked, onChange, enabled = enabled, colors = SwitchDefaults.colors(
            checkedTrackColor = theme.controlStrong, checkedThumbColor = Color.White,
            uncheckedTrackColor = theme.secondary, uncheckedThumbColor = Color.White, uncheckedBorderColor = theme.secondary),
            modifier = Modifier.semantics { contentDescription = label })
    } else {
        // 5.1: TalkBack says the state in the app's language («activado») on the button it focuses; before, a
        // fixed English «on»/«off» sat on a wrapper it never read.
        TGButton(if (checked) "x" else " ", { onChange(!checked) }, enabled = enabled, label = label,
            modifier = Modifier.semantics { toggleableState = androidx.compose.ui.state.ToggleableState(checked) })
    }
}

// ---- bars

/** A bar (`.bar`): the panel colour (or «Panel colour»), a line underneath, «[<] Title … [≡]». */
internal fun Modifier.tgChatHeaderShade(theme: TGTheme): Modifier =
    background(androidx.compose.ui.graphics.Brush.verticalGradient(
        listOf(theme.bar.copy(alpha = 0.94f), theme.bar.copy(alpha = 0.72f), theme.bar.copy(alpha = 0f))))

@Composable
fun TGBar(modifier: Modifier = Modifier, chat: Boolean = false, content: @Composable RowScope.() -> Unit) {
    val theme = LocalTGTheme.current
    Row(
        modifier
            .fillMaxWidth()
            .then(if (chat && theme.presentation.chatTopGradient) Modifier.tgChatHeaderShade(theme)
                  else Modifier.tgPanel(theme, theme.fill(theme.bar)))
            .tgSeparator(theme, "solid", color = theme.line)
            .heightIn(min = theme.emDp(3f).coerceAtLeast(48.dp))
            .padding(horizontal = theme.emDp(0.6f), vertical = theme.emDp(0.2f)),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.5f)),
        content = content,
    )
}

/** A bar's title: «Title colour», «Title weight», «Header size» and «Header alignment». */
@Composable
fun RowScope.TGBarTitle(text: String, sub: String? = null, subColor: Color? = null, modifier: Modifier = Modifier,
                        labelStore: TGStore? = null, chat: TGChat? = null, titleColor: Color? = null, status: TGEmojiStatus? = null, listHeader: Boolean = false, conversation: Boolean = false, leading: (@Composable () -> Unit)? = null) {
    val theme = LocalTGTheme.current
    val custom = if (conversation) theme.presentation.chatHeaderAlign else TGContentAlign.Auto
    val center = theme.presentation.headerAlignment == "center"
    Row(Modifier.weight(1f).then(modifier).semantics(mergeDescendants = true) { heading() }, verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = if (custom != TGContentAlign.Auto) custom.arrangement else if (center) Arrangement.Center else Arrangement.Start) {
        if (leading != null) {
            leading()
            Spacer(Modifier.size(theme.emDp(0.55f)))
        }
        Column(horizontalAlignment = if (custom != TGContentAlign.Auto) custom.horizontal else if (center) Alignment.CenterHorizontally else Alignment.Start) {
            Row(verticalAlignment = Alignment.CenterVertically) {
            if (labelStore != null) TGVerificationIcon(labelStore, chat?.verificationIcon)
            val titleStyle = theme.style(TGTextStyle.BODY, color = titleColor ?: theme.title,
                brush = if (titleColor == null) theme.titleBrush else null).copy(
                fontWeight = theme.titleWeight, fontSize = theme.sized(theme.presentation.headerFontSize, theme.barEm.sp), textAlign = custom.text)
            if (listHeader && labelStore != null) {
                TGListHeadingLabel(labelStore, text, status, labelStore.state.value.account, titleStyle)
            } else {
                TGInlineLabel(labelStore, text, chat?.nameEmoji.orEmpty(), chat?.emojiStatus ?: status, style = titleStyle,
                    maxLines = tgReadableLines(), overflow = TextOverflow.Ellipsis)
            }
            }
            if (!sub.isNullOrEmpty()) {
                Text(sub, style = theme.style(TGTextStyle.BODY, color = subColor ?: theme.secondary)
                    .copy(fontSize = theme.sized(theme.presentation.metadataFontSize, (theme.barEm * 0.75f).sp), textAlign = custom.text), maxLines = tgReadableLines())
            }
        }
    }
}

/** The connection (statusNode): «● En linea», or «◌ Conectando...» that reconnects when tapped. */
@Composable
fun TGConnectionStatus(store: TGStore, connection: String, compact: Boolean = false, reconnect: () -> Unit) {
    val theme = LocalTGTheme.current
    val online = connection == "online" || connection.isEmpty()
    val offline = connection == "offline" || connection == "reconnecting"
    if (online && !theme.presentation.showOnline) return
    val label = store.t(if (online) "En linea" else "Conectando...")
    val color = if (offline) theme.danger else theme.secondary
    Row(
        Modifier
            .heightIn(min = 44.dp)
            .then(if (online) Modifier else Modifier.clickable(role = Role.Button, onClickLabel = store.t("Reconnect")) { reconnect() }),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        // Phase 4b: TalkBack says the state, not the dot before it.
        // Preserve the full spoken state and the reconnect action on small screens with large text.
        Text(if (compact && online) "●" else (if (online) "●" else "◌") + " " + label,
            style = theme.style(TGTextStyle.BODY, color = color).copy(fontSize = theme.ems(0.78f)), maxLines = 1,
            modifier = Modifier.clearAndSetSemantics { text = AnnotatedString(label) })
    }
}

// ---- fields

/** A text field (`input`): the panel colour inside a line that takes the text colour while focused. */
@Composable
fun TGInput(
    value: TextFieldValue,
    onValueChange: (TextFieldValue) -> Unit,
    modifier: Modifier = Modifier,
    placeholder: String = "",
    label: String = placeholder,
    keyboard: KeyboardType = KeyboardType.Text,
    action: ImeAction = ImeAction.Done,
    onAction: () -> Unit = {},
    readOnly: Boolean = false,
    visual: VisualTransformation = VisualTransformation.None,
    trailing: (@Composable () -> Unit)? = null,
) {
    val theme = LocalTGTheme.current
    val interaction = remember { MutableInteractionSource() }
    val focused by interaction.collectIsFocusedAsState()
    BasicTextField(
        value = value,
        onValueChange = onValueChange,
        singleLine = true,
        readOnly = readOnly,
        textStyle = theme.style(TGTextStyle.BODY),
        cursorBrush = SolidColor(theme.text),
        visualTransformation = visual,
        interactionSource = interaction,
        keyboardOptions = KeyboardOptions(keyboardType = keyboard, imeAction = action, autoCorrectEnabled = false),
        keyboardActions = KeyboardActions(onAny = { onAction() }),
        modifier = modifier.fillMaxWidth().semantics { contentDescription = label },
        decorationBox = { field ->
            Row(
                Modifier
                    .fillMaxWidth()
                    .tgPanelEffects(theme, theme.buttonShape)
                    .clip(theme.buttonShape)
                    .background(theme.fill(theme.panel))
                    .border(1.dp, if (focused) theme.text else theme.line, theme.buttonShape)
                    .padding(horizontal = theme.emDp(0.6f), vertical = theme.emDp(0.55f)),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Box(Modifier.weight(1f)) {
                    if (value.text.isEmpty() && placeholder.isNotEmpty()) {
                        Text(placeholder, style = theme.style(TGTextStyle.BODY, color = theme.muted), maxLines = 1)
                    }
                    field()
                }
                trailing?.invoke()
            }
        },
    )
}

/** The same field for plain text: the cursor goes to the end when the text is replaced from outside. */
@Composable
fun TGInput(
    value: String,
    onValueChange: (String) -> Unit,
    modifier: Modifier = Modifier,
    placeholder: String = "",
    label: String = placeholder,
    keyboard: KeyboardType = KeyboardType.Text,
    action: ImeAction = ImeAction.Done,
    onAction: () -> Unit = {},
    readOnly: Boolean = false,
    visual: VisualTransformation = VisualTransformation.None,
    trailing: (@Composable () -> Unit)? = null,
) {
    val (field, change) = tgEchoField(value, onValueChange)
    TGInput(field, change, modifier, placeholder, label, keyboard, action, onAction, readOnly, visual, trailing)
}

/**
 * 5.1: a text field's own value, the source of truth. [value] often comes back from a store one frame late; the
 * field was reset to that older text, losing letters typed meanwhile and the keyboard's composition. Only a value
 * that is not an echo of what was typed (a clear, a recent search chosen) replaces the field's text.
 */
@Composable
internal fun tgEchoField(value: String, onValueChange: (String) -> Unit): Pair<TextFieldValue, (TextFieldValue) -> Unit> {
    var field by remember { mutableStateOf(TextFieldValue(value, TextRange(value.length))) }
    val echoes = remember { TGInputEchoes(value) }
    if (value != echoes.seen) {
        echoes.seen = value
        val echo = echoes.sent.indexOf(value)
        if (echo >= 0) repeat(echo + 1) { echoes.sent.removeAt(0) }
        else if (value != field.text) field = TextFieldValue(value, TextRange(value.length))
    }
    // A caller that keeps another text (a length limit) never echoes it: after two quiet frames its text wins.
    if (value != field.text) LaunchedEffect(value, field.text) {
        withFrameNanos {}
        withFrameNanos {}
        echoes.sent.clear()
        field = TextFieldValue(value, TextRange(value.length))
    }
    val latest by rememberUpdatedState(onValueChange)
    val change: (TextFieldValue) -> Unit = remember(echoes) {
        { next ->
            val changed = next.text != field.text
            field = next
            if (changed) {
                echoes.sent.add(next.text)
                if (echoes.sent.size > 32) echoes.sent.removeAt(0)
                latest(next.text)
            }
        }
    }
    return field to change
}

/** 5.1: what a [TGInput] sent that has not come back yet, and the last value it was given (not state). */
private class TGInputEchoes(var seen: String) { val sent = ArrayList<String>() }

/** A field with its label above (`.field label`) and the help below, as the web's sign-in forms. */
@Composable
fun TGLabeledField(label: String, help: String?, content: @Composable () -> Unit) {
    val theme = LocalTGTheme.current
    Column(Modifier.widthIn(max = 520.dp).fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(theme.emDp(0.35f))) {
        Text(label, style = theme.style(TGTextStyle.BODY, color = theme.muted).copy(fontSize = theme.ems(0.85f)))
        content()
        help?.let { Text(it, style = theme.style(TGTextStyle.BODY, color = theme.muted).copy(fontSize = theme.ems(0.82f))) }
    }
}

// ---- sheets

/** A sheet (`.sheet`): it rises over a dimmed screen, panel colour, a line in the text colour on top,
 *  «+-- Title --+», then its items. */
@Composable
fun TGSheet(onDismiss: () -> Unit, state: SheetState, title: String?, content: @Composable ColumnScope.() -> Unit) {
    val theme = LocalTGTheme.current
    ModalBottomSheet(
        onDismissRequest = onDismiss,
        sheetState = state,
        shape = theme.sheetShape,
        containerColor = theme.fill(theme.panel),
        contentColor = theme.text,
        tonalElevation = 0.dp,
        scrimColor = Color.Black.copy(alpha = 0.55f),
        dragHandle = null,
    ) {
        Column(
            Modifier
                .fillMaxWidth()
                .tgPanelEffects(theme, theme.sheetShape)
                .tgTopLine(theme.text)
                .navigationBarsPadding()
                .padding(start = theme.emDp(0.4f), end = theme.emDp(0.4f), top = theme.emDp(0.6f), bottom = theme.emDp(0.6f)),
        ) {
            if (title != null) TGSheetTitle(title)
            content()
        }
    }
}

/** «+-- Title --+» (or the plain title without «Decoración de títulos y menús»). */
@Composable
fun TGSheetTitle(text: String) {
    val theme = LocalTGTheme.current
    Text(buildAnnotatedString {
        if (theme.decorated) withStyle(SpanStyle(color = theme.muted)) { append("+-- ") }
        append(text)
        if (theme.decorated) withStyle(SpanStyle(color = theme.muted)) { append(" --+") }
    }, style = theme.style(TGTextStyle.BODY, bold = true, color = theme.title, brush = theme.titleBrush), maxLines = tgReadableLines(), overflow = TextOverflow.Ellipsis,
        textAlign = theme.presentation.sheetAlign.text,
        modifier = Modifier.tgAlignedWidth(theme.presentation.sheetAlign).semantics { heading(); contentDescription = text }.padding(start = theme.emDp(0.4f), end = theme.emDp(0.4f), top = theme.emDp(0.2f), bottom = theme.emDp(0.5f)))
}

/** A sheet's item (`.sheet .item`): «> Text» over a dashed line; danger items in red. */
@Composable
fun TGSheetItem(text: String, danger: Boolean = false, onClick: () -> Unit) =
    TGSheetItem(text, danger, null, emptyList(), onClick = onClick)

@Composable
fun TGSheetItem(text: String, danger: Boolean = false, store: TGStore?, emoji: List<TGDraftEmoji>,
                account: TGAccount? = null, onClick: () -> Unit) {
    val theme = LocalTGTheme.current
    val interaction = remember { MutableInteractionSource() }
    val pressed by interaction.collectIsPressedAsState()
    Row(
        Modifier
            .fillMaxWidth()
            .heightIn(min = maxOf(theme.presentation.buttonHeight, 48).dp)
            .background(if (pressed) theme.selected else Color.Transparent)
            .tgSeparator(theme, "dashed", color = theme.line)
            .clickable(interaction, indication = null, role = Role.Button, onClick = onClick)
            .padding(horizontal = theme.emDp(0.6f), vertical = theme.emDp(0.5f)),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        if (account != null && store != null) {
            TGAccountPortrait(store, account.key, 0, 30)
            Spacer(Modifier.width(8.dp))
            TGMenuAccountLabel(store, account, text, Modifier.weight(1f), classic = true)
        } else TGInlineLabel(store, buildAnnotatedString {
            if (theme.decorated) withStyle(SpanStyle(color = theme.muted)) { append("> ") }
            append(text)
        }, emoji,
            style = theme.style(TGTextStyle.BODY, color = if (danger) theme.danger else theme.control, brush = if (danger) null else theme.controlBrush)
                .copy(textAlign = theme.presentation.menuAlign.text), modifier = Modifier.tgAlignedWidth(theme.presentation.menuAlign))
    }
}

/** «## Section» (`.section-title`): a quiet heading under a line. */
@Composable
fun TGSectionTitle(text: String) {
    val theme = LocalTGTheme.current
    Text((if (theme.decorated) "## " else "") + text,
        style = theme.style(TGTextStyle.BODY, color = theme.muted).copy(fontSize = theme.ems(0.85f)),
        modifier = Modifier.semantics { heading(); contentDescription = text }.fillMaxWidth().tgTopLine(theme.line)
            .padding(start = theme.emDp(0.7f), end = theme.emDp(0.7f), top = theme.emDp(0.7f), bottom = theme.emDp(0.3f)))
}

// ---- spinner, logo

/** The web's spinner: | / - \ turning in place (still when animations are off). */
@Composable
fun TGSpinner(color: Color? = null, size: TextUnit? = null) {
    val theme = LocalTGTheme.current
    var frame by remember { mutableIntStateOf(0) }
    if (!theme.reduceMotion && androidx.compose.ui.platform.LocalWindowInfo.current.isWindowFocused) LaunchedEffect(Unit) {
        while (true) {
            delay(150)
            frame = (frame + 1) % 4
        }
    }
    Text("|/-\\"[frame].toString(), style = theme.style(TGTextStyle.BODY, color = color ?: theme.text)
        .copy(fontSize = size ?: theme.ems(1f)), modifier = Modifier.semantics { contentDescription = "…" })
}

/** The app's logo (/logo, the one chosen in Personalization) with the name in text while it loads,
 *  or when there is none. */
@Composable
fun TGLogo(store: TGStore, modifier: Modifier = Modifier) {
    val theme = LocalTGTheme.current
    val query = theme.brandLogo.ifEmpty {
        mapOf("variant" to "title-short", "color" to "default", "theme" to if (theme.dark) "dark" else "light")
    }
    val image = key(store.client, query) {
        rememberTGImage(logoCache) { store.client.resource("/logo", query + ("face" to "3")) }
    }
    Box(modifier, contentAlignment = Alignment.Center) {
        val picture = image
        if (picture != null) {
            Image(picture, contentDescription = theme.name, contentScale = ContentScale.Fit,
                modifier = Modifier.widthIn(max = 340.dp).fillMaxWidth(0.7f))
        } else TGWordmark()
    }
}

/** Text in the middle of an empty area (`.empty`). */
@Composable
fun BoxScope.TGEmpty(text: String, busy: Boolean = false) {
    val theme = LocalTGTheme.current
    Row(Modifier.align(Alignment.Center).padding(theme.emDp(2f)), verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.5f))) {
        if (busy) TGSpinner(theme.muted)
        Text(text, style = theme.style(TGTextStyle.BODY, color = theme.muted), textAlign = TextAlign.Center)
    }
}

/** Plain text style of the theme at a given em size (the web's font-size: .8em and friends). */
fun TGTheme.small(value: Float, color: Color? = null, bold: Boolean = false,
                  brush: androidx.compose.ui.graphics.Brush? = if (color == null) textBrush else null): TextStyle =
    style(TGTextStyle.BODY, bold = bold, color = color, brush = brush).copy(fontSize = ems(value))
