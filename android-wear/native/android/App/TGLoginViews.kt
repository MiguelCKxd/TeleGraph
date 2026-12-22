// 4.0, phase 1: sign-in (phone, code, two-step password, QR, new account), lock and account choice.
// Same steps and texts as loginView, lockView and chooserView in app.js and as TGLoginViews.swift;
// TeleGraph's look (logo, «[ Continuar ]», square fields with their label above, TGTerminal.kt);
// native movement: each step slides in over the previous one, a wrong code shakes the field and
// taps the haptic engine, the system back gesture leaves the QR and new-account steps.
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
import androidx.compose.foundation.border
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
import androidx.compose.runtime.key
import androidx.compose.runtime.mutableStateOf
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
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalUriHandler
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.hideFromAccessibility
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.IntOffset
import androidx.compose.ui.unit.dp
import kotlin.math.floor
import kotlin.math.roundToInt
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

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
fun TGLoginView(store: TGStore, state: TGState) {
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
                TGLogo(store, Modifier.padding(top = 48.dp))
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
                            TGHeading(store.t("Iniciar sesion"))
                            TGField(store.t("Numero de telefono"), phone, { phone = it },
                                help = store.t("Include + and your country calling code. Example: +1 202 555 0123"),
                                keyboard = KeyboardType.Phone, shake = shake.value, busy = state.busy, store = store) {
                                scope.launch { store.submitPhone(phone) }
                            }
                            TGButton(store.t("Entrar con codigo QR"), { scope.launch { store.startQR() } }, enabled = !state.busy)
                            TGButton(store.t("New account"), { scope.launch { store.signupHelp() } }, enabled = !state.busy)
                        }
                        TGStage.CODE -> TGField(store.t("Codigo de Telegram"), code, { code = it },
                            help = store.t("Te hemos enviado el codigo a Telegram o por SMS."),
                            keyboard = KeyboardType.NumberPassword, shake = shake.value, busy = state.busy, store = store) {
                            scope.launch { store.submitCode(code) }
                        }
                        TGStage.PASSWORD -> TGField(store.t("Contraseña de verificacion en dos pasos"), password, { password = it },
                            help = null, keyboard = KeyboardType.Password, secure = true, shake = shake.value,
                            busy = state.busy, store = store) {
                            scope.launch { store.submitPassword(password) }
                        }
                        TGStage.QR -> TGQRStep(store, state)
                        TGStage.SIGNUP -> TGSignupStep(store, state)
                        else -> Column(verticalArrangement = Arrangement.spacedBy(14.dp),
                            horizontalAlignment = Alignment.CenterHorizontally) {
                            Text(state.coreError.ifEmpty { store.t("Error") }, style = theme.style(TGTextStyle.BODY, color = theme.danger),
                                textAlign = TextAlign.Center)
                            TGButton(store.t("Reintentar"), { scope.launch { store.retry() } }, primary = true, enabled = !state.busy)
                        }
                    }
                }
                val failure = state.failure ?: state.coreError.takeIf { it.isNotEmpty() && state.stage != TGStage.ERROR }
                AnimatedVisibility(failure != null, enter = fadeIn(theme.spring()), exit = fadeOut(theme.spring())) {
                    Text(failure ?: "", style = theme.style(TGTextStyle.FOOTNOTE, color = theme.danger), textAlign = TextAlign.Center)
                }
                val others = state.accounts.filter { it.label.isNotEmpty() && !it.current }
                if (others.isNotEmpty() && state.stage in listOf(TGStage.PHONE, TGStage.QR, TGStage.SIGNUP)) {
                    Column(Modifier.fillMaxWidth().padding(top = 10.dp), horizontalAlignment = Alignment.CenterHorizontally,
                        verticalArrangement = Arrangement.spacedBy(4.dp)) {
                        Text(store.t("Cuentas"), style = theme.style(TGTextStyle.BODY, color = theme.muted))
                        others.forEach { account ->
                            TGButton(account.title, { scope.launch { store.select(account) } }, enabled = !state.busy)
                        }
                    }
                }
                Spacer(Modifier.size(24.dp))
            }
        }
        if (state.busy) {
            Box(Modifier.align(Alignment.Center).background(theme.panel).padding(theme.emDp(0.8f))) { TGSpinner(theme.strong) }
        }
    }
}

/** A labelled field (`.field`) with its «[ Continuar ]» button, as the web's sign-in forms. */
@Composable
private fun TGField(label: String, value: String, change: (String) -> Unit, help: String?, keyboard: KeyboardType,
                    shake: Float, busy: Boolean, store: TGStore, secure: Boolean = false, submit: () -> Unit) {
    val focus = remember { FocusRequester() }
    val ready = value.isNotBlank() && !busy
    LaunchedEffect(Unit) { runCatching { focus.requestFocus() } }
    Column(Modifier.fillMaxWidth(), horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(10.dp)) {
        TGLabeledField(label, help) {
            TGInput(value, change, Modifier.offset { IntOffset(shake.dp.roundToPx(), 0) }.focusRequester(focus), label = label,
                keyboard = keyboard, action = ImeAction.Go, onAction = { if (ready) submit() },
                readOnly = busy,  // not disabled: the field keeps its focus and the keyboard stays
                visual = if (secure) PasswordVisualTransformation() else VisualTransformation.None)
        }
        TGButton(store.t("Continuar"), submit, primary = true, enabled = ready)
    }
}

/** A step's heading (the web's h2). */
@Composable
private fun TGHeading(text: String) {
    val theme = LocalTGTheme.current
    Text(text, style = theme.small(1.35f, bold = true), textAlign = TextAlign.Center)
}

@Composable
private fun TGQRStep(store: TGStore, state: TGState) {
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    Column(verticalArrangement = Arrangement.spacedBy(18.dp), horizontalAlignment = Alignment.CenterHorizontally) {
        Text(store.t("Escanea este codigo desde Telegram en otro dispositivo: Ajustes > Dispositivos > Vincular dispositivo."),
            style = theme.style(TGTextStyle.BODY), textAlign = TextAlign.Center)
        Box(Modifier.size(260.dp).background(Color.White).semantics { hideFromAccessibility() },
            contentAlignment = Alignment.Center) {
            AnimatedContent(state.qr, transitionSpec = { (scaleIn(theme.spring()) + fadeIn(theme.spring())).togetherWith(fadeOut(theme.spring())) },
                label = "qr") { matrix ->
                if (matrix != null) TGQRCode(matrix, Modifier.padding(14.dp).fillMaxSize())
                else TGSpinner(Color.Black)
            }
        }
        TGButton(store.t("Volver"), { scope.launch { store.cancelQR() } })
    }
}

@Composable
private fun TGSignupStep(store: TGStore, state: TGState) {
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    val links = LocalUriHandler.current
    Column(verticalArrangement = Arrangement.spacedBy(14.dp), horizontalAlignment = Alignment.CenterHorizontally) {
        TGHeading(store.t("New account"))
        Text(store.t("Create your account in the official Telegram app for iPhone or Android, then return here to sign in."),
            style = theme.style(TGTextStyle.BODY), textAlign = TextAlign.Center)
        TGButton(store.t("Open") + " Telegram (Android / iOS)", { runCatching { links.openUri("https://telegram.org/apps") } }, primary = true)
        TGButton(store.t("Sign in again"), { scope.launch { store.signupBack() } }, enabled = !state.busy)
    }
}

/** The sign-in QR code drawn from the core's matrix: whole pixels per cell, so no seams between cells. */
@Composable
fun TGQRCode(matrix: List<List<Boolean>>, modifier: Modifier = Modifier) {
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

@Composable
fun TGLockView(store: TGStore, state: TGState) {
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
        TGLogo(store, Modifier.offset { IntOffset(0, (-kotlin.math.abs(shake.value) / 2).dp.roundToPx()) })
        Text(store.t("Unlock your messages"), style = theme.style(TGTextStyle.BODY, color = theme.muted))
        TGLabeledField(store.t("PIN o contraseña"), null) {
            TGInput(pin, { pin = it }, Modifier.offset { IntOffset(shake.value.dp.roundToPx(), 0) }.focusRequester(focus),
                label = store.t("PIN o contraseña"), keyboard = KeyboardType.Password, action = ImeAction.Go,
                onAction = { unlock() }, visual = PasswordVisualTransformation())
        }
        TGButton(store.t("Unlock"), { unlock() }, primary = true, enabled = pin.isNotEmpty() && !state.busy)
        if (device) TGButton(store.t("Use device authentication"), { scope.launch { store.unlockWithDevice() } }, enabled = !state.busy)
        AnimatedVisibility(state.failure != null, enter = fadeIn(theme.spring()), exit = fadeOut(theme.spring())) {
            Text(state.failure ?: "", style = theme.style(TGTextStyle.FOOTNOTE, color = theme.danger), textAlign = TextAlign.Center)
        }
    }
}

// A fixed logo and a multiline startup option can leave no height for the accounts.
// On a short screen keep the title and scroll the option together with the rows.
@Composable
internal fun compactAccountChooser(): Boolean {
    val window = LocalConfiguration.current
    return window.screenHeightDp < 600 || (window.screenWidthDp < 480 && LocalDensity.current.fontScale >= 1.5f)
}

@Composable
fun TGChooserView(store: TGStore, state: TGState) {
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    var ask by rememberSaveable { mutableStateOf(state.askAccountAtStartup) }
    val compact = compactAccountChooser()
    val startupOption: @Composable () -> Unit = {
        Row(Modifier.widthIn(max = 520.dp).fillMaxWidth().padding(horizontal = if (compact) 8.dp else 0.dp).padding(bottom = 12.dp),
            verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.5f))) {
            TGToggle(ask, store.t("Choose account at startup when several are saved"), enabled = !state.busy) { ask = it }
            Text(store.t("Choose account at startup when several are saved"), style = theme.style(TGTextStyle.BODY),
                modifier = Modifier.weight(1f))
        }
    }
    Column(Modifier.fillMaxSize().padding(horizontal = theme.emDp(1.5f)), horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.spacedBy(theme.emDp(1f))) {
        if (!compact) TGLogo(store, Modifier.padding(top = 40.dp))
        Text(store.t("Choose account"), style = theme.small(1.17f, theme.title, bold = true, brush = theme.titleBrush))
        // `.accounts-list`: one bordered box, the accounts as rows over dashed lines.
        LazyColumn(
            Modifier
                .weight(1f, fill = false)
                .widthIn(max = theme.emDp(26f)).fillMaxWidth()
                .border(1.dp, theme.line),
        ) {
            itemsIndexed(state.accounts, key = { _, account -> account.key }) { index, account ->
                Row(
                    Modifier
                        .animateItem()
                        .fillMaxWidth()
                        .then(if (index < state.accounts.lastIndex || compact) Modifier.tgSeparator(theme, "dashed", color = theme.line) else Modifier)
                        .clickable(enabled = !state.busy) { scope.launch { store.choose(account, ask) } }
                        .padding(theme.emDp(0.7f)),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.6f)),
                ) {
                    TGAccountAvatar(store, account)
                    Column(verticalArrangement = Arrangement.spacedBy(2.dp)) {
                        Text(account.title, style = theme.style(TGTextStyle.BODY, color = theme.title, brush = theme.titleBrush).copy(fontWeight = theme.titleWeight))
                        if (account.alias.isNotEmpty()) Text(account.label, style = theme.style(TGTextStyle.BODY, color = theme.secondary, brush = theme.secondaryBrush))
                    }
                }
            }
            if (compact) item { startupOption() }
        }
        if (!compact) startupOption()
        Spacer(Modifier.weight(0.01f))
    }
}

/** The account's photo from /account-avatar, over its initial while it loads or when there is none. */
@Composable
fun TGAccountAvatar(store: TGStore, account: TGAccount) {
    val theme = LocalTGTheme.current
    // 5.1: each photo was downloaded again on every visit, without the shared loader (no deduplication, no
    // sampling). Now it comes from the app's image cache, shown at once when it was already decoded.
    val photo = key(account.key) {
        rememberTGImage(mediaCache) { store.client.resource("/account-avatar", mapOf("account" to account.key)) }
    }
    Box(
        Modifier
            .size(theme.emDp(2.6f))
            .clip(if (photo != null) theme.buttonShape else CircleShape)
            .background(Brush.verticalGradient(listOf(TGTheme.hex("#5caffa"), TGTheme.hex("#408acf"))))
            .semantics { hideFromAccessibility() },
        contentAlignment = Alignment.Center,
    ) {
        val image = photo
        if (image != null) {
            Image(image, contentDescription = null, contentScale = ContentScale.Crop, modifier = Modifier.fillMaxSize())
        } else {
            val initial = account.title.firstOrNull { it.isLetter() }
            if (initial != null) Text(initial.uppercase(), style = theme.small(1f, Color.White).copy(fontWeight = FontWeight.SemiBold))
            else Icon(Icons.Filled.Person, contentDescription = null, tint = Color.White)
        }
    }
}
