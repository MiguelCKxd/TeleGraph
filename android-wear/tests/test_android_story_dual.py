"""The same portrait geometry drives both outputs without opening any real cameras."""
from pathlib import Path
import tempfile
import unittest
import subprocess
import os

from tools import native_clients as native

APP = Path(__file__).parents[1] / "native/android/App"


class StoryDualCamera(unittest.TestCase):
    @unittest.skipUnless(native.kotlin_toolchain(), 'Requires Kotlin')
    def test_drag_clamp_and_geometry_at_recording_and_image_sizes(self):
        java, compiler, libs = native.kotlin_toolchain()
        code = (APP / 'TGStoryInset.kt').read_text() + """
fun main() {
    check(TGStoryInset(x = Float.NaN, y = Float.POSITIVE_INFINITY).bounded() == TGStoryInset())
    check(TGStoryInset().rect(720, 1280) == TGInsetRect(468, 845, 216, 384, 0f))
    for (shape in TGInsetShape.entries) {
        for (x in listOf(-2f,.15f,.5f,.85f,3f)) for (y in listOf(-3f,.21f,.5f,.78f,2f)) {
            val state = TGStoryInset(shape, x, y).bounded()
            check(state.bounded() == state)
            for (w in listOf(180, 318, 720, 1080)) {
                val h = w * 16 / 9
                val rect = state.rect(w, h)
                check(rect.left >= .025f*w - 1 && rect.top >= .1f*h - 1)
                check(rect.left+rect.width <= .975f*w+1 && rect.top+rect.height <= .975f*h+1)
                check(kotlin.math.abs(rect.width - .3f*w) < 1)
                if (shape.square) check(rect.width == rect.height)
                else check(kotlin.math.abs(rect.height - .3f*h) < 1)
                check(rect.radius == when(shape) {
                    TGInsetShape.Circle -> rect.width*.5f
                    TGInsetShape.Rounded -> rect.width*.14f
                    else -> 0f
                })
            }
        }
    }
}
"""
        with tempfile.TemporaryDirectory() as work:
            runner = Path(work) / 'Inset.kt'
            runner.write_text(code)
            subprocess.run([java, '-XX:ActiveProcessorCount=2', '-cp', compiler,
                            'org.jetbrains.kotlin.cli.jvm.K2JVMCompiler', '-no-stdlib', '-no-reflect',
                            '-classpath', libs, '-d', work, str(runner)], check=True)
            subprocess.run([java, '-cp', work + os.pathsep + libs, 'org.tgas.nativeui.InsetKt'], check=True)

    def test_both_captures_follow_preview_and_keep_fallback(self):
        screen = (APP / 'TGStoryCreator.kt').read_text()
        camera = (APP / 'TGStoryCamera.kt').read_text()
        stream = (APP / 'TGStoryDualVideo.kt').read_text()
        self.assertIn('video && dual && !fixedVideo', screen)
        self.assertIn('fixedVideo = true', screen)
        self.assertIn('layout.rect(width, height)', screen)
        self.assertIn('camera.move(layout)', screen)
        self.assertIn('detectDragGestures', screen)
        self.assertIn('CustomAccessibilityAction', screen)
        self.assertIn('getSharedPreferences("tg.story.inset", 0)', screen)
        self.assertIn('putString("shape", layout.shape.key)', screen)
        self.assertIn('pip?.rect(width, height)', (APP / 'TGStoryMedia.kt').read_text())
        self.assertIn('video && mixer == null', camera)
        self.assertIn('CompositionSettings.Builder()', camera)
        self.assertIn('compositor?.close()', camera)
        self.assertIn('gl.draw(width, height, first.frame, second.frame, layout)', stream)
        self.assertIn('gl.draw(720, 1280, first.frame, second.frame, layout)', stream)
        self.assertIn('if (closed) file.delete()', stream)
        self.assertIn('recordingFile?.delete()', stream)
        self.assertIn('thread.quitSafely()', stream)
