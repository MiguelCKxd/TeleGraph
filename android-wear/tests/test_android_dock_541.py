"""Run the actual Compose width expressions and divider geometry without Android."""
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

from tools import native_clients as native


@unittest.skipUnless(native.kotlin_toolchain(), 'Requires Kotlin')
class DockWidth(unittest.TestCase):
    def test_chat_keeps_room_when_other_chats_are_docked(self):
        java, compiler, libs = native.kotlin_toolchain()
        app = Path(__file__).resolve().parents[1] / 'native/android/App'
        workspace = (app / 'TGWindowsViews.kt').read_text()
        wide = (app / 'TGWide.kt').read_text()
        # Extract the measured layout expressions, including the former inline dock width.
        declarations = dict(re.findall(r'val (wide|column|dockWidth|mainWidth|split) = (.+)', workspace))
        dock = re.search(r'Row\(Modifier.width\((.+)\.dp\)\.fillMaxHeight\(\)', workspace)[1]
        split = re.search(r'LocalTGWindowWide provides (\w+)', workspace)[1]
        viewport = re.search(r'LocalTGWindowWidth provides (\w+)', workspace)[1]
        code = wide[wide.index('internal fun tgListCoversAll'):wide.index('private object TGSwappedPanels')]
        code += '''
data class State(val layout: String)
fun main() {
    var checked = 0
    var missing = 0
    for (width in listOf(320, 559, 560, 600, 759, 760, 980, 1160, 1440, 2048, 3200))
    for (font in listOf(1f, 1.5f, 2f))
    for (layout in listOf("single", "double", "auto"))
    for (count in 0..3) {
        val state = State(layout)
        fun tgTextScale() = font
        val wide = WIDE
        val docked = List(if (wide) count else 0) { it }
        EXPRESSIONS
        val available = width - (DOCK)
        val viewport = VIEWPORT
        for (saved in listOf(0.0, 1.0, 322.0, 600.0, 4000.0)) for (grip in listOf(7f, 16f)) {
            val showBoth = SPLIT && !tgListCoversAll(saved, viewport, font)
            val side = tgSideWidth(saved, viewport, available.toFloat(), grip, font)
            val detail = if (showBoth) available - side - grip else available.toFloat()
            if (detail <= 0f) missing++
            checked++
        }
    }
    check(missing == 0) { "zero-width details: $missing / $checked" }
}
'''
        code = code.replace('WIDE', declarations.pop('wide')).replace('DOCK', dock)
        code = code.replace('EXPRESSIONS', '\n'.join('val ' + k + ' = ' + v for k, v in declarations.items()))
        code = code.replace('SPLIT', split).replace('VIEWPORT', viewport)
        with tempfile.TemporaryDirectory() as work:
            runner = Path(work) / 'Dock.kt'
            runner.write_text(code)
            subprocess.run([java, '-XX:ActiveProcessorCount=2', '-Xmx384m', '-cp', compiler,
                            'org.jetbrains.kotlin.cli.jvm.K2JVMCompiler', '-no-stdlib', '-no-reflect',
                            '-classpath', libs, '-d', work, str(runner)], check=True, timeout=60)
            subprocess.run([java, '-cp', work + os.pathsep + libs, 'DockKt'], check=True, timeout=10)
