"""Divider placement and interaction independent of the text direction of each panel."""
from pathlib import Path
import tempfile
import unittest
import subprocess
import os

from tools import native_clients as native

APP = Path(__file__).parents[1] / "native/android/App"


class PanelSwapTests(unittest.TestCase):
    @unittest.skipUnless(native.kotlin_toolchain(), 'Requires Kotlin')
    def test_logical_panels_and_drag_direction(self):
        java, compiler, libs = native.kotlin_toolchain()
        wide = (APP / 'TGWide.kt').read_text()
        code = wide[wide.index('internal fun tgSideWidth'):wide.index('private object TGSwappedPanels')] + """
fun main() {
    for (rtl in listOf(false,true)) for (swap in listOf(true,false)) for (grip in listOf(7,16)) {
        val width = 980
        val right = rtl xor swap
        for (saved in listOf(0.0,1.0,322.0,1600.0)) {
            val side = tgSideWidth(saved,width,width.toFloat(),grip.toFloat()).toInt()
            val out = IntArray(3)
            tgPanelPositions(width, intArrayOf(side,grip,width-side-grip), right, out)
            check(out.toSet().size >= 2)
            check(out.contentEquals(if(right) intArrayOf(width-side,width-side-grip,0)
                                    else intArrayOf(0,side,side+grip)))
            if (saved == 1.0) check(side == 0)
            if (saved == 322.0) check(side == 322)
            check(tgPanelDelta(56f,rtl,swap) == if(right) -56f else 56f)
            check(tgPanelDelta(-1400f,rtl,swap) == if(right) 1400f else -1400f)
        }
    }
}
"""
        with tempfile.TemporaryDirectory() as work:
            runner = Path(work) / 'Panels.kt'
            runner.write_text(code)
            subprocess.run([java, '-XX:ActiveProcessorCount=2', '-cp', compiler,
                            'org.jetbrains.kotlin.cli.jvm.K2JVMCompiler', '-no-stdlib', '-no-reflect',
                            '-classpath', libs, '-d', work, str(runner)], check=True)
            subprocess.run([java, '-cp', work + os.pathsep + libs, 'PanelsKt'], check=True)

    def test_same_routes_and_accessibility(self):
        wide = (APP / 'TGWide.kt').read_text().split('internal fun TGWideSplit(',1)[1]
        self.assertIn('horizontalArrangement = if (swap) TGSwappedPanels else Arrangement.Start', wide)
        self.assertEqual(wide.count('content = side,'), 1)
        self.assertEqual(wide.count('content = main)'), 1)
        for token in ('onLongPress', 'onDoubleTap', 'setProgress', 'onLongClick', 'onClick(label)',
                      'tgPanelDelta(amount, rtl, swap)', 'tgPanelDelta(tracker.calculateVelocity().x, rtl, swap)',
                      'settings.set("p:swap_panels", !swap)', 'store.windows.saveSide(0.0)', 'it.account == owner && !it.locked'):
            self.assertIn(token, wide)
        self.assertNotIn('store.windows.open(', wide)
        self.assertNotIn('store.windows.close(', wide)
        self.assertIn('swapPanels = flag("swap_panels", false)', (APP / 'TGTheme.kt').read_text())
        for name in ('TGChatList.kt', 'TGModernChatList.kt'):
            self.assertIn('TGWideSplit(store, modern = ', (APP / name).read_text())
