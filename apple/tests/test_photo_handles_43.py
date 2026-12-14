"""Use the actual native layer models to exercise both one-finger handles and duplication."""
import importlib.util
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
IOS = ROOT / 'native/ios/App'
ANDROID = ROOT / 'native/android/App'
spec = importlib.util.spec_from_file_location('native_clients', ROOT / 'tools/native_clients.py')
native = importlib.util.module_from_spec(spec)
spec.loader.exec_module(native)


class PhotoHandles(unittest.TestCase):
    @unittest.skipUnless(shutil.which('swiftc'), 'Requires Swift')
    def test_swift_rotation_scale_guides_and_copy(self):
        source = (IOS / 'TGPhotoRender.swift').read_text()
        decal = source[source.index('struct TGPhotoDecal:'):source.index('struct TGPhotoMarks:')]
        program = '''
import Foundation
#if canImport(CoreGraphics)
import CoreGraphics
#endif
struct UIImage: Sendable { let size = CGSize(width: 240, height: 100) }
struct TGPhotoText: Sendable { var pictures = ["42": 7] }
''' + decal + '''
let size = CGSize(width: 360, height: 720)
let original = TGPhotoDecal(image: UIImage(), caption: TGPhotoText())
for side: CGFloat in [-1, 1] {
    let start = CGPoint(x: 180 + 40 * side, y: 360)
    let end = CGPoint(x: 180, y: 360 + 80 * side)
    let rotated = original.dragged(in: size, from: start, to: end)
    precondition(rotated.id == original.id && rotated.center == original.center)
    precondition(rotated.scale == 2 && abs(sin(rotated.angle) - 1) < 1e-8)
    var copy = rotated.duplicate()
    precondition(copy.id != rotated.id && copy.center != rotated.center)
    precondition(copy.angle == rotated.angle && copy.scale == rotated.scale)
    precondition(copy.caption?.pictures["42"] == 7)
    copy.caption?.pictures["42"] = 9
    precondition(rotated.caption?.pictures["42"] == 7)
    precondition(original.dragged(in: size, from: start, to: CGPoint(x: 180, y: 360)).scale == 0.15)
    precondition(original.dragged(in: size, from: start, to: CGPoint(x: 800, y: 360)).scale == 5)
}
precondition(original.moved(in: size, by: CGSize(width: 2, height: -3)).center == original.center)
precondition(original.moved(in: size, by: CGSize(width: 6, height: 8)).center != original.center)
let corner = original.moved(in: size, by: CGSize(width: 900, height: 900))
precondition(corner.duplicate().center.x < 1 && corner.duplicate().center.y < 1)
'''
        with tempfile.TemporaryDirectory() as work:
            exe = Path(work) / 'handles'
            subprocess.run(['swiftc', '-swift-version', '6', '-', '-o', exe],
                           input=program, text=True, check=True)
            subprocess.run([exe], check=True)

    @unittest.skipUnless(native.kotlin_toolchain(), 'Requires Kotlin')
    def test_android_rotation_scale_and_copy(self):
        source = (ANDROID / 'TGPhotoRender.kt').read_text()
        layer = source[source.index('internal data class PhotoLayer('):source.index('internal class PhotoSelection(')]
        program = '''
import kotlin.math.*
data class Offset(val x: Float, val y: Float) { fun getDistance() = hypot(x, y) }
class Bitmap
class PhotoFrame
data class PhotoLettering(val pictures: Map<String, Int> = mapOf("42" to 7))
''' + layer + '''
fun main() {
    val original = PhotoLayer(PhotoFrame())
    for (side in listOf(-1f, 1f)) {
        val start = Offset(40f * side, 0f)
        val rotated = original.turned(start, Offset(0f, 80f * side))
        check(rotated.at == original.at && rotated.scale == 2f)
        check(abs(sin(rotated.rotation * PI / 180) - 1) < 1e-6)
        val duplicate = rotated.duplicate()
        check(duplicate.at != rotated.at && duplicate.frame === rotated.frame)
        check(duplicate.scale == rotated.scale && duplicate.rotation == rotated.rotation)
        check(duplicate.text.pictures["42"] == 7)
        val edited = duplicate.copy(text = PhotoLettering(mapOf("43" to 8)))
        check(edited.text != rotated.text && rotated.text.pictures["42"] == 7)
        check(original.turned(start, Offset(0f, 0f)).scale == .18f)
        check(original.turned(start, Offset(900f, 0f)).scale == 4f)
    }
    val corner = original.copy(at = Offset(1f, 1f)).duplicate()
    check(corner.at.x < 1f && corner.at.y < 1f)
}
'''
        java, compiler, libs = native.kotlin_toolchain()
        with tempfile.TemporaryDirectory() as work:
            file = Path(work) / 'Handles.kt'
            file.write_text(program)
            subprocess.run([java, '-Xmx256m', '-XX:ActiveProcessorCount=2', '-cp', compiler,
                            'org.jetbrains.kotlin.cli.jvm.K2JVMCompiler', '-no-stdlib', '-no-reflect',
                            '-classpath', libs, '-d', work, file], check=True)
            subprocess.run([java, '-cp', f'{work}:{libs}', 'HandlesKt'], check=True)

    def test_commands_in_both_editors_and_handles_only_in_preview(self):
        for folder, suffix, component in ((IOS, 'swift', 'TGPhotoTools'), (ANDROID, 'kt', 'TGPhotoControls')):
            editor = (folder / f'TGPhotoEditor.{suffix}').read_text()
            controls = (folder / f'{component}.{suffix}').read_text()
            menu = controls[controls.index('PhotoObjectMenu'):].split('\n}', 1)[0]
            for label in ('Delete', 'Editar', 'Duplicate'):
                self.assertIn(f'"{label}"', menu)
            self.assertIn('PhotoObjectMenu(', editor)
            self.assertIn('duplicate()', editor)
        self.assertIn('selection?.draw(canvas)', (ANDROID / 'TGPhotoEditor.kt').read_text())
        self.assertNotIn('selection?.draw(canvas)', (ANDROID / 'TGPhotoRender.kt').read_text())
        self.assertIn('decal.image.draw(in:', (IOS / 'TGPhotoRender.swift').read_text())
