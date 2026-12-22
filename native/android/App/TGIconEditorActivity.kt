package org.tgas.nativeui

import android.Manifest
import android.content.ClipboardManager
import android.content.Intent
import android.content.pm.PackageManager
import android.graphics.Bitmap
import android.net.Uri
import android.os.Bundle
import android.widget.Toast
import androidx.activity.ComponentActivity
import androidx.activity.SystemBarStyle
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.core.content.FileProvider
import androidx.lifecycle.lifecycleScope
import java.io.File
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.json.JSONObject

/** Personal images never use the chat upload queue or a Telegram account's media folder. */
internal data class TGIconDraft(
    val entry: TGHomeIcons.Entry,
    val photo: Bitmap,
    val art: TGIconArt
)

internal class TGIconStrings {
    private val values = runCatching { JSONObject(TGHomeIcons.language()).optJSONObject("strings") }.getOrNull()
    operator fun invoke(key: String) = values?.optString(key)?.takeIf(String::isNotBlank) ?: key
}

/** Separate from the Python activity so rotation, back and choosing a file don't change a conversation. */
class TGIconEditorActivity : ComponentActivity() {
    internal val text by lazy { TGIconStrings() }
    internal var items by mutableStateOf(emptyList<TGHomeIcons.Entry>())
        private set
    internal var draft by mutableStateOf<TGIconDraft?>(null)
    internal var original by mutableStateOf<TGIconDraft?>(null)
        private set
    internal var busy by mutableStateOf(false)
        private set
    internal var resumeCount by mutableStateOf(0)
        private set
    private var capture: File? = null

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        if (TGHomeIcons.locked()) return finish()
        TGHomeIcons.observeLock(this)
        val bars = if (TGHomeIcons.dark()) SystemBarStyle.dark(android.graphics.Color.TRANSPARENT)
            else SystemBarStyle.light(android.graphics.Color.TRANSPARENT, android.graphics.Color.DKGRAY)
        enableEdgeToEdge(statusBarStyle = bars, navigationBarStyle = bars)
        setContent { TGIconStudio(this) }
        runTask { reload() }
    }

    override fun onStart() {
        super.onStart()
        TGHomeIcons.visibility(true)
    }

    override fun onStop() {
        if (!isChangingConfigurations) TGHomeIcons.visibility(false)
        super.onStop()
    }

    override fun onResume() {
        super.onResume()
        if (TGHomeIcons.locked()) finish() else resumeCount++
    }

    override fun onDestroy() {
        clearCapture()
        super.onDestroy()
    }

    private fun tell(key: String) {
        if (!isDestroyed && !isFinishing && !TGHomeIcons.locked())
            Toast.makeText(this, text(key), Toast.LENGTH_LONG).show()
    }

    private fun runTask(error: String = "Could not open the file.", task: suspend () -> Unit) {
        if (busy || TGHomeIcons.locked() || isFinishing) return
        busy = true
        lifecycleScope.launch {
            try {
                task()
            } catch (e: CancellationException) {
                throw e
            } catch (_: Exception) {
                tell(error)
            } catch (_: OutOfMemoryError) {
                tell(error)
            } finally {
                busy = false
            }
        }
    }

    private suspend fun reload() {
        items = withContext(Dispatchers.IO) { TGHomeIcons.list(this@TGIconEditorActivity) }
    }

    internal fun closeDraft() {
        draft = null
        original = null
    }

    internal fun edit(entry: TGHomeIcons.Entry) = runTask {
        val source = withContext(Dispatchers.IO) {
            requireNotNull(TGHomeIcons.load(this@TGIconEditorActivity, entry.id, source = true))
        }
        original = TGIconDraft(entry, source, TGIconArt.read(entry.options).fit(source))
        draft = original
    }

    private fun clearCapture() {
        val file = capture ?: return
        capture = null
        runCatching {
            val uri = FileProvider.getUriForFile(this, "$packageName.fileprovider", file)
            revokeUriPermission(uri, Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_GRANT_WRITE_URI_PERMISSION)
        }
        file.delete()
    }

    private fun accept(uri: Uri? = null, file: File? = null) {
        if (uri == null && file == null) return
        runTask {
            val image = withContext(Dispatchers.IO) {
                // A bounded one-use staging file also supports cloud document providers that cannot seek.
                val copy = file ?: File.createTempFile("icon-", ".image", cacheDir)
                try {
                    val limit = 64L * 1024 * 1024
                    if (uri != null) {
                        require(uri.scheme == "content")
                        requireNotNull(contentResolver.openInputStream(uri)).use { input ->
                            copy.outputStream().use { output ->
                                val buffer = ByteArray(32768)
                                var total = 0L
                                while (true) {
                                    val length = input.read(buffer)
                                    if (length < 0) break
                                    total += length
                                    require(total <= limit)
                                    output.write(buffer, 0, length)
                                }
                            }
                        }
                    }
                    require(copy.length() in 1..limit)
                    decodePhoto(copy, TGIconArt.SOURCE)
                } finally {
                    if (file == null) copy.delete() else clearCapture()
                }
            }
            val old = draft
            draft = TGIconDraft(old?.entry ?: TGHomeIcons.Entry(), image,
                old?.art?.copy(zoom = 1f, x = 0f, y = 0f, turns = 0) ?: TGIconArt())
        }
    }

    private val gallery = registerForActivityResult(ActivityResultContracts.PickVisualMedia()) { accept(uri = it) }
    private val files = registerForActivityResult(ActivityResultContracts.OpenDocument()) { accept(uri = it) }
    private val camera = registerForActivityResult(ActivityResultContracts.TakePicture()) { taken ->
        if (taken && capture != null && !TGHomeIcons.locked()) accept(file = capture) else clearCapture()
    }
    private val permission = registerForActivityResult(ActivityResultContracts.RequestPermission()) { allowed ->
        if (allowed) pick("Camera") else tell("Unavailable on this device.")
    }
    private val document = registerForActivityResult(ActivityResultContracts.CreateDocument("image/png")) { target ->
        if (target != null) draft?.let { save(it, target) }
    }

    internal fun pick(action: String) {
        if (busy || TGHomeIcons.locked()) return
        try {
            when (action) {
                "Gallery" -> gallery.launch(PickVisualMediaRequest(ActivityResultContracts.PickVisualMedia.ImageOnly))
                "Files" -> files.launch(arrayOf("image/*"))
                "Camera" -> {
                    if (checkSelfPermission(Manifest.permission.CAMERA) != PackageManager.PERMISSION_GRANTED) {
                        permission.launch(Manifest.permission.CAMERA)
                    } else {
                        clearCapture()
                        val file = File.createTempFile("icon-camera-", ".jpg", File(cacheDir, "shared").also { it.mkdirs() })
                        capture = file
                        camera.launch(FileProvider.getUriForFile(this, "$packageName.fileprovider", file))
                    }
                }
                "Clipboard" -> {
                    // Android only grants access to the foreground app after this explicit tap.
                    val clip = getSystemService(ClipboardManager::class.java)?.primaryClip
                    val image = clip?.let { c -> (0 until c.itemCount).firstNotNullOfOrNull { c.getItemAt(it).uri } }
                    if (image?.scheme == "content") accept(uri = image) else tell("No image on the clipboard.")
                }
                "Export icon" -> document.launch("TeleGraph.png")
            }
        } catch (_: Exception) {
            clearCapture()
            tell("Unavailable on this device.")
        }
    }

    internal fun remove(entry: TGHomeIcons.Entry) = runTask("Could not save changes.") {
        val ok = withContext(Dispatchers.IO) { TGHomeIcons.remove(this@TGIconEditorActivity, entry.id) }
        if (!ok) tell("Could not save changes.")
        reload()
    }

    internal fun applyDraft() {
        val next = draft ?: return
        if (next.entry.method == "export") pick("Export icon") else save(next, null)
    }

    private fun save(next: TGIconDraft, target: Uri?) = runTask("Could not save changes.") {
        val app = this@TGIconEditorActivity
        val status = withContext(Dispatchers.IO) {
            val entry = next.entry.copy(name = next.entry.name.trim().ifBlank {
                if (next.entry.method == "shortcut") "TeleGraph" else ""
            }, options = next.art.json(),
                adaptive = next.art.shape == "auto")
            val shortcut = TGHomeIcons.usesShortcut(app, entry)
            val icon = next.art.render(next.photo, adaptiveShortcut = target == null && shortcut)
            try {
                if (target != null) {
                    require(target.scheme == "content" && !TGHomeIcons.locked())
                    requireNotNull(contentResolver.openOutputStream(target, "wt")).use {
                        check(icon.compress(Bitmap.CompressFormat.PNG, 100, it))
                    }
                    if (entry.method != "export") return@withContext "exported"
                }
                TGHomeIcons.save(app, entry, icon, next.photo, pin = target == null)
            } finally {
                icon.recycle()
            }
        }
        when (status) {
            "locked" -> finish()
            "unavailable" -> {
                closeDraft() // The artwork has been saved. A second Apply must reuse that entry.
                tell("Unavailable on this device.")
            }
            "requested", "updated", "saved" -> {
                closeDraft()
                tell(if (status == "requested") "Confirm on the home screen." else "Saved.")
            }
            "exported" -> tell("Saved.")
            else -> tell("Could not save changes.")
        }
        if (status != "exported" && status != "locked") reload()
    }
}
