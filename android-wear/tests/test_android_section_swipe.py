"""Regression cases for Android's root sections and the live folder pager."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from tools import native_clients as native

APP = Path(__file__).parents[1] / 'native/android/App'


class SectionSwipeTests(unittest.TestCase):
    def test_root_only_in_both_lists(self):
        for name in ('TGChatList.kt', 'TGModernChatList.kt'):
            view = (APP / name).read_text()
            self.assertIn('val tabs = TGTab.shown(store, theme)', view)
            self.assertIn('rememberTGSectionSwipe(store, state, tabs, shownTab', view)
            self.assertIn('showsBar && layers.isEmpty() && !composing && windows.items.isEmpty() && !windows.listing', view)
            self.assertIn('LocalTGSectionSwipe provides sectionSwipe', view)
            self.assertIn('.tgSectionSwipe(sectionSwipe.takeIf { route != null })', view)
            self.assertIn('val pageChats = chats.forPage(id)', view)
            self.assertIn('unjoined.takeIf { chats.folder == id }', view)
            self.assertEqual(view.count('rememberFolderUnjoined(store, chats, archive)'), 1)
        self.assertIn('remember(account, chats.folder)', (APP / 'TGFolderUnjoined.kt').read_text())
        section = (APP / 'TGSectionSwipe.kt').read_text()
        for guard in ('point.isConsumed', 'point.id != down.id', '.changes.singleOrNull()', 'view.hasWindowFocus()',
                      'shell.revision == revision', 'shell.account == account', '!shell.locked', 'store.panel.value == null',
                      'pager.settledPage == page', 'pager.currentPageOffsetFraction == 0f', 'swipeFoldersHere(true',
                      'tabs.indexOf(shown)', 'tabs.getOrNull(swipe.from + step)', 'viewConfiguration.longPressTimeoutMillis'):
            self.assertIn(guard, section)
        self.assertIn('blocked || selecting || searching || reordering', (APP / 'TGChatList.kt').read_text())
        self.assertIn('Modifier.tabIndicatorLayout', (APP / 'TGModernChatList.kt').read_text())

    @unittest.skipUnless(native.kotlin_toolchain(), 'Requires Kotlin')
    def test_edges_rtl_direction_and_release(self):
        java, compiler, libs = native.kotlin_toolchain()
        source = (APP / 'TGSectionSwipe.kt').read_text()
        functions = source[source.index('internal fun tgSectionMode'):source.index('internal class TGSectionSwipe')]
        code = 'import kotlin.math.abs\n' + functions + '''
fun main() {
    check(tgSectionMode("folders") && tgSectionMode("mixed"))
    for (m in listOf("actions","telegram_android","", "unsupported")) check(!tgSectionMode(m))
    for (rtl in listOf(true,false)) for (count in 1..13) for (page in 0 until count) {
        for (dir in listOf(-1,1)) {
            val dx = if (rtl) dir*60f else -dir*60f
            val step = tgSectionStep(dx, rtl, page, count)
            check(step == if (page + dir in 0 until count) 0 else dir)
        }
    }
    val shown = listOf("stories","news","chats","settings")
    fun choose(i: Int, dx: Float) = shown.getOrNull(i + tgSectionStep(dx, false, 0, 1))
    check(choose(2, 60f) == "news")
    check(choose(1, 60f) == "stories")
    check(choose(0, 60f) == null)
    check(choose(2, -60f) == "settings")
    check(choose(3, -60f) == null)
    check(tgSectionStep(80f, false, -1, 3) == 0 && tgSectionStep(100f, true, 0, 0) == 0)
    fun release(x: Float, y: Float = 0f, vx: Float = 0f, vy: Float = 0f, idle: Long = 0L, scale: Float = 1f) =
        tgSectionRelease(x,y,400f,1f,scale,vx,vy,idle)
    check(release(105f) && !release(102f) && release(102f,scale=.5f))
    check(!release(-160f,scale=1.8f) && !release(-130f,145f))
    check(!release(-15f,vx=-3000f) && release(-65f,vx=-1800f))
    check(!release(-65f,vx=1800f) && !release(-65f,vx=-1800f,idle=80))
    check(!release(65f,vx=1800f,vy=2500f))
}
'''
        with tempfile.TemporaryDirectory() as work:
            runner = Path(work) / 'Slide.kt'
            runner.write_text(code)
            subprocess.run([java, '-XX:ActiveProcessorCount=2', '-cp', compiler,
                            'org.jetbrains.kotlin.cli.jvm.K2JVMCompiler', '-no-stdlib', '-no-reflect',
                            '-classpath', libs, '-d', work, str(runner)], check=True)
            subprocess.run([java, '-cp', work + os.pathsep + libs, 'SlideKt'], check=True)
