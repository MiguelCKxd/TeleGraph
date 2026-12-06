"""3.5 package trims: unused build-time modules and duplicated Python sources."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from tools import build_release
from tools.build_release import UNUSED_RUNTIME_MODULES, slim_python_sources, verify_trims


def tree(root, files):
    for name, data in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)


class SlimSourcesTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.root = Path(self.folder.name)

    def tearDown(self):
        self.folder.cleanup()

    def run_slim(self, app, system, frozen):
        with mock.patch.object(build_release, 'frozen_modules', return_value=(frozen, set())):
            return slim_python_sources(app, app / 'exe', system)

    def test_only_frozen_duplicates_and_stubs_go(self):
        app = self.root / 'TG-ASCII'
        internal = app / '_internal'
        tree(internal, {
            'telethon/__init__.py': b'a', 'telethon/client/messages.py': b'bb', 'telethon/py.typed': b'',
            'av/video/frame.py': b'source next to a compiled module', 'av/video/frame.pyi': b'stub',
            'PIL/_imaging.pxd': b'x', 'tg_ascii/assets/logo.png': b'png', 'tg_ascii/locales/es.json': b'{}',
            'telethon-1.46.0.dist-info/RECORD': b'r'})
        files, saved = self.run_slim(app, 'linux', {'telethon', 'telethon.client.messages', 'av'})
        self.assertEqual(files, 5)
        self.assertEqual(saved, 1 + 2 + 0 + 4 + 1)
        left = sorted(p.relative_to(internal).as_posix() for p in internal.rglob('*') if p.is_file())
        self.assertEqual(left, ['av/video/frame.py', 'telethon-1.46.0.dist-info/RECORD',
                                'tg_ascii/assets/logo.png', 'tg_ascii/locales/es.json'])
        self.assertFalse((internal / 'telethon').exists())  # emptied folders go too

    @unittest.skipIf(os.name == 'nt', 'symbolic links')
    def test_mac_bundle_links_to_removed_files_go_and_others_stay(self):
        app = self.root / 'TG-ASCII.app'
        resources, frameworks = app / 'Contents/Resources', app / 'Contents/Frameworks'
        tree(resources, {'qrcode/main.py': b'q', 'qrcode/LICENSE': b'l', 'base_library.zip': b'z'})
        frameworks.mkdir(parents=True)
        (frameworks / 'qrcode').symlink_to('../Resources/qrcode/main.py')
        (frameworks / 'base_library.zip').symlink_to('../Resources/base_library.zip')
        (frameworks / 'broken-before').symlink_to('../Resources/missing')
        self.run_slim(app, 'darwin', {'qrcode.main'})
        self.assertFalse((frameworks / 'qrcode').is_symlink())
        self.assertTrue((frameworks / 'base_library.zip').exists())
        self.assertTrue((frameworks / 'broken-before').is_symlink())  # not ours: untouched
        self.assertTrue((resources / 'qrcode/LICENSE').exists())


class VerifyTrimsTests(unittest.TestCase):
    def test_excluded_modules_or_setuptools_hook_fail_the_build(self):
        clean = ({'tg_ascii', 'telethon.client', 'PIL.Image', 'numpy.core'}, {'pyiboot01_bootstrap', 'run'})
        with mock.patch.object(build_release, 'frozen_modules', return_value=clean), \
                mock.patch.object(build_release, 'load_time_imports', return_value={}):
            verify_trims('exe')
        for frozen, scripts in [({'setuptools.dist'}, set()), ({'pip._internal'}, set()), (set(), {'pyi_rth_setuptools'})]:
            with mock.patch.object(build_release, 'frozen_modules', return_value=(frozen, scripts)):
                with self.assertRaises(RuntimeError):
                    verify_trims('exe')

    def test_a_bundled_module_importing_an_excluded_one_at_load_fails_the_build(self):
        clean = ({'tg_ascii', 'sdl2dll.initcheck'}, set())
        with mock.patch.object(build_release, 'frozen_modules', return_value=clean), \
                mock.patch.object(build_release, 'load_time_imports', return_value={'sdl2dll.initcheck': ['pip']}):
            with self.assertRaisesRegex(RuntimeError, 'sdl2dll.initcheck'):
                verify_trims('exe')

    def test_load_time_imports_ignores_imports_inside_functions(self):
        source = 'import json\nimport pip\ndef later():\n    import setuptools\n'
        pyz = mock.Mock(toc={'mod': None, 'pip': None})
        pyz.extract.side_effect = lambda name: compile(source, name, 'exec') if name == 'mod' else None
        with mock.patch.object(build_release, 'frozen_archive', return_value=(pyz, set())):
            self.assertEqual(build_release.load_time_imports('exe', UNUSED_RUNTIME_MODULES), {'mod': ['pip']})

    def test_numpy_stays_because_soundfile_needs_it(self):
        self.assertNotIn('numpy', UNUSED_RUNTIME_MODULES)

    def test_the_app_never_imports_the_excluded_modules(self):
        source = Path(build_release.ROOT) / 'tg_ascii'
        for path in source.rglob('*.py'):
            text = path.read_text(encoding='utf-8')
            for module in UNUSED_RUNTIME_MODULES:
                self.assertNotRegex(text, rf'(?m)^\s*(import|from)\s+{module}\b', f'{path.name} imports {module}')


if __name__ == '__main__':
    unittest.main()
