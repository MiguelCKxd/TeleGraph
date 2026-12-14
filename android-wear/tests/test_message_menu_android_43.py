"""The Android press menu reuses the message drawing and allocates space in the chat's bounds."""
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


class MessageMenuAndroid(unittest.TestCase):
    @unittest.skipUnless(native.kotlin_toolchain(), 'Requires Kotlin')
    def test_position_and_action_viewport(self):
        java, compiler, libs = native.kotlin_toolchain()
        with tempfile.TemporaryDirectory() as work:
            runner = Path(work) / 'MenuChecks.kt'
            runner.write_text('''
package org.tgas.nativeui

fun main() {
    // A tall menu alone must not send an outgoing text or an incoming sticker to the top.
    val text = TGMenuRect(212, 320, 178, 90)
    val regular = tgMenuSpace(400, 800, text, true, 58, 8, 126)
    check(regular.actionLimit == 374)
    check(regular.bubble(220) == text)
    check(regular.bubble(regular.actionLimit) == text)
    check(regular.panelLeft(text, 280) == 110)
    val sticker = TGMenuRect(10, 290, 174, 218)
    val incoming = tgMenuSpace(400, 800, sticker, false, 58, 8, 126)
    check(incoming.bubble(incoming.actionLimit) == sticker)
    check(incoming.panelLeft(sticker, 356) == 10)

    // 4.3 (point 28): a cap shortens the list (it scrolls) without moving the message; a cap under the
    // reserve still leaves the reserve, and no cap at all keeps every pixel below the message.
    val capped = tgMenuSpace(400, 800, text, true, 58, 8, 126, 300)
    check(capped.actionLimit == 300)
    check(capped.bubble(capped.actionLimit) == text)
    check(tgMenuSpace(400, 800, text, true, 58, 8, 126, 40).actionLimit == 126)
    check(tgMenuSpace(400, 800, text.copy(top = 620), true, 58, 8, 126, 300).actionLimit == 126)

    // When close to the window edge, move by precisely the missing space. Short menus still fit.
    val bottom = text.copy(top = 620)
    val low = tgMenuSpace(400, 800, bottom, true, 58, 8, 126)
    check(low.actionLimit == 126)
    check(low.bubble(54) == bottom)
    check(low.bubble(75) == bottom.copy(top = 619))
    check(low.bubble(126) == bottom.copy(top = 568))
    val high = tgMenuSpace(400, 800, text.copy(top = 22), true, 58, 8, 126)
    check(high.bubble(high.actionLimit) == text.copy(top = 74))

    // Landscape, split-screen, large fonts and partly off-screen rows. Constrain the entire
    // drawing in both axes. Preserve the edge from which it was lifted when it needs scaling.
    for ((width, height) in listOf(800 to 320, 240 to 280, 400 to 800, 700 to 1200)) {
        for (right in listOf(false, true)) for (h in listOf(48, 180, 400, 800, 5200)) {
            for (y in -h until height step 31) {
                val x = if (right) width - 210 else 10
                val source = TGMenuRect(x, y, 200, h)
                val space = tgMenuSpace(width, height, source, right, 58, 8, 126)
                val menu = minOf(space.actionLimit, 680)
                val rect = space.bubble(menu)
                check(rect.top >= 74 && rect.bottom + 8 + menu <= height - 8)
                check(rect.left >= 0 && rect.left + rect.width <= width)
                check(if (right) rect.left + rect.width == width - 10 else rect.left == 10)
                check(space.scale > 0 && space.scale <= 1)
                check(rect.height <= source.height)
                val panel = minOf(356, width - 16)
                val left = space.panelLeft(rect, panel)
                check(left >= 8 && left + panel <= width - 8)
                check(space.scale == 1f && rect.width == source.width)
                check(rect.top == y.coerceIn(74, height - 16 - menu - rect.height))
                if (h > height) check(rect.height < h && rect.height >= (height - 90) / 2)
            }
        }
    }
}
''', encoding='utf-8')
            subprocess.run([java, '-cp', compiler, 'org.jetbrains.kotlin.cli.jvm.K2JVMCompiler',
                            '-no-stdlib', '-no-reflect', '-classpath', libs, '-d', work,
                            APP / 'TGMessageMenuGeometry.kt', runner], check=True)
            subprocess.run([java, '-cp', f'{work}:{libs}', 'org.tgas.nativeui.MenuChecksKt'], check=True)

    def test_both_designs_lift_only_the_bubble_and_keep_existing_actions(self):
        for name in ('TGChatView.kt', 'TGModernChatView.kt'):
            view = (APP / name).read_text('utf-8')
            for fragment in ('TGMessageMenuHost(store, conversation', '.tgMessageSource(anchor)',
                             'anchor.show(chat, message, conversation, item.id)', 'chat.stickerSource(message, picture, conversation)',
                             'showReactors(message.albumReactor', 'TGVideoNote(store, chat, message, menu, quickReact)',
                             'onDoubleClick = quickReact', '.tgSwipeToReply('):
                self.assertIn(fragment, view, name)
            self.assertNotIn('TGDimMessageBackground', view)
        layout = (APP / 'TGMessageMenu.kt').read_text('utf-8')
        for fragment in ('layer.record { this@drawWithContent.drawContent() }', 'drawLayer(lifted.anchor.menu.layer)',
                         'BlurEffect(', 'store.conversation.knowsReadTime(', 'store.conversation.readLine(',
                         'BackHandler { lifted.finish {} }', 'onClickLabel = store.t("Cancelar")',
                         'if (closing) 0f else 1f', 'verticalScroll(rememberScrollState())'):
            self.assertIn(fragment, layout)
        self.assertNotIn('TGModernMessageView(', layout)
        self.assertNotIn('TGChatMessageView(', layout)
