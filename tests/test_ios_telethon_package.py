"""The distribution name can vary in case. The Python import name cannot."""
from importlib.machinery import PathFinder
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from ios_telethon import telethon_package


class IOSPackageTests(TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.folder = Path(directory.name)

    def package(self, name):
        root = self.folder / name
        for file in ('__init__.py', 'tl/functions/feed.py', 'tl/types/feed.py'):
            (root/file).parent.mkdir(parents=True, exist_ok=True)
            (root/file).write_text('# synthetic package')
        return root

    def test_build_repairs_and_archive_verifies_spelling(self):
        self.package('Telethon')
        metadata = self.folder / 'telethon-1.46.0.dist-info'
        metadata.mkdir()
        with self.assertRaisesRegex(ValueError, 'exact import directory'):
            telethon_package(self.folder)
        for _ in range(2):
            telethon_package(self.folder, repair=True)
            telethon_package(self.folder)
            self.assertEqual(sorted(p.name for p in self.folder.iterdir()), ['telethon', metadata.name])
            spec = PathFinder.find_spec('telethon', [str(self.folder)])
            self.assertEqual(Path(spec.origin), self.folder / 'telethon' / '__init__.py')

    def test_interrupted_rename_is_recoverable(self):
        self.package('.telegraph-telethon-rename')
        telethon_package(self.folder, repair=True)
        self.assertEqual([p.name for p in self.folder.iterdir()], ['telethon'])

    def test_conflict_and_missing_feed_do_not_replace_any_input(self):
        root = self.package('Telethon')
        partial = self.package('.telegraph-telethon-rename')
        with self.assertRaisesRegex(ValueError, 'exactly one'):
            telethon_package(self.folder, repair=True)
        self.assertTrue(root.is_dir() and partial.is_dir())
        partial.rename(self.folder/'unrelated')
        (root/'tl/functions/feed.py').unlink()
        with self.assertRaisesRegex(ValueError, 'Incomplete'):
            telethon_package(self.folder, repair=True)
        self.assertIn('Telethon', {p.name for p in self.folder.iterdir()})
