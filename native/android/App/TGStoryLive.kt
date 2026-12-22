package org.tgas.nativeui

import android.Manifest
import android.content.ClipData
import android.content.ClipboardManager
import android.content.pm.PackageManager
import android.os.Build
import android.os.PersistableBundle
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Delete
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp

@Composable
internal fun TGStoryLiveSetup(s: TGStoryStudio, policy: TGStoryPolicy, valid: Boolean) {
    val context = LocalContext.current
    val theme = LocalTGTheme.current
    val t = s.t
    val calls by s.store.calls.state.collectAsState()
    val camera = policy.record.optBoolean("live") && s.store.calls.featureOn
    val relay = policy.record.optBoolean("rtmp")
    val free = calls.call == null && calls.group == null
    val wanted = arrayOf(Manifest.permission.CAMERA, Manifest.permission.RECORD_AUDIO)
    val ask = rememberLauncherForActivityResult(ActivityResultContracts.RequestMultiplePermissions()) { result ->
        // Never start from a permission callback. A new user confirmation must be visible first.
        if (s.current() && s.stream && !s.external) {
            when {
                result[Manifest.permission.CAMERA] != true -> s.error = t("Allow camera access in Settings.")
                result[Manifest.permission.RECORD_AUDIO] != true -> s.error = t("Allow microphone access in Settings.")
                else -> s.modal = "start"
            }
        }
    }
    if (!camera && !relay) {
        Text(t("Live stream unavailable."), color = theme.danger)
        return
    }
    LaunchedEffect(camera, relay) {
        if (!camera) s.external = relay
        if (!relay) { s.external = false; s.streamKey = null }
    }
    TGStoryCommentSettings(s)
    if (relay) TGComposeToggle(t("Stream with another app"), s.external, {
        s.external = it
        s.streamKey = null
    }, s.modern, enabled = camera)
    if (s.external) {
        val key = s.streamKey
        if (key == null) TGComposeButton(t("Stream key"), s.modern, { s.live("rtmp") }, enabled = relay && policy.allowed)
        else {
            var show by remember(key) { mutableStateOf(false) }
            Text(t("Anyone with the stream key can broadcast. Keep it private."), color = theme.danger)
            for ((field, label) in listOf("url" to "Stream URL", "key" to "Stream key")) {
                val value = key.optString(field)
                Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                    Text(t(label), Modifier.weight(1f), color = theme.strong)
                    TGComposeButton(t("Copy"), s.modern, {
                        runCatching {
                            val data = ClipData.newPlainText(t(label), value)
                            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.N)
                                data.description.extras = PersistableBundle().apply { putBoolean("android.content.extra.IS_SENSITIVE", true) }
                            context.getSystemService(ClipboardManager::class.java).setPrimaryClip(data)
                        }.onSuccess { s.store.showToast(t("Copied")) }.onFailure { s.error = t("Error") }
                    }, enabled = value.isNotBlank())
                }
                Text(if (field != "key" || show) value else "••••••••••••", color = theme.text)
            }
            TGComposeButton(t(if (show) "Hide stream key" else "Show stream key"), s.modern, { show = !show })
            TGComposeButton(t("Reset stream key"), s.modern, { s.modal = "reset_rtmp" }, danger = true)
        }
    } else if (!free) Text(t("A live story is already active."), color = theme.danger)
    val canStart = valid && (if (s.external) relay else camera && free)
    TGComposeButton(t("Start live stream"), s.modern, {
        if (s.external || wanted.all { context.checkSelfPermission(it) == PackageManager.PERMISSION_GRANTED }) s.modal = "start"
        else ask.launch(wanted)
    }, primary = true, enabled = canStart)
    when (s.modal) {
        "reset_rtmp" -> TGStoryConfirm(s, t("Reset the stream key? This disconnects external encoders."), t("Reset stream key")) {
            s.streamKey = null
            s.live("reset_rtmp")
        }
        "start" -> TGStoryConfirm(s, t("Start streaming now?") + "\n" + policy.targets.firstOrNull { it.id == s.plan.peer }?.name.orEmpty(),
            t("Start live stream"), canStart) { s.live("start") }
    }
}

@Composable
private fun TGStoryCommentSettings(s: TGStoryStudio) {
    val t = s.t
    TGComposeToggle(t("Allow comments"), s.plan.comments, { s.plan = s.plan.copy(comments = it) }, s.modern)
    if (s.plan.comments) {
        var count by remember { mutableStateOf(s.plan.stars.toString()) }
        TGComposeField(t("Stars per comment"), count, { raw ->
            val number = raw.ifEmpty { "0" }.toIntOrNull()
            if (number != null && number in 0..1_000_000 && raw.all { it.isDigit() }) {
                count = raw
                s.plan = s.plan.copy(stars = number)
            }
        }, s.modern, keyboard = KeyboardType.Number)
    }
}

@Composable
internal fun TGStoryBroadcast(s: TGStoryStudio, visible: Boolean) {
    val theme = LocalTGTheme.current
    val t = s.t
    val state by s.store.calls.state.collectAsState()
    // Never redirect controls or pictures to a regular channel call, even if an event races the stream.
    val group = state.group?.takeIf { s.groupToken.isNotBlank() && it.token == s.groupToken }
    fun control(action: String, on: Boolean) {
        s.run {
            val calls = s.store.calls
            if (group != null && calls.state.value.group?.token == s.groupToken && !calls.groupAct(action, value = on))
                s.error = t("Stream unavailable.")
        }
    }
    if (!s.external) {
        if (group == null) Text(t("Stream unavailable."), color = theme.danger)
        else {
            if (visible && group.video) {
                val frames by s.store.calls.frames.collectAsState()
                key(group.token) {
                    rememberFrame(frames.local)?.let { image ->
                        Box(Modifier.fillMaxWidth(), contentAlignment = Alignment.Center) {
                            Image(image, t("Camera"), Modifier.heightIn(max = 300.dp).aspectRatio(9f/16f).clip(RoundedCornerShape(18.dp))
                                .background(Color.Black), contentScale = ContentScale.Crop)
                        }
                    }
                }
            }
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.Center) {
                IconButton({ control("mute", !group.muted) }, enabled = group.active) {
                    Icon(if (group.muted) TGModernIcons.MicOff else TGModernIcons.Mic,
                        t(if (group.muted) "Unmute microphone" else "Mute microphone"), tint = theme.controlStrong)
                }
                IconButton({ control("camera", !group.video) }, enabled = group.active && !group.screen) {
                    Icon(if (group.video) TGModernIcons.Videocam else TGModernIcons.VideocamOff,
                        t(if (group.video) "Stop camera" else "Start camera"), tint = theme.controlStrong)
                }
            }
        }
    }
    when (s.modal) {
        "stop" -> TGStoryConfirm(s, t("End this live stream?"), t("End live stream")) { s.live("stop") }
        "delete_comment" -> TGStoryConfirm(s, t("Delete this comment?"), t("Delete comment")) {
            s.live("delete_comment", s.selectedComment)
        }
    }
    val status = s.streamStatus
    if (s.external) {
        val author = s.policy?.let { policy ->
            val owner = if (policy.activeRelay == null) s.plan.peer else policy.relayPeer
            policy.targets.firstOrNull { it.id == owner }?.name
        }
        if (!author.isNullOrBlank()) Text(author, style = theme.style(TGTextStyle.SUBHEADLINE, bold = true, color = theme.title))
        Text(t("Stream with another app"), color = theme.text)
        if (status == null) {
            androidx.compose.material3.CircularProgressIndicator(color = theme.strong)
            return
        }
    }
    Text(t("Viewers") + " · " + (status?.optInt("viewers") ?: 0), color = theme.text)
    TGStoryCommentSettings(s)
    TGComposeButton(t("Save"), s.modern, { s.live("settings") }, primary = true)
    status?.optJSONArray("comments")?.let { rows ->
        for (index in rows.length()-1 downTo 0) rows.optJSONObject(index)?.let { row ->
            val stars = row.optLong("stars")
            val title = row.optString("name") + if (stars > 0) " · ★ $stars" else ""
            Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                Column(Modifier.weight(1f)) {
                    Text(title, color = theme.title)
                    Text(row.optString("text"), color = theme.text)
                }
                IconButton({ s.selectedComment = row.optLong("id"); s.modal = "delete_comment" }) {
                    Icon(Icons.Filled.Delete, t("Delete comment"), tint = theme.danger)
                }
            }
        }
    }
}
