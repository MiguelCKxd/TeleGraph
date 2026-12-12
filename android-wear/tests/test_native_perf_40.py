"""Phase 4c: measuring the native interface (tools/native_perf.py and the previews' marks).

The tool reads what the systems print (am start, gfxinfo, the iOS preview's TGPERF lines);
these tests feed it those outputs and check that the marks it reads are still printed.
"""
import importlib.util
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
PREVIEW_IOS = ROOT / 'native' / 'ios' / 'Preview' / 'TGPreviewApp.swift'
PREVIEW_ANDROID = ROOT / 'native' / 'android' / 'Preview'
ROOT_ANDROID = ROOT / 'native' / 'android' / 'App' / 'TGNativeRoot.kt'


def load():
    spec = importlib.util.spec_from_file_location('native_perf', ROOT / 'tools' / 'native_perf.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def read(path):
    return path.read_text('utf-8')


class Parsing(unittest.TestCase):
    def setUp(self):
        self.perf = load()

    def test_summary(self):
        self.assertEqual(self.perf.summary([300, 100, 200], 'ms'), 'median 200 ms · min 100 · max 300 (3 runs)')
        self.assertEqual(self.perf.summary([], 'ms'), 'no data')

    def test_ios_marks(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        log = Path(folder.name) / 'out.txt'
        log.write_text('TGPERF main 1050\nIOSurfaceClientSetSurfaceNotify failed e00002c7\n'
                       'TGPERF first_frame 1160\nTGPERF chats_shown 1390\n'
                       'TGPERF second frames=60 missed=0 hitch_ms=0 worst_ms=16 hz=60\n')
        self.assertEqual(self.perf.IOS.marks(log), {'main': 1050, 'first_frame': 1160, 'chats_shown': 1390})
        self.assertEqual(self.perf.IOS.marks(log.with_name('missing.txt')), {})

    def test_frame_threads(self):
        # Two frames of gfxinfo framestats (nanoseconds): the UI thread is Vsync → SyncQueued and the render
        # thread SyncStart → SwapBuffers (the GPU's time after it is left out).
        ms = 1_000_000
        frames = {
            '1': {'Vsync': '0', 'SyncQueued': str(2 * ms), 'SyncStart': str(3 * ms),
                  'SwapBuffers': str(8 * ms), 'FrameCompleted': str(30 * ms)},
            '2': {'Vsync': '0', 'SyncQueued': str(10 * ms), 'SyncStart': str(10 * ms),
                  'SwapBuffers': str(30 * ms), 'FrameCompleted': str(31 * ms)},
        }
        threads = self.perf.Android.threads(frames)
        self.assertIn('p50 10.0 ms', threads['UI thread'])
        self.assertIn('over 8.3 ms (120 Hz) 50.0%', threads['UI thread'])
        self.assertIn('over 16.7 ms (60 Hz) 50.0%', threads['render thread'])
        self.assertIn('(2 frames)', threads['render thread'])
        self.assertEqual(self.perf.Android.threads({}), {'UI thread': 'no data', 'render thread': 'no data'})


class Marks(unittest.TestCase):
    def test_ios_preview_prints_its_marks(self):
        swift = read(PREVIEW_IOS)
        self.assertIn('"TG_PREVIEW_PERF"', swift)
        self.assertIn('CADisplayLink', swift)
        for mark in ('"main"', '"first_frame"', '"chats_shown"'):
            self.assertIn(mark, swift)
        self.assertIn('TGPERF second frames=', swift)
        # The tool reads the same line.
        self.assertIn('TGPERF second frames=(\\d+) missed=(\\d+) hitch_ms=(\\d+) worst_ms=(\\d+) hz=(\\d+)',
                      read(ROOT / 'tools' / 'native_perf.py'))

    def test_android_reports_the_chats_drawn(self):
        kotlin = read(ROOT_ANDROID)
        self.assertRegex(kotlin, r'chats\.state\.first \{ it\.loaded \}[\s\S]{0,400}reportFullyDrawn\(\)')
        self.assertIn('Fully drawn', read(ROOT / 'tools' / 'native_perf.py'))

    def test_release_preview_is_signed_for_the_emulator_only(self):
        gradle = read(PREVIEW_ANDROID / 'build.gradle')
        self.assertRegex(gradle, r'release \{\s*signingConfig signingConfigs\.debug\s*\}')
        # The app's own build (briefcase's, patched by tools/patch_ids.py) keeps its release signing.
        self.assertNotIn('signingConfigs.debug', read(ROOT / 'tools' / 'patch_ids.py'))


class Results(unittest.TestCase):
    def test_results_are_written_down(self):
        doc = read(ROOT / 'native' / 'RENDIMIENTO-4.0.md')
        for heading in ('Arranque', 'Desplazamiento', 'Memoria', 'Límites'):
            self.assertRegex(doc, r'(?m)^#+ .*' + heading)
        self.assertIn('tools/native_perf.py', doc)


if __name__ == '__main__':
    unittest.main()
