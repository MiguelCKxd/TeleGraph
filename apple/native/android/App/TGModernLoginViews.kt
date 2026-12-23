// 4.0 «Diseños», design «Moderno» (the «4 beta» line): sign-in, lock and account choice with the
// system's controls and movements. Shares the store and TGTheme with «Clásico»; TGRoot picks the design.
package org.tgas.nativeui

import android.graphics.BitmapFactory
import androidx.activity.compose.BackHandler
import androidx.compose.animation.AnimatedContent
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.scaleIn
import androidx.compose.animation.slideInHorizontally
import androidx.compose.animation.slideOutHorizontally
import androidx.compose.animation.togetherWith
import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.keyframes
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Face
import androidx.compose.material.icons.filled.Lock
import androidx.compose.material.icons.filled.Person
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.Switch
import androidx.compose.material3.SwitchDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.key
import androidx.compose.runtime.produceState
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalUriHandler
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.hideFromAccessibility
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.IntOffset
import androidx.compose.ui.unit.dp
import kotlin.math.floor
import kotlin.math.roundToInt
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

private val FieldShape = RoundedCornerShape(12.dp)
private val ErrorRed = Color(0xFFFF6B6B)
private val LoginOrder = listOf(TGStage.SIGNUP, TGStage.PHONE, TGStage.QR, TGStage.CODE, TGStage.PASSWORD, TGStage.ERROR)

/** A short horizontal shake each time [trigger] changes to a non-null value (a wrong code or password). */
@Composable
private fun rememberShake(trigger: Any?, theme: TGTheme): Animatable<Float, *> {
    val offset = remember { Animatable(0f) }
    LaunchedEffect(trigger) {
        if (trigger != null && !theme.reduceMotion) {
            offset.animateTo(0f, keyframes {
                durationMillis = 400
                -8f at 50; 8f at 100; -8f at 150; 8f at 200; -6f at 250; 6f at 300; -3f at 350
            })
        }
    }
    return offset
}

@Composable
fun TGModernLoginView(store: TGStore, state: TGState) {
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    var phone by rememberSaveable { mutableStateOf("") }
    var code by rememberSaveable { mutableStateOf("") }
    // 5.1: not saveable: the two-step password went into the saved instance state, which the system keeps on disk.
    var password by remember { mutableStateOf("") }
    val shake = rememberShake(state.failure, theme)

    BackHandler(enabled = state.stage == TGStage.QR) { scope.launch { store.cancelQR() } }
    BackHandler(enabled = state.stage == TGStage.SIGNUP) { scope.launch { store.signupBack() } }

    Box(Modifier.fillMaxSize()) {
        Column(
            Modifier
                .fillMaxSize()
                .verticalScroll(rememberScrollState())
                .imePadding()
                .padding(horizontal = 24.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            Column(Modifier.widthIn(max = 520.dp).fillMaxWidth(), horizontalAlignment = Alignment.CenterHorizontally,
                verticalArrangement = Arrangement.spacedBy(22.dp)) {
                TGModernWordmark(Modifier.padding(top = 48.dp))
                AnimatedContent(
                    targetState = state.stage,
                    transitionSpec = {
                        val forward = LoginOrder.indexOf(targetState) >= LoginOrder.indexOf(initialState)
                        val sign = if (forward) 1 else -1
                        (slideInHorizontally(theme.spring()) { sign * it } + fadeIn(theme.spring()))
                            .togetherWith(slideOutHorizontally(theme.spring()) { -sign * it } + fadeOut(theme.spring()))
                    },
                    label = "step",
                ) { stage ->
                    when (stage) {
                        TGStage.PHONE -> Column(verticalArrangement = Arrangement.spacedBy(14.dp),
                            horizontalAlignment = Alignment.CenterHorizontally) {
                            Text(store.t("Iniciar sesion"), style = theme.style(TGTextStyle.TITLE2, bold = true, color = theme.title, brush = theme.titleBrush), modifier = Modifier.tgHeading())
                            TGModernField(store.t("Numero de telefono"), phone, { phone = it },
                                help = store.t("Include + and your country calling code. Example: +1 202 555 0123"),
                                keyboard = KeyboardType.Phone, shake = shake.value, busy = state.busy, store = store) {
                                scope.launch { store.submitPhone(phone) }
                            }
                            TGModernSecondaryButton({ scope.launch { store.startQR() } }, enabled = !state.busy) {
                                TGModernQRGlyph(theme.strong)
                                Spacer(Modifier.size(10.dp))
                                Text(store.t("Entrar con codigo QR"), style = theme.style(TGTextStyle.BODY, color = theme.strong))
                            }
                            TGModernSecondaryButton({ scope.launch { store.signupHelp() } }, enabled = !state.busy) {
                                Text(store.t("New account"), style = theme.style(TGTextStyle.BODY, color = theme.strong))
                            }
                        }
                        TGStage.CODE -> TGModernField(store.t("Codigo de Telegram"), code, { code = it },
                            help = store.t("Te hemos enviado el codigo a Telegram o por SMS."),
                            keyboard = KeyboardType.NumberPassword, shake = shake.value, busy = state.busy, store = store) {
                            scope.launch { store.submitCode(code) }
                        }
                        TGStage.PASSWORD -> TGModernField(store.t("Contraseña de verificacion en dos pasos"), password, { password = it },
                            help = null, keyboard = KeyboardType.Password, secure = true, shake = shake.value,
                            busy = state.busy, store = store) {
                            scope.launch { store.submitPassword(password) }
                        }
                        TGStage.QR -> TGModernQRStep(store, state)
                        TGStage.SIGNUP -> TGModernSignupStep(store, state)
                        else -> Column(verticalArrangement = Arrangement.spacedBy(14.dp),
                            horizontalAlignment = Alignment.CenterHorizontally) {
                            Text(state.coreError.ifEmpty { store.t("Error") }, style = theme.style(TGTextStyle.BODY, color = ErrorRed),
                                textAlign = TextAlign.Center)
                            TGModernPrimaryButton({ scope.launch { store.retry() } }, enabled = !state.busy) {
                                Text(store.t("Reintentar"), style = theme.style(TGTextStyle.HEADLINE, color = theme.accentInk))
                            }
                        }
                    }
                }
                val failure = state.failure ?: state.coreError.takeIf { it.isNotEmpty() && state.stage != TGStage.ERROR }
                AnimatedVisibility(failure != null, enter = fadeIn(theme.spring()), exit = fadeOut(theme.spring())) {
                    Text(failure ?: "", style = theme.style(TGTextStyle.FOOTNOTE, color = ErrorRed), textAlign = TextAlign.Center)
                }
                val others = state.accounts.filter { it.label.isNotEmpty() && !it.current }
                if (others.isNotEmpty() && state.stage in listOf(TGStage.PHONE, TGStage.QR, TGStage.SIGNUP)) {
                    Column(Modifier.fillMaxWidth().padding(top = 10.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        Text(store.t("Cuentas"), style = theme.style(TGTextStyle.SUBHEADLINE, color = theme.muted))
                        others.forEach { account ->
                            TGModernSecondaryButton({ scope.launch { store.select(account) } }, enabled = !state.busy) {
                                Text(account.title, style = theme.style(TGTextStyle.BODY, color = theme.title, brush = theme.titleBrush))
                            }
                        }
                    }
                }
                Spacer(Modifier.size(24.dp))
            }
        }
        if (state.busy) {
            CircularProgressIndicator(color = theme.strong, modifier = Modifier.align(Alignment.Center).size(44.dp))
        }
    }
}

/** A labelled text field on the panel colour with its «Continue» button. */
@Composable
private fun TGModernField(label: String, value: String, change: (String) -> Unit, help: String?, keyboard: KeyboardType,
                    shake: Float, busy: Boolean, store: TGStore, secure: Boolean = false, submit: () -> Unit) {
    val theme = LocalTGTheme.current
    val focus = remember { FocusRequester() }
    val ready = value.isNotBlank() && !busy
    LaunchedEffect(Unit) { runCatching { focus.requestFocus() } }
    Column(Modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(8.dp)) {
        Text(label, style = theme.style(TGTextStyle.SUBHEADLINE, color = theme.muted))
        BasicTextField(
            value = value,
            onValueChange = change,
            singleLine = true,
            readOnly = busy,  // not disabled: the field keeps its focus and the keyboard stays
            textStyle = theme.style(TGTextStyle.TITLE3),
            cursorBrush = SolidColor(theme.strong),
            visualTransformation = if (secure) PasswordVisualTransformation() else VisualTransformation.None,
            keyboardOptions = KeyboardOptions(keyboardType = keyboard, imeAction = ImeAction.Go, autoCorrectEnabled = false),
            keyboardActions = KeyboardActions(onGo = { if (ready) submit() }),
            modifier = Modifier
                .fillMaxWidth()
                .offset { IntOffset(shake.dp.roundToPx(), 0) }
                .clip(FieldShape)
                .background(theme.panel)
                .padding(14.dp)
                .focusRequester(focus)
                .semantics { contentDescription = label },
        )
        help?.let { Text(it, style = theme.style(TGTextStyle.CAPTION, color = theme.muted)) }
        TGModernPrimaryButton(submit, Modifier.padding(top = 6.dp), enabled = ready) {
            Text(store.t("Continuar"), style = theme.style(TGTextStyle.HEADLINE, color = theme.accentInk))
        }
    }
}

@Composable
private fun TGModernQRStep(store: TGStore, state: TGState) {
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    Column(verticalArrangement = Arrangement.spacedBy(18.dp), horizontalAlignment = Alignment.CenterHorizontally) {
        Text(store.t("Escanea este codigo desde Telegram en otro dispositivo: Ajustes > Dispositivos > Vincular dispositivo."),
            style = theme.style(TGTextStyle.BODY), textAlign = TextAlign.Center)
        Box(Modifier.size(260.dp).clip(RoundedCornerShape(20.dp)).background(Color.White).semantics { hideFromAccessibility() },
            contentAlignment = Alignment.Center) {
            AnimatedContent(state.qr, transitionSpec = { (scaleIn(theme.spring()) + fadeIn(theme.spring())).togetherWith(fadeOut(theme.spring())) },
                label = "qr") { matrix ->
                if (matrix != null) TGModernQRCode(matrix, Modifier.padding(14.dp).fillMaxSize())
                else CircularProgressIndicator(color = Color.Black, strokeWidth = 2.dp, modifier = Modifier.size(28.dp))
            }
        }
        TGModernSecondaryButton({ scope.launch { store.cancelQR() } }) {
            Text(store.t("Volver"), style = theme.style(TGTextStyle.BODY, color = theme.strong))
        }
    }
}

@Composable
private fun TGModernSignupStep(store: TGStore, state: TGState) {
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    val links = LocalUriHandler.current
    Column(verticalArrangement = Arrangement.spacedBy(14.dp), horizontalAlignment = Alignment.CenterHorizontally) {
        Text(store.t("New account"), style = theme.style(TGTextStyle.TITLE2, bold = true, color = theme.title, brush = theme.titleBrush), modifier = Modifier.tgHeading())
        Text(store.t("Create your account in the official Telegram app for iPhone or Android, then return here to sign in."),
            style = theme.style(TGTextStyle.BODY), textAlign = TextAlign.Center)
        TGModernPrimaryButton({ runCatching { links.openUri("https://telegram.org/apps") } }) {
            Text(store.t("Open") + " Telegram (Android / iOS)", style = theme.style(TGTextStyle.HEADLINE, color = theme.accentInk))
        }
        TGModernSecondaryButton({ scope.launch { store.signupBack() } }, enabled = !state.busy) {
            Text(store.t("Sign in again"), style = theme.style(TGTextStyle.BODY, color = theme.strong))
        }
    }
}

/** The sign-in QR code drawn from the core's matrix: whole pixels per cell, so no seams between cells. */
@Composable
fun TGModernQRCode(matrix: List<List<Boolean>>, modifier: Modifier = Modifier) {
    Canvas(modifier.aspectRatio(1f)) {
        val count = matrix.size.coerceAtLeast(1)
        val cell = floor(minOf(size.width, size.height) / count).coerceAtLeast(1f)
        val origin = Offset(((size.width - cell * count) / 2).roundToInt().toFloat(),
            ((size.height - cell * count) / 2).roundToInt().toFloat())
        matrix.forEachIndexed { y, row ->
            row.forEachIndexed { x, dark ->
                if (dark) drawRect(Color.Black, Offset(origin.x + x * cell, origin.y + y * cell), Size(cell, cell))
            }
        }
    }
}

/** A small QR sign for the «Sign in with QR code» button: three finder squares and a dot. */
@Composable
private fun TGModernQRGlyph(color: Color) {
    Canvas(Modifier.size(18.dp)) {
        val unit = size.width / 7
        fun finder(x: Float, y: Float) {
            drawRect(color, Offset(x + unit / 2, y + unit / 2), Size(unit * 2, unit * 2),
                style = androidx.compose.ui.graphics.drawscope.Stroke(width = unit))
            drawRect(color, Offset(x + unit, y + unit), Size(unit, unit))
        }
        finder(0f, 0f); finder(unit * 4, 0f); finder(0f, unit * 4)
        drawRect(color, Offset(unit * 4, unit * 4), Size(unit, unit))
        drawRect(color, Offset(unit * 6, unit * 6), Size(unit, unit))
    }
}

@Composable
fun TGModernLockView(store: TGStore, state: TGState) {
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    var pin by remember { mutableStateOf("") }
    var triedDevice by rememberSaveable { mutableStateOf(false) }
    val focus = remember { FocusRequester() }
    val shake = rememberShake(state.failure, theme)
    val device = state.lock.biometric && state.lock.biometricAvailable
    val unlock = {
        if (pin.isNotEmpty() && !state.busy) {
            val value = pin
            scope.launch { store.unlock(value) }
        }
    }
    LaunchedEffect(state.failure) { if (state.failure != null) pin = "" }
    LaunchedEffect(Unit) {
        // As the web lock screen: the device's own authentication first, once.
        if (device && !triedDevice) {
            triedDevice = true
            delay(350)
            store.unlockWithDevice()
        } else runCatching { focus.requestFocus() }
    }
    Column(
        Modifier.fillMaxSize().imePadding().padding(horizontal = 24.dp),
        verticalArrangement = Arrangement.spacedBy(20.dp, Alignment.CenterVertically),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        Icon(Icons.Filled.Lock, contentDescription = null, tint = theme.strong,
            modifier = Modifier.size(52.dp).offset { IntOffset(0, (-kotlin.math.abs(shake.value) / 2).dp.roundToPx()) })
        TGModernWordmark()
        Text(store.t("Unlock your messages"), style = theme.style(TGTextStyle.SUBHEADLINE, color = theme.muted))
        Box(Modifier.widthIn(max = 520.dp).fillMaxWidth()) {
            BasicTextField(
                value = pin,
                onValueChange = { pin = it },
                singleLine = true,
                textStyle = theme.style(TGTextStyle.TITLE3),
                cursorBrush = SolidColor(theme.strong),
                visualTransformation = PasswordVisualTransformation(),
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Password, imeAction = ImeAction.Go),
                keyboardActions = KeyboardActions(onGo = { unlock() }),
                modifier = Modifier
                    .fillMaxWidth()
                    .offset { IntOffset(shake.value.dp.roundToPx(), 0) }
                    .clip(FieldShape)
                    .background(theme.panel)
                    .padding(14.dp)
                    .focusRequester(focus)
                    .semantics { contentDescription = store.t("PIN o contraseña") },
                decorationBox = { field ->
                    Box {
                        if (pin.isEmpty()) Text(store.t("PIN o contraseña"), style = theme.style(TGTextStyle.TITLE3, color = theme.muted.copy(alpha = 0.6f)))
                        field()
                    }
                },
            )
        }
        Column(Modifier.widthIn(max = 520.dp), verticalArrangement = Arrangement.spacedBy(14.dp)) {
            TGModernPrimaryButton({ unlock() }, enabled = pin.isNotEmpty() && !state.busy) {
                Text(store.t("Unlock"), style = theme.style(TGTextStyle.HEADLINE, color = theme.accentInk))
            }
            if (device) {
                TGModernSecondaryButton({ scope.launch { store.unlockWithDevice() } }, enabled = !state.busy) {
                    Icon(Icons.Filled.Face, contentDescription = null, tint = theme.strong)
                    Spacer(Modifier.size(8.dp))
                    Text(store.t("Use device authentication"), style = theme.style(TGTextStyle.BODY, color = theme.strong))
                }
            }
        }
        AnimatedVisibility(state.failure != null, enter = fadeIn(theme.spring()), exit = fadeOut(theme.spring())) {
            Text(state.failure ?: "", style = theme.style(TGTextStyle.FOOTNOTE, color = ErrorRed), textAlign = TextAlign.Center)
        }
    }
}

@Composable
fun TGModernChooserView(store: TGStore, state: TGState) {
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    var ask by rememberSaveable { mutableStateOf(state.askAccountAtStartup) }
    val compact = compactAccountChooser()
    val startupOption: @Composable () -> Unit = {
        Row(Modifier.fillMaxWidth().padding(horizontal = 24.dp).padding(bottom = 12.dp),
            verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            Text(store.t("Choose account at startup when several are saved"), style = theme.style(TGTextStyle.FOOTNOTE),
                modifier = Modifier.weight(1f))
            Switch(ask, { ask = it }, enabled = !state.busy, colors = SwitchDefaults.colors(
                checkedTrackColor = theme.strong, checkedThumbColor = theme.background,
                uncheckedTrackColor = theme.panel, uncheckedThumbColor = theme.muted, uncheckedBorderColor = theme.muted))
        }
    }
    Column(Modifier.fillMaxSize(), horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(16.dp)) {
        if (!compact) TGModernWordmark(Modifier.padding(top = 40.dp))
        Text(store.t("Choose account"), style = theme.style(TGTextStyle.TITLE3, bold = true, color = theme.title, brush = theme.titleBrush), modifier = Modifier.tgHeading())
        LazyColumn(
            Modifier
                .weight(1f)
                .widthIn(max = 560.dp)
                .padding(horizontal = 16.dp, vertical = 8.dp),
        ) {
            itemsIndexed(state.accounts, key = { _, account -> account.key }) { index, account ->
                val first = index == 0
                val last = index == state.accounts.lastIndex
                val shape = RoundedCornerShape(topStart = if (first) 22.dp else 0.dp, topEnd = if (first) 22.dp else 0.dp,
                    bottomStart = if (last) 22.dp else 0.dp, bottomEnd = if (last) 22.dp else 0.dp)
                Column((if (theme.reduceMotion) Modifier else Modifier.animateItem()).clip(shape).background(theme.panel)) {
                    Row(
                        Modifier
                            .fillMaxWidth()
                            .clickable(enabled = !state.busy) { scope.launch { store.choose(account, ask) } }
                            .padding(horizontal = 18.dp, vertical = 14.dp),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(14.dp),
                    ) {
                        TGModernAccountAvatar(store, account)
                        Column(verticalArrangement = Arrangement.spacedBy(2.dp)) {
                            Text(account.title, style = theme.style(TGTextStyle.HEADLINE, color = theme.title, brush = theme.titleBrush))
                            if (account.alias.isNotEmpty()) {
                                Text(account.label, style = theme.style(TGTextStyle.SUBHEADLINE, color = theme.muted))
                            }
                        }
                    }
                    if (!last) HorizontalDivider(Modifier.padding(start = 76.dp, end = 18.dp), color = theme.muted.copy(alpha = 0.25f))
                }
            }
            if (compact) item { startupOption() }
        }
        if (!compact) startupOption()
    }
}

/** The account's photo from /account-avatar, over its initial while it loads or when there is none. */
@Composable
fun TGModernAccountAvatar(store: TGStore, account: TGAccount) {
    val theme = LocalTGTheme.current
    // 5.1: the photo was downloaded and decoded whole on every visit to the chooser, outside the shared loader (no
    // cache, no sampling), so each row showed its initial first. Now as Clásico's: from the app's image cache.
    val photo = key(account.key) {
        rememberTGImage(mediaCache) { store.client.resource("/account-avatar", mapOf("account" to account.key)) }
    }
    Box(
        Modifier
            .size(44.dp)
            .clip(CircleShape)
            .then(if (photo == null) Modifier.background(Brush.verticalGradient(listOf(TGTheme.hex("#5caffa"), TGTheme.hex("#408acf"))))
                else Modifier)
            .semantics { hideFromAccessibility() },
        contentAlignment = Alignment.Center,
    ) {
        val image = photo
        if (image != null) {
            Image(image, contentDescription = null, contentScale = ContentScale.Crop, modifier = Modifier.fillMaxSize())
        } else {
            val initial = account.title.firstOrNull { it.isLetter() }
            if (initial != null) Text(initial.uppercase(), style = theme.style(TGTextStyle.HEADLINE, bold = true, color = Color.White))
            else Icon(Icons.Filled.Person, contentDescription = null, tint = Color.White)
        }
    }
}
