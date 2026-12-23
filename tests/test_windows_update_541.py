"""The Windows ZIP updater replaces a whole directory. Never use an installed or shared one."""
import json
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace as NS
from unittest import TestCase
from unittest.mock import patch
import zipfile

from tg_ascii import updater


class WindowsUpdateTests(TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.current = self.home / 'Aplicación de prueba'
        self.current.mkdir()
        (self.current / '_internal').mkdir()
        (self.current / 'release.json').write_text('{}', encoding='utf-8')
        (self.current / 'READ-ME.txt').touch()
        exe = self.current / 'TeleGraph.exe'
        exe.write_bytes(b'old')
        self.enterContext(patch.object(sys, 'platform', 'win32'))
        self.enterContext(patch.object(sys, 'frozen', True, create=True))
        self.enterContext(patch.object(sys, 'executable', str(exe)))
        self.enterContext(patch.dict(os.environ, TG_ASCII_DATA_DIR=str(self.home / 'profile')))
        self.enterContext(patch.object(updater, 'target_id', return_value='windows-x64'))
        self.enterContext(patch.object(updater, 'process_alive', return_value=False))
        self.startup = self.enterContext(patch.object(updater.subprocess, 'run', side_effect=self.self_test))
        self.launch = self.enterContext(patch.object(updater.subprocess, 'Popen'))
        self.archive = self.home / 'TeleGraph.zip'
        with zipfile.ZipFile(self.archive, 'w') as package:
            package.writestr('release/release.json', json.dumps(
                dict(app='TeleGraph', target='windows-x64', version='99.0.0')))
            package.writestr('release/TeleGraph.exe', b'new')
            package.writestr('release/_internal/sample', b'fixture')

    @staticmethod
    def self_test(command, **options):
        Path(command[2]).write_text(json.dumps({'version': '99.0.0'}), encoding='utf-8')
        return NS(returncode=0)

    def test_setup_install_is_identified_before_copy_or_self_test(self):
        for suffix in ('exe', 'dat'):
            (self.current / ('unins001.' + suffix)).write_bytes(b'kept')
        with self.assertRaisesRegex(ValueError, 'Setup'):
            updater.prepare_install(self.archive)
        self.startup.assert_not_called()
        self.launch.assert_not_called()
        self.assertFalse(list(self.home.glob('.tg-ascii-update-*')))

    def test_portable_folder_containing_user_files_is_not_swapped(self):
        (self.current / 'proyecto.txt').write_bytes(b'kept')
        with self.assertRaises(ValueError):
            updater.application_directory()

    def test_profile_under_runtime_blocks_swap(self):
        os.environ['TG_ASCII_DATA_DIR'] = str(self.current / '_internal' / 'data')
        with self.assertRaises(ValueError):
            updater.application_directory()

    def test_recheck_after_exit_catches_late_file(self):
        staged = updater.prepare_install(self.archive)
        (self.current / 'tarde.txt').write_bytes(b'kept')
        with self.assertRaises(ValueError):
            updater.apply_update(staged / 'update-plan.json')
        self.assertEqual((self.current / 'tarde.txt').read_bytes(), b'kept')
        self.assertEqual((self.current / 'TeleGraph.exe').read_bytes(), b'old')

    def test_portable_upgrade_and_backup(self):
        staged = updater.prepare_install(self.archive)
        updater.apply_update(staged / 'update-plan.json')
        self.assertEqual((self.current / 'TeleGraph.exe').read_bytes(), b'new')
        self.assertEqual((staged / 'previous' / 'TeleGraph.exe').read_bytes(), b'old')

    def test_windows_helpers_do_not_compete_for_notification_replies(self):
        from tg_ascii import __main__ as program
        with patch.object(sys, 'argv', ['TeleGraph.exe', '--apply-update', 'plan']), \
                patch.object(updater, 'apply_update') as apply, \
                patch('tg_ascii.notifications.install_early') as serve:
            program.main()
        apply.assert_called_once()
        serve.assert_not_called()
