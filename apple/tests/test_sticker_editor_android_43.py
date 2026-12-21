"""Exercise the Android editor's coordinates, photo menu and inline replacements on the JVM."""
import importlib.util
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / 'native/android/App'
spec = importlib.util.spec_from_file_location('native_clients', ROOT / 'tools/native_clients.py')
native = importlib.util.module_from_spec(spec)
spec.loader.exec_module(native)


class StickerEditorAndroid(unittest.TestCase):
    @unittest.skipUnless(native.kotlin_toolchain(), 'Requires Kotlin')
    def test_mask_follows_gestures_and_emoji_follow_ime(self):
        conversation = (APP / 'TGConversation.kt').read_text()
        menu = conversation[conversation.index('fun TGChat.forwards('):conversation.index('/** The first link in what a message says')]
        program = '''
package org.tgas.nativeui
import kotlin.math.*

data class Shell(val account: String? = "A", val revision: Int = 0, val locked: Boolean = false)
class TGStore(val client: TGClient) {
    val state = kotlinx.coroutines.flow.MutableStateFlow(Shell())
    fun t(key: String) = key
}
class TGChat(val id: Long, val kind: String = "user", val protected: Boolean = false)
data class TGMessage(val id: Long, val kind: String = "image", val protected: Boolean = false,
                     val service: Boolean = false, val albumItems: List<TGMessage> = emptyList()) {
    val visualAlbum get() = albumItems.size > 1
}
data class TGConversationState(val peer: Long, val account: String?, val awaitingThread: Boolean = false)
class TGMessageTool { data class CreateSticker(val peer: Long, val account: String, val photo: TGMessage) }

''' + menu + '''
fun main() {
    val pack = TGStickerPack.from(org.json.JSONObject().put("id", "9007199254740993")
        .put("title", "Moon").put("cover", "pack_9007199254740993_-2").put("short_name", "Moon_1"))!!
    check(pack.cover == "pack_9007199254740993_-2")
    check(pack.link == "https://t.me/addstickers/Moon_1")
    check(pack.copy(emoji = true).link == "https://t.me/addemoji/Moon_1")
    check(pack.copy(shortName = "Moon?start=x").link == null)
    check(TGStickerChoice.Pack(pack).request == "9007199254740993")
    val chat = TGChat(15)
    val context = TGConversationState(15, "A")
    val first = TGMessage(100)
    val second = TGMessage(101)
    val group = first.copy(albumItems = listOf(first, second, TGMessage(102, "video"), TGMessage(103, protected = true)))
    check(chat.stickerSource(first, null, context)?.photo == first)
    check(!TGChat(15, protected = true).forwards(listOf(first)))
    check(chat.stickerSource(group, 101, context) == TGMessageTool.CreateSticker(15, "A", second))
    for (id in listOf(102L, 103L, 104L, null)) check(chat.stickerSource(group, id, context) == null)
    check(TGChat(15, "secret").stickerSource(first, null, context) == null)
    check(chat.stickerSource(first, null, context.copy(account = null)) == null)
    check(chat.stickerSource(first, null, context.copy(peer = 11)) == null)
    check(chat.stickerSource(first, null, context.copy(awaitingThread = true)) == null)
    check(chat.stickerSource(first.copy(service = true), null, context) == null)

    // The pixel held under the centroid must move with it, even at the zoom limits.
    for (angle in listOf(0f, 90f, -128f, 720f)) for (zoom in listOf(.01f, .8f, 1f, 4f, 30f)) {
        val pose = StickerPose(angle = 41f)
        val point = StickerPoint(.45f, .57f)
        val source = pose.source(point)
        val moved = pose.move(point, .14f, -.21f, zoom, angle)
        val after = moved.source(StickerPoint(point.x + .14f, point.y - .21f))
        check(abs(source.x - after.x) < 1e-5f && abs(source.y - after.y) < 1e-5f)
        check(moved.scale in .08f..8f)
    }
    val mask = StickerMask(cut = true, strokes = listOf(StickerBrush(false, .1f, listOf(StickerPoint(.3f, .1f)))))
    val restored = mask.copy(strokes = mask.strokes + StickerBrush(true, .2f, listOf(StickerPoint(.1f, .2f))))
    check(restored.strokes.last().restore && !mask.strokes.single().restore)

    // Identical glyphs may be associated with two different sticker documents.
    for (glyph in listOf("⚽️", "😂", "👨‍👩‍👧‍👦", "1️⃣", "👍🏾", "🇪🇸")) check(glyph.isSingleEmoji())
    for (text in listOf("1❤️", "👍…", "😂😂", "", "42")) check(!text.isSingleEmoji())
    check(stickerEmoji("abc42") == "")
    check(stickerEmoji("👨‍👩‍👧‍👦⚽️💡🇪🇸1️⃣😀") == "👨‍👩‍👧‍👦⚽️💡🇪🇸1️⃣")
    val words = PhotoWords("ab").insert(1, 1, "😎", "100").insert(3, 3, "😎", "101")
    check(words.content == "a😎😎b" && words.spans.map { it.at } == listOf(1, 3))
    val deleted = words.edit("a😎b", 3, 3, 1)
    check(deleted.spans.single() == TGDraftEmoji("101", "😎", 1))
    val replaced = words.insert(1, 3, "👩‍🚀", "102")
    check(replaced.spans.map { it.id } == listOf("102", "101"))
    check(replaced.spans.last().at == "a👩‍🚀".length)
    val typed = replaced.edit("ab👩‍🚀😎b", 1, 1, 2)
    check(typed.spans.first().at == 2 && typed.spans.last().at == "ab👩‍🚀".length)
    check(typed.edit("ab", 2, typed.content.length, 2).spans.isEmpty())
    check(typed.edit("A" + typed.content, typed.content.length, typed.content.length,
        typed.content.length + 1).spans.first().at == 3)
}
'''
        java, compiler, libs = native.kotlin_toolchain()
        with tempfile.TemporaryDirectory() as work:
            file = Path(work) / 'Editor.kt'
            file.write_text(program)
            subprocess.run([java, '-cp', compiler, 'org.jetbrains.kotlin.cli.jvm.K2JVMCompiler',
                            '-no-stdlib', '-no-reflect', '-classpath', libs, '-d', work,
                            *native.KOTLIN_SOURCES, APP / 'TGStickers.kt', APP / 'TGStickerGeometry.kt', file], check=True)
            subprocess.run([java, '-cp', f'{work}:{libs}', 'org.tgas.nativeui.EditorKt'], check=True)

    def test_both_menus_and_same_preview_and_export(self):
        for file in ('TGChatView.kt', 'TGModernChatView.kt'):
            menu = (APP / file).read_text()
            self.assertIn('chat.stickerSource(message, picture, conversation)', menu)
            self.assertIn('store.t("Create sticker")', menu)
        editor = (APP / 'TGPhotoEditor.kt').read_text()
        self.assertIn('studio.editText(hit)', editor)
        self.assertIn('viewConfiguration.longPressTimeoutMillis', editor)
        self.assertIn('subject?.draw(canvas, edits.pose)', editor)
        renderer = (APP / 'TGStickerRender.kt').read_text()
        self.assertIn('subject.draw(canvas, edits.pose)', renderer)
        self.assertIn('STICKER_SIDE = 512', renderer)
        self.assertIn('PorterDuff.Mode.DST_IN', renderer)
        self.assertIn('Bitmap.CompressFormat.PNG', renderer)
        session = (APP / 'TGStickerEditor.kt').read_text()
        self.assertIn('store.client.forAccount(tool.account)', session)
        self.assertIn('client.api.stickerOwned()', session)
        self.assertIn('client.api.stickerCreate(', session)
        for action in ('send', 'favorite', 'create', 'add'):
            self.assertIn(f'submit("{action}"', session)
