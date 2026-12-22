// 4.1 point 15: your account as Telegram's «Edit profile» (name, bio and who sees it, birthday and who sees it,
// number, username, profile colour, personal channel, chat automation, «Add another account») and its
// «Change photo»: a picture from the gallery or the camera, «Use an emoji» or «Remove photo».
// As native/ios/App/TGAccountEdit.swift; the core's AccountEditor answers each call with the whole screen again.
package org.tgas.nativeui

import android.graphics.BitmapFactory
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.lazy.grid.GridCells
import androidx.compose.foundation.lazy.grid.GridItemSpan
import androidx.compose.foundation.lazy.grid.LazyVerticalGrid
import androidx.compose.foundation.lazy.grid.items
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Build
import androidx.compose.material.icons.filled.Check
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.Create
import androidx.compose.material.icons.filled.DateRange
import androidx.compose.material.icons.filled.LocationOn
import androidx.compose.material.icons.filled.List
import androidx.compose.material.icons.filled.Person
import androidx.compose.material.icons.filled.Phone
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.DatePicker
import androidx.compose.material3.DatePickerDialog
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.SelectableDates
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.rememberDatePickerState
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.produceState
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.RectangleShape
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.hideFromAccessibility
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.input.KeyboardCapitalization
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.json.JSONArray
import org.json.JSONObject
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneOffset
import java.time.format.DateTimeFormatter
import java.time.format.FormatStyle

/** The privacy choices of a field, as Telegram's «Who can see my bio / birthday». */
private val TG_PROFILE_PRIVACY_BASES = listOf("Everyone", "Contacts only", "Nobody")
private const val TG_BIO_LIMIT = 140
private const val TG_USERNAME_LIMIT = 32
private const val TG_NAME_LIMIT = 64
private const val TG_BOT_MINIMUM = 5

/** What «Edit profile» shows and changes; each change goes to Telegram at once, except the name, bio and
 *  username, which its ✓ saves together, as in Telegram. */
class TGAccountEditModel(val store: TGStore) {
    private val owner = store.state.value.account
    var details by mutableStateOf<JSONObject?>(null)
        private set
    var first by mutableStateOf("")
    var last by mutableStateOf("")
    var about by mutableStateOf("")
    var username by mutableStateOf("")
    var busy by mutableStateOf(false)
        private set
    var channels by mutableStateOf<List<JSONObject>?>(null)
        private set
    /** Telegram's profile colours (premium_settings), to draw the one in use. */
    private var palettes by mutableStateOf<JSONObject?>(null)
    /** Bumped when the photo changes, so /account-avatar is read again. */
    var photoVersion by mutableIntStateOf(0)
        private set

    private val api get() = store.client.api
    private val account: Any? get() = owner ?: Unset
    /** The account this screen was opened for is still the one in use. */
    val current get() = store.state.value.account == owner
    val accountKey get() = owner.orEmpty()

    fun text(key: String): String = details?.let { if (it.isNull(key)) "" else it.optString(key) }.orEmpty()

    val edited get() = details != null && listOf(first, last, about, username) != listOf(text("first"), text("last"), text("about"), text("username"))

    private fun adopt(value: Any?) {
        val record = value as? JSONObject ?: return
        if (!current) return
        val keep = details != null && edited
        details = record
        if (!keep) {
            first = text("first"); last = text("last"); about = text("about"); username = text("username")
        }
    }

    /** One call; null when it failed (Telegram's reason is shown) or the account changed meanwhile. */
    private suspend fun run(work: suspend () -> Any?): Any? {
        if (!current) return null
        busy = true
        return try {
            val value = work()
            if (!current) null else { adopt(value); value ?: JSONObject.NULL }
        } catch (error: Exception) {
            if (error is CancellationException) throw error
            if (current) {
                store.showToast((error as? TGClientError.Core)?.message ?: store.t("Error"))
                store.play(TGHaptic.ERROR)
            }
            null
        } finally {
            busy = false
        }
    }

    suspend fun load() {
        run { api.accountDetails(account = account) }
        if (palettes == null) runCatching { api.premiumSettings() as? JSONObject }.getOrNull()?.let { if (current) palettes = it }
    }

    /** The colours of a palette entry (name_colors or profile_colors) by its id. */
    fun palette(list: String, id: Int): List<String> {
        val items = palettes?.optJSONArray(list) ?: return emptyList()
        val entry = (0 until items.length()).mapNotNull { items.optJSONObject(it) }.firstOrNull { it.optInt("id", -1) == id }
        return strings(entry?.optJSONArray("colors"))
    }

    /** The ✓: name, bio and username together. */
    suspend fun save(): Boolean {
        if (!edited) return true
        val saved = run { api.saveAccount(first = first, last = last, about = about, username = username, account = account) } != null
        if (saved) { store.showToast(store.t("Saved.")); store.play(TGHaptic.SUCCESS) }
        return saved
    }

    suspend fun setBirthday(date: LocalDate?, year: Boolean) {
        if (date == null) run { api.setBirthday(account = account) }
        else run { api.setBirthday(day = date.dayOfMonth, month = date.monthValue, year = if (year) date.year else Unset, account = account) }
    }

    suspend fun privacy(field: String, base: String) { run { api.setProfilePrivacy(field = field, base = base, account = account) } }

    suspend fun loadChannels() {
        if (channels != null) return
        val list = runCatching { api.myChannels(account = account) as? JSONArray }.getOrNull() ?: return
        if (current) channels = (0 until list.length()).mapNotNull { list.optJSONObject(it) }
    }

    suspend fun setChannel(id: String?) { run { api.setPersonalChannel(peer = id ?: Unset, account = account) } }

    suspend fun setAutomation(bot: String?): Boolean = run { api.setAutomation(username = bot ?: Unset, account = account) } != null

    /** A picture from the gallery or the camera, staged by the core, then your photo. */
    suspend fun pickPhoto(kind: String) {
        val chosen = try {
            TGAttachment.list(api.pickFiles(kind = kind)).map { it.key }
        } catch (error: Exception) {
            if (error is CancellationException) throw error
            store.showToast((error as? TGClientError.Core)?.message ?: store.t("Error"))
            return
        }
        val key = chosen.firstOrNull() ?: return
        val extra = chosen.drop(1)
        if (extra.isNotEmpty()) runCatching { api.discardFiles(keys = JSONArray(extra)) }
        if (run { api.setMyPhoto(key = key, account = account) } == null) runCatching { api.discardFiles(keys = JSONArray(listOf(key))) }
        else photoVersion++
    }

    suspend fun setEmojiPhoto(emoji: String, background: List<String>, sticker: Boolean = false): Boolean {
        val done = run {
            api.setEmojiPhoto(emoji = emoji, background = JSONArray(background), sticker = if (sticker) true else Unset, account = account)
        } != null
        if (done) photoVersion++
        return done
    }

    suspend fun deletePhoto() { if (run { api.deleteMyPhoto(account = account) } != null) photoVersion++ }

    /** «Who can see»: Everyone, Contacts only or Nobody (and whether it has exceptions). */
    fun base(field: String): Pair<String, Boolean>? {
        val rule = details?.optJSONObject("privacy")?.optJSONObject(field) ?: return null
        val base = if (rule.isNull("base")) return null else rule.optString("base")
        return base to rule.optBoolean("exceptions")
    }

    val birthday: LocalDate?
        get() {
            val value = details?.optJSONObject("birthday") ?: return null
            val day = value.optInt("day", 0).takeIf { it > 0 } ?: return null
            val month = value.optInt("month", 0).takeIf { it > 0 } ?: return null
            return runCatching { LocalDate.of(value.optInt("year", 0).takeIf { it > 0 } ?: 2000, month, day) }.getOrNull()
        }

    val birthdayHasYear get() = (details?.optJSONObject("birthday")?.optInt("year", 0) ?: 0) > 0

    fun record(key: String): JSONObject? = details?.optJSONObject(key)
}

private fun strings(items: JSONArray?): List<String> =
    items?.let { list -> (0 until list.length()).mapNotNull { list.opt(it) as? String } }.orEmpty()

private fun JSONObject.name(): String = if (isNull("name")) "" else optString("name")

/** «Edit profile», as Telegram: the photo and «Change photo», then each section with its note. */
@Composable
internal fun TGAccountEditScreen(store: TGStore, modern: Boolean, addAccount: () -> Unit, onGone: () -> Unit) {
    val theme = LocalTGTheme.current
    val model = remember { TGAccountEditModel(store) }
    // Access to one's own introduction and music does not depend on a Saved Messages list row.
    val owner = store.state.value.accounts.firstOrNull { it.key == model.accountKey }?.userId
    val own = remember(owner, model.accountKey) { owner?.let { TGProfileModel(store, it) } }
    var business by remember(own) { mutableStateOf<Boolean?>(null) }
    var intro by remember(own) { mutableStateOf(false) }
    LaunchedEffect(own) { own?.load() }
    val scope = rememberCoroutineScope()
    var photoMenu by remember { mutableStateOf(false) }
    var emoji by remember { mutableStateOf(false) }
    var removing by remember { mutableStateOf(false) }
    var birthday by remember { mutableStateOf(false) }
    var automation by remember { mutableStateOf(false) }
    // «Profile color»: Telegram Premium's «Profile / Name» screen (point 16), over this one.
    var styling by remember { mutableStateOf(false) }
    val t = store::t
    LaunchedEffect(model) { model.load() }
    Dialog(onDismissRequest = { if (!model.edited) onGone() },
        properties = DialogProperties(usePlatformDefaultWidth = false, dismissOnClickOutside = false)) {
        Column(Modifier.fillMaxSize().tgBackground(theme).imePadding()) {
            Row(Modifier.fillMaxWidth().padding(horizontal = 6.dp, vertical = 6.dp), verticalAlignment = Alignment.CenterVertically) {
                IconButton(onGone) { Icon(Icons.Filled.Close, t("Cancelar"), tint = theme.controlStrong) }
                Text(t("Edit profile"), style = theme.style(TGTextStyle.HEADLINE, bold = true, color = theme.title, brush = theme.titleBrush),
                    textAlign = theme.presentation.sheetAlign.orCentered, modifier = Modifier.weight(1f).tgHeading())
                if (model.busy) {
                    CircularProgressIndicator(color = theme.strong, strokeWidth = 2.dp, modifier = Modifier.padding(14.dp).size(20.dp))
                } else {
                    IconButton({ scope.launch { if (model.save()) onGone() } }, enabled = model.details != null && model.first.isNotBlank()) {
                        Icon(Icons.Filled.Check, t("Guardar"), tint = theme.controlStrong)
                    }
                }
            }
            if (model.details == null) {
                Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) { CircularProgressIndicator(color = theme.strong) }
                return@Column
            }
            Column(Modifier.weight(1f).verticalScroll(rememberScrollState()).padding(horizontal = 16.dp).padding(bottom = 32.dp),
                verticalArrangement = Arrangement.spacedBy(6.dp)) {
                // The photo and «Change photo».
                Column(Modifier.fillMaxWidth().padding(vertical = 12.dp), horizontalAlignment = Alignment.CenterHorizontally) {
                    TGAccountPortrait(store, model.accountKey, model.photoVersion, 96)
                    Box {
                        TextButton({ photoMenu = true }) { Text(t("Change photo"), style = theme.style(TGTextStyle.BODY, color = theme.controlStrong, brush = theme.controlStrongBrush)) }
                        TGPlainDropdown(photoMenu, { photoMenu = false }) {
                            item(t("Choose photo")) { scope.launch { model.pickPhoto("gallery") } }
                            item(t("Take photo")) { scope.launch { model.pickPhoto("camera") } }
                            item(t("Use an emoji")) { emoji = true }
                            if (model.details?.optBoolean("photo") == true) {
                                item(t("Remove photo"), danger = true) { removing = true }
                            }
                        }
                    }
                }
                TGEditSection(modern, t("Enter your name and add an optional profile photo.")) {
                    TGEditField(model.first, { model.first = it.take(TG_NAME_LIMIT) }, t("First name"))
                    TGEditDivider(modern)
                    TGEditField(model.last, { model.last = it.take(TG_NAME_LIMIT) }, t("Last name"))
                }
                TGEditSection(modern, null, { TGPrivacyNote(store, model, "about", "Bio", modern) }) {
                    TGEditField(model.about, { model.about = it.take(TG_BIO_LIMIT) }, t("Bio"), single = false)
                }
                TGEditSection(modern, null, { TGPrivacyNote(store, model, "birthday", "Birthday", modern) }) {
                    TGEditRow(modern, Icons.Filled.DateRange, Color(0xFF2F8CF5), t("Birthday"), birthdayText(store, model), open = { birthday = true })
                }
                TGEditSection(modern, t("Add a bot to reply to messages on your behalf.")) {
                    val phone = model.text("phone")
                    TGEditRow(modern, Icons.Filled.Phone, Color(0xFF35C759), t("Number"), if (phone.isEmpty()) "" else "+$phone", null)
                    TGEditDivider(modern)
                    Row(Modifier.fillMaxWidth().heightIn(min = 48.dp), verticalAlignment = Alignment.CenterVertically) {
                        TGEditTile(modern, null, Color(0xFF6E6CF5), "@")
                        Text(t("Username"), style = theme.style(TGTextStyle.BODY), modifier = Modifier.padding(end = 12.dp))
                        Text("@", style = theme.style(TGTextStyle.BODY, color = theme.muted))
                        BasicTextField(model.username, { value -> model.username = value.trim().trimStart('@').take(TG_USERNAME_LIMIT) },
                            singleLine = true, textStyle = theme.style(TGTextStyle.BODY, color = theme.muted),
                            cursorBrush = SolidColor(theme.strong), modifier = Modifier.weight(1f),
                            keyboardOptions = KeyboardOptions(capitalization = KeyboardCapitalization.None, autoCorrectEnabled = false))
                    }
                    TGEditDivider(modern)
                    TGEditRow(modern, Icons.Filled.Create, Color(0xFF32ADE6), t("Profile color"), "", { styling = true }) {
                        val record = model.record("profile_style")
                        val colours = strings(record?.optJSONArray("colors")).ifEmpty {
                            record?.takeIf { !it.isNull("color") }?.optInt("color")?.let { model.palette("profile_colors", it) }.orEmpty()
                        }
                        TGSwatch(colours, 26.dp, chosen = false, round = modern)
                    }
                    TGEditDivider(modern)
                    TGChannelRow(store, model, modern)
                    TGEditDivider(modern)
                    if (own != null) {
                        val profile = own.profile
                        if (profile?.isSelf == true && profile.premium) {
                            TGEditRow(modern, Icons.Filled.Create, Color(0xFF32ADE6), t("Business introduction"),
                                profile.businessIntro?.optString("title").orEmpty(), open = { intro = true })
                            TGEditDivider(modern)
                            TGEditRow(modern, Icons.Filled.DateRange, Color(0xFF2F8CF5), t("Business hours"), "", open = { business = true })
                            TGEditDivider(modern)
                            TGEditRow(modern, Icons.Filled.LocationOn, Color(0xFF32ADE6), t("Business location"), "", open = { business = false })
                            TGEditDivider(modern)
                        }
                        TGAddProfileMusic(own, modern)
                        TGEditDivider(modern)
                        profile?.savedMusic?.let { song ->
                            TGTrackRow(store, song) { own.playingMusic = song }
                            TGEditDivider(modern)
                        }
                    }
                    val bot = model.record("automation")?.name().orEmpty()
                    TGEditRow(modern, Icons.Filled.Build, Color(0xFFAF52DE), t("Chat automation"), bot.ifEmpty { t("Off") }, open = { automation = true })
                }
                TGEditSection(modern, null) {
                    TextButton({ onGone(); addAccount() }, Modifier.fillMaxWidth()) {
                        Text(t("Add another account"), style = theme.style(TGTextStyle.BODY, color = theme.controlStrong, brush = theme.controlStrongBrush))
                    }
                }
            }
        }
    }
    if (emoji) TGEmojiPhotoBuilder(store, model, modern) { emoji = false }
    if (birthday) TGBirthdayPicker(store, model) { birthday = false }
    if (automation) TGAutomationDialog(store, model) { automation = false }
    if (own != null) {
        own.playingMusic?.let { song -> TGProfilePlayer(own, song, modern) { own.playingMusic = null } }
        business?.let { TGBusinessEditor(own, it, modern) { business = null } }
        if (intro) own.profile?.let { TGIntroEditor(own, it, modern) { intro = false } }
    }
    if (styling) {
        val close = { styling = false; scope.launch { model.load() }; Unit }
        Dialog(close, DialogProperties(usePlatformDefaultWidth = false)) { TGProfileStyleScreen(store, modern, "profile_color", close) }
    }
    if (removing) {
        AlertDialog({ removing = false }, confirmButton = {
            TextButton({ removing = false; scope.launch { model.deletePhoto() } }) { Text(t("Remove photo"), color = theme.danger) }
        }, dismissButton = { TextButton({ removing = false }) { Text(t("Cancelar")) } }, text = { Text(t("Remove photo")) })
    }
}

/** A group of rows with Telegram's note under it: rounded in Moderno, framed in Clásico. */
@Composable
internal fun TGEditSection(modern: Boolean, note: String?, footer: (@Composable () -> Unit)? = null, content: @Composable ColumnScope.() -> Unit) {
    val theme = LocalTGTheme.current
    val shape = if (modern) RoundedCornerShape(12.dp) else RectangleShape
    Column(Modifier.padding(top = 10.dp)) {
        Column(Modifier.fillMaxWidth().clip(shape).background(theme.fill(theme.panel))
            .then(if (modern) Modifier else Modifier.border(1.dp, theme.line, shape)).padding(horizontal = 14.dp, vertical = 2.dp),
            content = content)
        if (note != null) Text(note, style = theme.style(TGTextStyle.FOOTNOTE, color = theme.muted), modifier = Modifier.padding(horizontal = 14.dp, vertical = 6.dp))
        if (footer != null) Box(Modifier.padding(horizontal = 14.dp, vertical = 6.dp)) { footer() }
    }
}

@Composable
internal fun TGEditDivider(modern: Boolean) {
    val theme = LocalTGTheme.current
    Box(Modifier.fillMaxWidth().padding(start = if (modern) 44.dp else 0.dp).size(height = 1.dp, width = 0.dp).background(theme.line.copy(alpha = 0.6f)))
}

@Composable
internal fun TGEditField(value: String, change: (String) -> Unit, placeholder: String, single: Boolean = true) {
    val theme = LocalTGTheme.current
    Box(Modifier.fillMaxWidth().heightIn(min = 48.dp), contentAlignment = Alignment.CenterStart) {
        if (value.isEmpty()) Text(placeholder, style = theme.style(TGTextStyle.BODY, color = theme.muted))
        BasicTextField(value, change, singleLine = single, maxLines = if (single) 1 else 6, textStyle = theme.style(TGTextStyle.BODY),
            cursorBrush = SolidColor(theme.strong), modifier = Modifier.fillMaxWidth().padding(vertical = 12.dp)
                .semantics { contentDescription = placeholder })
    }
}

/** The coloured square of a Moderno row (Telegram's), its symbol or a letter. */
@Composable
internal fun TGEditTile(modern: Boolean, symbol: ImageVector?, tint: Color, letter: String = "") {
    if (!modern) return
    Box(Modifier.padding(end = 12.dp).size(30.dp).clip(RoundedCornerShape(7.dp)).background(tint).semantics { hideFromAccessibility() },
        contentAlignment = Alignment.Center) {
        if (symbol != null) Icon(symbol, null, tint = Color.White, modifier = Modifier.size(18.dp))
        else Text(letter, style = LocalTGTheme.current.style(TGTextStyle.SUBHEADLINE, bold = true, color = Color.White))
    }
}

@Composable
private fun TGEditRow(modern: Boolean, symbol: ImageVector, tint: Color, title: String, value: String, open: (() -> Unit)?,
                      trailing: (@Composable () -> Unit)? = null) {
    val theme = LocalTGTheme.current
    Row(Modifier.fillMaxWidth().heightIn(min = 48.dp).then(if (open != null) Modifier.clickable(role = Role.Button, onClick = open) else Modifier),
        verticalAlignment = Alignment.CenterVertically) {
        TGEditTile(modern, symbol, tint)
        Text(title, style = theme.style(TGTextStyle.BODY), maxLines = 1, modifier = Modifier.padding(end = 12.dp))
        Spacer(Modifier.weight(1f))
        if (value.isNotEmpty()) Text(value, style = theme.style(TGTextStyle.BODY, color = theme.muted), maxLines = 1, overflow = TextOverflow.Ellipsis)
        trailing?.invoke()
    }
}

/** «Everyone can see your bio. Change ›», with the three choices behind «Change». */
@Composable
private fun TGPrivacyNote(store: TGStore, model: TGAccountEditModel, field: String, subject: String, modern: Boolean) {
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    var open by remember { mutableStateOf(false) }
    val current = model.base(field)
    // Whole sentences: in many languages «your» changes with what it is about.
    val bio = subject == "Bio"
    val who = when (current?.first) {
        "Contacts only" -> store.t(if (bio) "Only your contacts can see your bio." else "Only your contacts can see your birthday.")
        "Nobody" -> store.t(if (bio) "Nobody can see your bio." else "Nobody can see your birthday.")
        else -> store.t(if (bio) "Everyone can see your bio." else "Everyone can see your birthday.")
    } + if (current?.second == true) " " + store.t("(with exceptions)") else ""
    Row(verticalAlignment = Alignment.CenterVertically) {
        Text(who, style = theme.style(TGTextStyle.FOOTNOTE, color = theme.muted), modifier = Modifier.weight(1f, fill = false))
        Box {
            Text(" " + store.t("Change") + " ›", style = theme.style(TGTextStyle.FOOTNOTE, color = if (modern) theme.controlStrong else theme.strong),
                modifier = Modifier.clickable(enabled = current != null, role = Role.Button) { open = true })
            TGPlainDropdown(open, { open = false }) {
                TG_PROFILE_PRIVACY_BASES.forEach { base ->
                    item(store.t(base), checked = current?.first == base) { scope.launch { model.privacy(field, base) } }
                }
            }
        }
    }
}

/** «Personal channel»: one of your public channels, or none. */
@Composable
private fun TGChannelRow(store: TGStore, model: TGAccountEditModel, modern: Boolean) {
    val scope = rememberCoroutineScope()
    var open by remember { mutableStateOf(false) }
    val channel = model.record("personal_channel")?.name().orEmpty()
    Box {
        TGEditRow(modern, Icons.Filled.List, Color(0xFFFF9500), store.t("Personal channel"), channel.ifEmpty { store.t("Add") }, {
            open = true
            scope.launch { model.loadChannels() }
        })
        TGPlainDropdown(open, { open = false }) {
            val list = model.channels
            when {
                list == null -> item(store.t("Cargando..."), enabled = false) {}
                list.isEmpty() -> item(store.t("You have no public channels"), enabled = false) {}
                else -> list.forEach { entry ->
                    item(entry.name()) {
                        scope.launch { model.setChannel(if (entry.isNull("id")) null else entry.optString("id")) }
                    }
                }
            }
            if (channel.isNotEmpty()) {
                item(store.t("Remove"), danger = true) { scope.launch { model.setChannel(null) } }
            }
        }
    }
}

private fun birthdayText(store: TGStore, model: TGAccountEditModel): String {
    val date = model.birthday ?: return store.t("Add")
    // 5.1: in the app's language, and the day and month in that language's order (not always «d MMM»).
    val locale = tgLocale(store.state.value.language)
    return if (model.birthdayHasYear) date.format(DateTimeFormatter.ofLocalizedDate(FormatStyle.MEDIUM).withLocale(locale))
    else date.format(runCatching { DateTimeFormatter.ofPattern(android.text.format.DateFormat.getBestDateTimePattern(locale, "dMMM"), locale) }
        .getOrElse { DateTimeFormatter.ofPattern("d MMM", locale) })
}

/** «Birthday»: the date, with or without the year, or «Remove birthday». */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun TGBirthdayPicker(store: TGStore, model: TGAccountEditModel, onGone: () -> Unit) {
    val scope = rememberCoroutineScope()
    val start = model.birthday ?: LocalDate.now().minusYears(20)
    // 5.1: a birthday cannot be in the future (Telegram refuses it after the picker has closed).
    val state = rememberDatePickerState(start.atStartOfDay(ZoneOffset.UTC).toInstant().toEpochMilli(),
        selectableDates = object : SelectableDates {
            override fun isSelectableDate(utcTimeMillis: Long) = utcTimeMillis <= System.currentTimeMillis()
        })
    var year by remember { mutableStateOf(model.birthday == null || model.birthdayHasYear) }
    DatePickerDialog(onGone, confirmButton = {
        TextButton({
            val millis = state.selectedDateMillis ?: return@TextButton
            onGone()
            scope.launch { model.setBirthday(Instant.ofEpochMilli(millis).atZone(ZoneOffset.UTC).toLocalDate(), year) }
        }) { Text(store.t("Guardar")) }
    }, dismissButton = {
        Row {
            if (model.birthday != null) TextButton({ onGone(); scope.launch { model.setBirthday(null, false) } }) {
                Text(store.t("Remove birthday"), color = LocalTGTheme.current.danger)
            }
            TextButton(onGone) { Text(store.t("Cancelar")) }
        }
    }) {
        DatePicker(state)
        Row(Modifier.fillMaxWidth().padding(horizontal = 24.dp, vertical = 8.dp), verticalAlignment = Alignment.CenterVertically) {
            Text(store.t("Show the year"), modifier = Modifier.weight(1f))
            Switch(year, { year = it })
        }
    }
}

/** «Chat automation»: the bot that replies on your behalf, or none (Telegram Business; Telegram says when not). */
@Composable
private fun TGAutomationDialog(store: TGStore, model: TGAccountEditModel, onGone: () -> Unit) {
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    var bot by remember { mutableStateOf("") }
    val current = model.record("automation")
    AlertDialog(onGone, title = { Text(store.t("Chat automation")) }, text = {
        Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
            if (current != null) {
                val handle = if (current.isNull("username")) "" else current.optString("username")
                Text(current.name() + if (handle.isEmpty()) "" else "  @$handle")
                TextButton({ scope.launch { if (model.setAutomation(null)) onGone() } }) { Text(store.t("Remove bot"), color = theme.danger) }
            }
            Box(Modifier.fillMaxWidth().border(1.dp, theme.line, RoundedCornerShape(8.dp)).padding(horizontal = 10.dp)) {
                TGEditField(bot, { bot = it.trim().trimStart('@').take(TG_USERNAME_LIMIT) }, store.t("Bot username"))
            }
            Text(store.t("Add a bot to reply to messages on your behalf."), style = theme.style(TGTextStyle.FOOTNOTE, color = theme.muted))
        }
    }, confirmButton = {
        TextButton({ scope.launch { if (model.setAutomation(bot)) onGone() } }, enabled = !model.busy && bot.length >= TG_BOT_MINIMUM) {
            Text(store.t("Guardar"))
        }
    }, dismissButton = { TextButton(onGone) { Text(store.t("Cancelar")) } })
}

/** The account's photo from /account-avatar, over a neutral circle while it loads or when there is none. */
@Composable
internal fun TGAccountPortrait(store: TGStore, account: String, version: Int, side: Int) {
    val photo by produceState<ImageBitmap?>(null, account, version, LocalTGResourceKey.current) {
        value = withContext(Dispatchers.IO) {
            runCatching {
                val url = java.net.URI(store.client.resource("/account-avatar", mapOf("account" to account, "v" to version.toString()))).toURL()
                (url.openConnection() as java.net.HttpURLConnection).run {
                    connectTimeout = 5_000
                    readTimeout = 15_000
                    try {
                        if (responseCode == 200) inputStream.use { BitmapFactory.decodeStream(it) }?.asImageBitmap() else null
                    } finally {
                        disconnect()
                    }
                }
            }.getOrNull()
        }
    }
    val image = photo
    Box(Modifier.size(side.dp).clip(CircleShape)
        .then(if (image == null) Modifier.background(Brush.verticalGradient(listOf(Color(0xFFB0B0B5), Color(0xFF8E8E93)))) else Modifier)
        .semantics { hideFromAccessibility() }, contentAlignment = Alignment.Center) {
        if (image != null) Image(image, null, contentScale = ContentScale.Crop, modifier = Modifier.fillMaxSize())
        else Icon(Icons.Filled.Person, null, tint = Color.White, modifier = Modifier.size((side * 0.55f).dp))
    }
}

/** «Use an emoji»: an emoji or sticker over one of Telegram's gradients, previewed as the photo will look. */
@OptIn(ExperimentalMaterial3Api::class, ExperimentalLayoutApi::class)
@Composable
private fun TGEmojiPhotoBuilder(store: TGStore, model: TGAccountEditModel, modern: Boolean, onGone: () -> Unit) {
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    var backgrounds by remember { mutableStateOf<List<List<String>>>(emptyList()) }
    var emoji by remember { mutableStateOf<List<TGStickerDoc>>(emptyList()) }
    var background by remember { mutableIntStateOf(0) }
    var chosen by remember { mutableStateOf<String?>(null) }
    var more by remember { mutableStateOf(false) }
    // 4.1: Telegram's second tab, stickers over the same gradients (gifts have no such photo in Telegram).
    var stickersTab by remember { mutableStateOf(false) }
    var stickers by remember { mutableStateOf<List<TGStickerDoc>>(emptyList()) }
    var stickersLoaded by remember { mutableStateOf(false) }
    // 5.1: a failed load of the custom emoji left the spinner under the grid turning for ever.
    var emojiLoaded by remember { mutableStateOf(false) }
    // What is chosen is a sticker (it goes with its pack), not a custom emoji.
    var chosenSticker by remember { mutableStateOf(false) }
    LaunchedEffect(stickersTab) {
        // The recent stickers, as the tab of Telegram's builder; the rest come from «More».
        if (!stickersTab || stickersLoaded) return@LaunchedEffect
        runCatching { store.client.api.stickerDocuments() }.getOrNull()?.let { list ->
            stickers = TGStickerDoc.list(list).filter { it.docId != null }
        }
        stickersLoaded = true
    }
    LaunchedEffect(Unit) {
        runCatching { store.client.api.emojiPhotoOptions() as? JSONObject }.getOrNull()?.optJSONArray("backgrounds")?.let { list ->
            backgrounds = (0 until list.length()).map { strings(list.optJSONArray(it)) }
        }
        runCatching { store.client.api.emojiPhotoEmoji(account = store.state.value.account ?: Unset) }.getOrNull()?.let { list ->
            emoji = TGStickerDoc.list(list).filter { it.docId != null }
            if (chosen == null) chosen = emoji.firstOrNull()?.docId
        }
        emojiLoaded = true
    }
    // 5.1: a background of a single colour crashed the builder (a gradient needs two); it is used twice.
    val gradient = { colours: List<String> ->
        Brush.linearGradient(colours.ifEmpty { listOf("#5a7fff", "#2ca0f2") }.let { if (it.size == 1) it + it else it }.map { TGTheme.hex(it) })
    }
    Dialog(onGone, DialogProperties(usePlatformDefaultWidth = false)) {
        Column(Modifier.fillMaxSize().tgBackground(theme)) {
            Row(Modifier.fillMaxWidth().padding(6.dp), verticalAlignment = Alignment.CenterVertically) {
                TextButton(onGone) { Text(store.t("Cancelar"), color = theme.controlStrong) }
                Text(store.t("Use an emoji"), style = theme.style(TGTextStyle.HEADLINE, bold = true, color = theme.title, brush = theme.titleBrush),
                    textAlign = theme.presentation.sheetAlign.orCentered, modifier = Modifier.weight(1f).tgHeading())
                // 5.1: without the backgrounds (their load failed) «Set» looked ready and did nothing.
                TextButton({
                    val id = chosen ?: return@TextButton
                    val colours = backgrounds.getOrNull(background) ?: return@TextButton
                    val sticker = chosenSticker
                    scope.launch { if (model.setEmojiPhoto(id, colours, sticker)) onGone() }
                }, enabled = chosen != null && !model.busy && backgrounds.getOrNull(background) != null) {
                    Text(store.t("Set"), color = theme.controlStrong)
                }
            }
            val side = if (stickersTab) 64.dp else 52.dp
            val shown = (if (stickersTab) stickers else emoji).filter { it.docId != null }
            // 4.3: a lazy grid, as the list now holds every custom emoji pack of the account (point 6), with the
            // preview, backgrounds and tabs as full-width rows above it.
            LazyVerticalGrid(GridCells.Adaptive(side + 8.dp), Modifier.weight(1f).fillMaxWidth(),
                contentPadding = PaddingValues(horizontal = 16.dp, vertical = 12.dp),
                horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                item(span = { GridItemSpan(maxLineSpan) }) {
                    Column(horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(18.dp),
                        modifier = Modifier.padding(bottom = 6.dp)) {
                        Box(Modifier.size(150.dp).clip(CircleShape).background(gradient(backgrounds.getOrNull(background).orEmpty())),
                            contentAlignment = Alignment.Center) {
                            val doc = (emoji + stickers).firstOrNull { it.docId == chosen }
                            chosen?.let { TGStickerImage(store, it, doc?.emoji.orEmpty(), 100.dp) }
                        }
                        Row(Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()),
                            horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                            backgrounds.forEachIndexed { index, colours ->
                                Box(Modifier.size(48.dp).clip(CircleShape)
                                    .then(if (index == background) Modifier.border(3.dp, theme.strong, CircleShape) else Modifier)
                                    .clickable(role = Role.Button) { background = index }
                                    .semantics { contentDescription = store.t("Background") + " ${index + 1}"; selected = index == background }
                                    .padding(5.dp).clip(CircleShape).background(gradient(colours)))
                            }
                        }
                        // «Custom emoji» | «Stickers», as the segmented control of the stickers sheet.
                        Row(Modifier.fillMaxWidth().clip(RoundedCornerShape(10.dp))
                            .background(theme.text.copy(alpha = 0.08f)).padding(2.dp)) {
                            listOf(false to "Custom emoji", true to "Stickers").forEach { (tab, label) ->
                                val on = stickersTab == tab
                                Box(Modifier.weight(1f).clip(RoundedCornerShape(8.dp))
                                    .background(if (on) theme.background else Color.Transparent)
                                    .clickable(role = Role.Tab) { stickersTab = tab }.semantics { selected = on }
                                    .padding(vertical = 7.dp), contentAlignment = Alignment.Center) {
                                    Text(store.t(label), style = theme.style(TGTextStyle.FOOTNOTE, bold = on, color = theme.text, brush = theme.textBrush))
                                }
                            }
                        }
                    }
                }
                items(shown, key = { (if (stickersTab) "s" else "e") + it.docId }) { doc ->
                    val id = doc.docId!!
                    Box(Modifier.size(side).clip(RoundedCornerShape(10.dp))
                        .background(if (chosen == id) theme.strong.copy(alpha = 0.25f) else Color.Transparent)
                        .clickable(role = Role.Button) { chosen = id; chosenSticker = stickersTab }
                        .semantics { selected = chosen == id; contentDescription = doc.emoji },
                        contentAlignment = Alignment.Center) { TGStickerImage(store, id, doc.emoji, side - 8.dp) }
                }
                item(span = { GridItemSpan(maxLineSpan) }) {
                    Column(horizontalAlignment = Alignment.CenterHorizontally) {
                        TextButton({ more = true }) {
                            Text(store.t(if (stickersTab) "More" else "More emoji"), color = theme.controlStrong)
                        }
                        if (if (stickersTab) !stickersLoaded else !emojiLoaded) CircularProgressIndicator(color = theme.strong)
                        Spacer(Modifier.size(24.dp))
                    }
                }
            }
        }
        if (more) {
            val sheet = rememberModalBottomSheetState(skipPartiallyExpanded = !modern)
            val then: (() -> Unit) -> Unit = { after ->
                scope.launch { sheet.hide() }.invokeOnCompletion { more = false; after() }
            }
            val sticker = stickersTab
            TGStickerSheet(store, sheet, modern, TGMessageTool.Stickers(custom = !sticker), then, { work -> store.launch(work) },
                { more = false }, pick = { id -> chosen = id; chosenSticker = sticker }, pickTitle = store.t("Use an emoji"))
        }
    }
}
