"""Measure standalone chat pictures and emoji with the same Kotlin code used in both Android layouts."""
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


class AndroidChatGeometry(unittest.TestCase):
    @unittest.skipUnless(native.kotlin_toolchain(), 'Requires Kotlin')
    def test_media_and_emoji_geometry(self):
        java, compiler, libs = native.kotlin_toolchain()
        with tempfile.TemporaryDirectory() as work:
            runner = Path(work) / 'ChatGeometryChecks.kt'
            runner.write_text('''
package org.tgas.nativeui

fun main() {
    fun image(w: Int, h: Int, space: Int = 680, regular: Boolean = false, video: Boolean = false) =
        TGPhotoGeometry.measure(w, h, space, regular, video)
    check(image(1920, 1080) == TGPhotoGeometry(300, 169, false))
    check(image(1080, 1920) == TGPhotoGeometry(214, 380, false))
    check(image(1080, 1920, video = true) == TGPhotoGeometry(203, 360, false))
    check(image(640, 640, regular = true) == TGPhotoGeometry(440, 440, false))
    check(image(800, 600, regular = true, video = true) == TGPhotoGeometry(333, 250, false))
    check(image(800, 600, space = 240) == TGPhotoGeometry(240, 180, false))
    check(image(170, 80) == TGPhotoGeometry(170, 80, false))
    check(image(45, 45) == TGPhotoGeometry(170, 170, false))
    check(image(0, 0) == TGPhotoGeometry(300, 225, false))
    check(image(1200, 40) == TGPhotoGeometry(300, 74, true))
    check(image(40, 1200) == TGPhotoGeometry(170, 380, true))
    check(!image(170, 384).fit && image(170, 385).fit)
    for (available in 1..620 step 11) for (wide in listOf(false, true)) {
        for (pair in listOf(1280 to 640, 640 to 1280, 0 to 0, Int.MAX_VALUE to 1, 1 to Int.MAX_VALUE)) {
            val result = image(pair.first, pair.second, available, wide)
            check(result.width in 1..minOf(available, if (wide) 440 else 300))
            check(result.height in 74..(if (wide) 440 else 380))
        }
    }

    val scale = listOf(94, 78, 64, 49, 43, 35, 30, 25, 22, 19)
    for ((index, points) in scale.withIndex()) {
        check(tgLargeEmojiSize(1, index + 1) == points)
        check(tgLargeEmojiSize(index + 1, 1) == points)
        check(tgLargeEmojiSize(index + 1, index + 1) == points)
    }
    check(tgLargeEmojiSize(14, 24) == 19)
}
''', encoding='utf-8')
            subprocess.run([java, '-cp', compiler, 'org.jetbrains.kotlin.cli.jvm.K2JVMCompiler',
                            '-no-stdlib', '-no-reflect', '-classpath', libs, '-d', work,
                            APP / 'TGPhotoGeometry.kt', runner], check=True)
            subprocess.run([java, '-cp', f'{work}:{libs}', 'org.tgas.nativeui.ChatGeometryChecksKt'], check=True)
