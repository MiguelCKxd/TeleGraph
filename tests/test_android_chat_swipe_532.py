"""Both Android chat lists should use the measured row width, not the whole tablet."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from tools import native_clients as native


APP = Path(__file__).parents[1] / 'native/android/App'


class ChatSwipeTests(unittest.TestCase):
    def test_action_and_accessibility_paths(self):
        gesture = (APP / 'TGChatSwipe.kt').read_text()
        self.assertIn('awaitFirstDown(requireUnconsumed = false)', gesture)
        self.assertIn('awaitTouchSlopOrCancellation(down.id)', gesture)
        self.assertIn('awaitFirstDown(requireUnconsumed = false, pass = PointerEventPass.Final)', gesture)
        self.assertIn('awaitPointerEvent(PointerEventPass.Final)', gesture)
        self.assertIn('if (!change.pressed || change.isConsumed) break', gesture)
        self.assertIn('delta.getDistance() <= viewConfiguration.touchSlop', gesture)
        for file in ('TGChatList.kt', 'TGModernChatList.kt'):
            source = (APP / file).read_text()
            self.assertIn('TGChatSwipe(store, chat, enabled, perform', source)
            self.assertIn('enabled = dragging == null && !selection.active', source)
            self.assertIn('store.launch { store.chats.archive(row, !row.archived) }', source)
            self.assertIn('perform("read")', source)
            self.assertNotIn('rememberSwipeToDismissBoxState', source)

    @unittest.skipUnless(native.kotlin_toolchain(), 'Requires Kotlin')
    def test_release_thresholds_and_cancellation(self):
        java, compiler, libs = native.kotlin_toolchain()
        source = (APP / 'TGChatSwipe.kt').read_text()
        functions = source[source.index('private fun swipeArmed'):source.index('@Composable')]
        code = 'import kotlin.math.abs\n' + functions + '''
fun main() {
    for (mode in listOf("folders", "actions", "mixed", "telegram_android", "unknown"))
        check(tgFolderSwipeMode(mode, true, true) == "actions")
    check(tgFolderSwipeMode("actions", true, false) == "actions")
    check(tgFolderSwipeMode("unknown", true, false) == "actions")
    check(tgFolderSwipeMode("folders", false, false) == "folders")
    check(tgFolderSwipeMode("telegram_android", true, false) == "folders")
    check(tgFolderSwipeMode("telegram_android", false, false) == "actions")
    check(tgFolderSwipeMode("mixed", true, false) == "mixed")
    check(tgFolderSwipeMode("mixed", false, false) == "actions")
    for ((width, edge) in listOf(200f to 44f, 600f to 100f, 2000f to 160f)) {
        check(!swipeFoldersHere(true, edge - 1f, width, 2f))
        check(swipeFoldersHere(true, edge, width, 2f))
        check(swipeFoldersHere(true, width - edge, width, 2f))
        check(!swipeFoldersHere(true, width - edge + 1f, width, 2f))
        check(!swipeFoldersHere(false, width / 2f, width, 2f))
    }
    fun action(dx: Int, vx: Int = 0, vy: Int = 0, idle: Long = 0, release: Boolean = true,
               left: String = "archive", width: Float = 1000f) =
        swipeAction(left, "read", dx.toFloat(), width, release, vx.toFloat(), vy.toFloat(), idle)
    fun custom(dx: Int, factor: Float) = swipeAction("archive", "read", dx.toFloat(), 1000f, true, 0f, 0f, 0, factor)
    check(custom(134, 0.3f) == null && custom(135, 0.3f) == "read")
    check(custom(-809, 1.8f) == null && custom(-810, 1.8f) == "archive")
    check(action(449) == null && action(-449) == null)
    check(action(450) == "read" && action(-450) == "archive")
    check(action(270, width = 600f) == "read")
    check(action(600, width = 0f) == null)
    check(action(900, 5000, release = false) == null)
    check(action(-900, left = "none") == null)
    check(action(-100, -3500) == "archive")
    check(action(100, 3499) == null)
    check(action(-100, 4000) == null)
    check(action(-100, -4000, 4100) == null)
    check(action(100, 4000, idle = 50) == null)
    check(action(0, 4000) == null)
}
'''
        with tempfile.TemporaryDirectory() as work:
            runner = Path(work) / 'ChatSwipe.kt'
            runner.write_text(code)
            subprocess.run([java, '-XX:ActiveProcessorCount=2', '-cp', compiler,
                            'org.jetbrains.kotlin.cli.jvm.K2JVMCompiler', '-no-stdlib', '-no-reflect',
                            '-classpath', libs, '-d', work, str(runner)], check=True)
            subprocess.run([java, '-cp', work + os.pathsep + libs, 'ChatSwipeKt'], check=True)
