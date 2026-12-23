// Telegram's notification library, shared by both Android layouts.
package org.tgas.nativeui

import android.app.NotificationManager
import android.content.ContentResolver
import android.content.Context
import android.content.Intent
import android.media.AudioAttributes
import android.media.MediaDataSource
import android.media.MediaPlayer
import android.net.Uri
import android.os.Build
import android.provider.OpenableColumns
import android.provider.Settings
import android.util.Base64
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.clickable
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.ui.platform.LocalView
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import androidx.lifecycle.findViewTreeLifecycleOwner
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Check
import androidx.compose.material.icons.filled.Delete
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.*
import org.json.JSONObject
import java.io.ByteArrayOutputStream

/** No preview file survives a dismissal or an account switch. */
private class TGToneSource(private val bytes: ByteArray) : MediaDataSource() {
    override fun getSize() = bytes.size.toLong()
    override fun close() {}
    override fun readAt(position: Long, buffer: ByteArray, offset: Int, size: Int): Int {
        if (position < 0 || position >= bytes.size) return -1
        val count = minOf(size, bytes.size - position.toInt())
        bytes.copyInto(buffer, offset, position.toInt(), position.toInt() + count)
        return count
    }
}

private class TGToneTooLarge : Exception()

/** Document providers can omit or misreport the size. Bound the stream itself. */
private suspend fun ContentResolver.readTone(uri: Uri, limit: Int): Pair<String, String> = withContext(Dispatchers.IO) {
    val displayName = query(uri, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)?.use {
        if (it.moveToFirst()) it.getString(0) else null
    }?.substringAfterLast('/')?.takeIf { it.isNotBlank() }
    val suffix = when (getType(uri)) {
        "audio/ogg" -> "ogg"
        "audio/opus" -> "opus"
        "audio/mp4", "audio/x-m4a" -> "m4a"
        "audio/wav", "audio/x-wav" -> "wav"
        else -> "mp3"
    }
    val name = displayName?.takeIf { '.' in it } ?: "audio.$suffix"
    val bytes = ByteArrayOutputStream()
    requireNotNull(openInputStream(uri)).use { input ->
        val buffer = ByteArray(8192)
        while (true) {
            ensureActive()
            val n = input.read(buffer)
            if (n < 0) break
            if (bytes.size() + n > limit) throw TGToneTooLarge()
            bytes.write(buffer, 0, n)
        }
    }
    name to Base64.encodeToString(bytes.toByteArray(), Base64.NO_WRAP)
}

/** Honor the channel the system already owns. Before the first message there may only be an app page. */
private fun Context.openMessageSoundSettings(): Boolean {
    fun open(intent: Intent) = runCatching { startActivity(intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)) }.isSuccess
    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
        val messages = runCatching { getSystemService(NotificationManager::class.java)?.getNotificationChannel("messages") }.getOrNull()
        if (messages != null && open(Intent(Settings.ACTION_CHANNEL_NOTIFICATION_SETTINGS)
                .putExtra(Settings.EXTRA_APP_PACKAGE, packageName).putExtra(Settings.EXTRA_CHANNEL_ID, messages.id))) return true
        if (open(Intent(Settings.ACTION_APP_NOTIFICATION_SETTINGS).putExtra(Settings.EXTRA_APP_PACKAGE, packageName))) return true
    }
    return open(Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.fromParts("package", packageName, null)))
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
internal fun TGToneLibrary(
    store: TGStore, modern: Boolean, gone: () -> Unit, selected: String? = null,
    onCatalog: (List<TGRingtone>) -> Unit = {}, choose: ((String) -> Unit)? = null,
) {
    val origin = remember { store.notifications.state.value }
    val owner = origin.account ?: return
    val visit = remember { store.state.value.revision }
    val api = remember(owner) { store.client.forAccount(owner).api }
    fun current() = store.state.value.let { it.account == owner && !it.locked && it.revision == visit } &&
        origin.sheet != null && store.notifications.state.value === origin
    val t = store::t
    val theme = LocalTGTheme.current
    val context = LocalContext.current
    val resolver = context.contentResolver
    val scope = rememberCoroutineScope()
    var revision by remember { mutableIntStateOf(0) }
    var tones by remember { mutableStateOf<List<TGRingtone>?>(null) }
    var maxBytes by remember { mutableIntStateOf(0) }
    var maxSeconds by remember { mutableIntStateOf(0) }
    var maxCount by remember { mutableIntStateOf(0) }
    var error by remember { mutableStateOf<String?>(null) }
    var busy by remember { mutableStateOf(false) }
    var playing by remember { mutableStateOf<String?>(null) }
    var removing by remember { mutableStateOf<TGRingtone?>(null) }
    fun report(e: Exception) {
        if (e is CancellationException) throw e
        if (current()) error = when (e) {
            is TGToneTooLarge -> t("This audio file is too large.")
            is TGClientError.Core -> e.message
            else -> t("Error")
        }
    }
    LaunchedEffect(revision) {
        if (!current()) return@LaunchedEffect
        error = null
        try {
            val result = api.toneLibrary(owner) as JSONObject
            if (!current()) return@LaunchedEffect
            maxBytes = result.getInt("max_size")
            maxSeconds = result.getInt("max_duration")
            maxCount = result.getInt("max_count")
            val items = result.getJSONArray("items")
            val rows = List(items.length()) { i ->
                val row = items.getJSONObject(i)
                TGRingtone(row.getString("id"), row.getString("title"))
            }.distinctBy { it.id }
            tones = rows
            onCatalog(rows)
        } catch (e: Exception) { report(e) }
    }
    val life = LocalView.current.findViewTreeLifecycleOwner()?.lifecycle
    LaunchedEffect(playing, life) {
        val id = playing ?: return@LaunchedEffect
        // Unlike music, a notification sample belongs only to the visible picker.
        // Cancellation must also release an already prepared player when frames are paused.
        val playback = coroutineContext.job
        val observer = LifecycleEventObserver { _, event ->
            if (event == Lifecycle.Event.ON_STOP) {
                if (playing == id) playing = null
                playback.cancel()
            }
        }
        var player: MediaPlayer? = null
        try {
            if (life != null && !life.currentState.isAtLeast(Lifecycle.State.STARTED)) {
                playing = null
                return@LaunchedEffect
            }
            life?.addObserver(observer)
            val data = api.tonePreview(owner, id) as JSONObject
            val bytes = withContext(Dispatchers.Default) { Base64.decode(data.getString("base64"), Base64.DEFAULT) }
            if (!current() || playing != id) return@LaunchedEffect
            player = MediaPlayer()
            player.setAudioAttributes(AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_MEDIA).build())
            player.setDataSource(TGToneSource(bytes))
            player.setOnPreparedListener { prepared ->
                if (isActive && playing == id && current()) {
                    try { prepared.start() }
                    catch (_: IllegalStateException) { playing = null; error = t("Could not play this sound.") }
                }
            }
            player.setOnCompletionListener { if (isActive && playing == id) playing = null }
            player.setOnErrorListener { _, _, _ ->
                if (isActive && playing == id) { playing = null; error = t("Could not play this sound.") }
                true
            }
            player.prepareAsync()
            awaitCancellation()
        } catch (e: Exception) {
            if (e is CancellationException) throw e
            if (playing == id) { playing = null; error = t("Could not play this sound.") }
        } finally {
            life?.removeObserver(observer)
            player?.release()
        }
    }
    fun change(work: suspend () -> Any?) {
        if (busy || !current()) return
        busy = true
        playing = null
        error = null
        scope.launch {
            try {
                check(work() == true)
                if (current()) { tones = null; revision++ }
            } catch (e: Exception) { report(e) }
            finally { busy = false }
        }
    }
    val picker = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
        if (uri != null && maxBytes > 0) change {
            val (filename, data) = resolver.readTone(uri, maxBytes)
            if (current()) api.toneChange(owner, "upload", filename = filename, data = data) else false
        }
    }
    val close = { if (!busy && current()) gone() }
    val sheet = rememberModalBottomSheetState(skipPartiallyExpanded = true, confirmValueChange = { !busy })
    val title = t(if (choose == null) "Notification sounds" else "Select a sound")
    val content: @Composable ColumnScope.() -> Unit = {
        val rows = tones
        if (busy || (rows == null && error == null)) LinearProgressIndicator(Modifier.fillMaxWidth())
        error?.let {
            Text(it, color = theme.danger)
            if (rows == null) TGComposeButton(t("Retry"), modern, { revision++ })
        }
        if (rows != null) {
            Text(t("Notification sound limits") + " · $maxSeconds s · ${maxBytes / 1024} KiB · ${rows.size}/$maxCount",
                style = if (modern) theme.style(TGTextStyle.FOOTNOTE, color = theme.secondary, brush = theme.secondaryBrush) else theme.small(0.85f, theme.muted))
            if (rows.size >= maxCount) Text(t("Sound limit reached."), color = theme.danger)
            else TGComposeButton(t("Upload sound"), modern, { playing = null; picker.launch(arrayOf("audio/*")) }, enabled = !busy)
            if (rows.isEmpty()) Text(t("No notification sounds yet."), color = theme.muted)
            LazyColumn((if (modern) Modifier else Modifier.weight(1f, fill = false)).tgSheetCap(0.65f).fillMaxWidth()) {
                items(rows, key = { it.id }) { row ->
                    val active = playing == row.id
                    val play = { playing = if (active) null else row.id }
                    Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                        IconButton(play, enabled = !busy) {
                            Icon(if (active) TGModernIcons.Pause else TGModernIcons.Play,
                                t(if (active) "Stop playback" else "Play sound") + " " + row.title, tint = theme.controlStrong)
                        }
                        Text(row.title, modifier = Modifier.weight(1f).clickable(enabled = !busy) {
                            if (choose == null) play() else { choose(row.id); gone() }
                        }.padding(vertical = 14.dp), maxLines = 2, overflow = TextOverflow.Ellipsis,
                            style = if (modern) theme.style(TGTextStyle.BODY) else theme.small(0.95f, theme.text, brush = theme.textBrush))
                        if (selected == row.id) Icon(Icons.Filled.Check, t("Use this sound"), tint = theme.controlStrong)
                        IconButton({ playing = null; removing = row }, enabled = !busy) {
                            Icon(Icons.Filled.Delete, t("Remove sound") + " " + row.title, tint = theme.danger)
                        }
                    }
                }
            }
        }
        Text(t("Your system may use its own sound for some notifications."),
            style = if (modern) theme.style(TGTextStyle.FOOTNOTE, color = theme.secondary, brush = theme.secondaryBrush) else theme.small(0.85f, theme.muted))
        TGComposeButton(t("System notification settings"), modern, {
            playing = null
            if (!context.openMessageSoundSettings()) error = t("No disponible")
        }, enabled = !busy)
        if (!modern) TGSheetItem(t("Cerrar"), onClick = close)
    }
    if (modern) TGToolModernSheet(sheet, title, t("Cerrar"), close, close) {
        // The inner list stays height-bounded by tgSheetCap. Let the header and footer
        // scroll as well when large text or a short window leaves no room for tones.
        Column(Modifier.fillMaxWidth().verticalScroll(rememberScrollState()).padding(horizontal = 16.dp, vertical = 6.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp), content = content)
    }
    else TGSheet(close, sheet, title, content)
    removing?.let { row ->
        TGSettingQuestion(store, modern, t("Remove this notification sound from your Telegram account?") + " " + row.title, true,
            { change { api.toneChange(owner, "remove", tone = row.id) } }, { removing = null })
    }
}
