"""Pack the calls dependency without touching live sessions, credentials or application bundles."""
from pathlib import Path
import importlib.metadata
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch


class SyncCoreCalls(unittest.TestCase):
    def setUp(self):
        self.script = Path(__file__).resolve().parents[1] / 'tools' / 'sync_core.sh'
        shell = self.script.read_text()
        self.assertIn('"$venv" -I - "$here/src/pytgcalls"', shell)
        self.step = shell.split('"$venv" -I - "$here/src/pytgcalls" "$stage" <<\'PY\'\n', 1)[1].split('\nPY\n', 1)[0]
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        base = self.base = Path(temp.name)
        self.source = base / 'packages' / 'pytgcalls'
        self.target = base / 'src' / 'pytgcalls'
        self.core = base / 'src' / 'tg_ascii'
        self.stage = base / 'stage'
        for directory in [self.source, self.target, self.core, self.stage / 'tg_ascii']:
            directory.mkdir(parents=True)
            (directory / '__init__.py').write_text(directory.parent.name)
        self.licence = base / 'LICENSE'

    def assemble(self, source):
        with patch.object(sys, 'argv', ['-', str(self.target), str(self.stage)]), \
                patch.object(importlib.metadata, 'distribution') as dist:
            dist.return_value.version = '3.0.0'
            dist.return_value.locate_file.return_value = source
            dist.return_value.files = [importlib.metadata.PackagePath('LICENSE')]
            with patch.object(importlib.metadata.PackagePath, 'locate', return_value=self.licence):
                exec(self.step, {})

    def test_incomplete_or_same_source_keeps_working_installation(self):
        with self.assertRaises(SystemExit):
            self.assemble(self.target)
        with self.assertRaises(FileNotFoundError):
            self.assemble(self.source)
        self.verify_previous()

    def verify_previous(self):
        self.assertEqual((self.target / '__init__.py').read_text(), 'src')
        self.assertEqual((self.core / '__init__.py').read_text(), 'src')
        self.assertFalse((self.stage / 'backup').exists())

    def test_complete_source_is_installed_with_licence(self):
        self.licence.write_text('fixture')
        self.assemble(self.source)
        self.assertEqual((self.target / '__init__.py').read_text(), 'packages')
        self.assertEqual((self.target / 'LICENSE').read_text(), 'fixture')
        self.assertEqual((self.core / '__init__.py').read_text(), 'stage')
        self.assertFalse((self.stage / 'backup').exists())

    def test_failure_after_installing_core_restores_both_packages(self):
        self.licence.write_text('fixture')
        rename = Path.rename

        def fail_second(directory, target):
            if directory == self.stage / 'pytgcalls':
                raise OSError('simulated installation failure')
            return rename(directory, target)

        with patch.object(Path, 'rename', fail_second), self.assertRaisesRegex(OSError, 'simulated'):
            self.assemble(self.source)
        self.verify_previous()

    @unittest.skipUnless(shutil.which('zsh') and shutil.which('git'), 'Requires zsh and git')
    def test_bad_revision_does_not_remove_previous_core(self):
        tools = self.base / 'tools'
        tools.mkdir()
        script = tools / self.script.name
        shutil.copyfile(self.script, script)
        subprocess.run(['git', 'init', '-q', str(self.base)], check=True)
        env = dict(os.environ, HOME=str(self.base), TG_ASCII_DESKTOP=str(self.base),
                   TG_ASCII_CORE_REF='unknown-test-revision')
        result = subprocess.run(['zsh', '-f', str(script)], env=env, capture_output=True, timeout=15)
        self.assertNotEqual(result.returncode, 0)
        self.verify_previous()
        self.assertEqual(list((self.base / 'build').iterdir()), [])
