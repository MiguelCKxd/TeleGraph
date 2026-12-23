"""Desktop entries, external helpers and package metadata in temporary directories."""
import asyncio
import importlib.util
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace as NS
from unittest import TestCase, skipIf
from unittest.mock import Mock, patch
import zipfile

from tg_ascii import autostart, linux_runtime, native_open, desktop_downloads
from tg_ascii.desktop_plus import DesktopPlus


class Paths(TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.dict(os.environ, {'XDG_CONFIG_HOME': str(self.home)}))
        self.enterContext(patch.object(sys, 'platform', 'linux'))
        self.enterContext(patch.object(sys, 'frozen', True, create=True))

    @skipIf(sys.platform == 'win32', 'Unix desktop links')
    def test_portable_login_exec_matches_escaped_launcher(self):
        exe = self.home / 'Uno 25% "dos" $tres `cuatro` \\ cinco\nseis' / 'TeleGraph'
        asset = self.home / 'image'
        asset.write_bytes(b'icon')
        icons = self.home / 'icons-test'
        icons.mkdir()
        linux_runtime._sync_desktop_entry(exe, asset, self.home, icons)
        with patch.object(sys, 'executable', str(exe)):
            autostart.set_enabled(True)
        entry = (self.home / 'applications/telegraph.desktop').read_text(encoding='utf-8')
        login = autostart._desktop_path().read_text(encoding='utf-8')
        self.assertIn('25%%', entry)
        command = next(line for line in entry.splitlines() if line.startswith('Exec='))
        self.assertEqual(login.splitlines()[3:], [command.removesuffix(' %U'), 'X-GNOME-Autostart-enabled=true'])

    def test_no_loss_if_replacing_login_file_fails(self):
        legacy = autostart._desktop_path(name=autostart.LEGACY_DESKTOP_FILE)
        legacy.parent.mkdir(parents=True)
        legacy.write_text('old', encoding='utf-8')
        path = autostart._desktop_path()
        path.write_text('previous', encoding='utf-8')
        with patch('os.replace', side_effect=OSError('disk full')):
            self.assertIsInstance(autostart.apply(True), OSError)
        self.assertEqual(legacy.read_text(encoding='utf-8'), 'old')
        self.assertEqual(path.read_text(encoding='utf-8'), 'previous')

    def test_system_viewer_and_folder_do_not_load_frozen_libraries(self):
        for original in ('/host/lib', None):
            with patch.dict(os.environ, {'LD_LIBRARY_PATH': '/bundle', 'DISPLAY': ':99'}, clear=True), \
                    patch('subprocess.Popen') as popen:
                if original:
                    os.environ['LD_LIBRARY_PATH_ORIG'] = original
                native_open.launch(self.home / 'a b.jpg')
                desktop_downloads.reveal_in_folder(self.home / 'a b.jpg')
                self.assertEqual(popen.call_count, 2)
                for call in popen.call_args_list:
                    environment = call.kwargs.get('env') or os.environ
                    self.assertEqual(environment.get('LD_LIBRARY_PATH'), original)
                    self.assertEqual(environment['DISPLAY'], ':99')
                self.assertEqual(os.environ['LD_LIBRARY_PATH'], '/bundle')

    def test_slow_desktop_integration_never_runs_on_tk_or_reorders_updates(self):
        jobs = []
        app = NS(preferences=NS(values={'logo_theme':'dark', 'logo_variant':'title-short'},
                                path=self.home / 'settings'), worker=NS(submit=lambda *args: jobs.append(args)),
                 stage='ready', demo=False, closed=False, closing=False, root=Mock(),
                 logo_label=Mock(), load_photo=Mock(return_value=object()))
        assets = [self.home / str(i) for i in range(3)]
        for asset in assets:
            asset.touch()
        with patch('tg_ascii.themes.set_app_icon'), patch('tg_ascii.saved_windows.is_independent', return_value=False), \
                patch('tg_ascii.linux_runtime.sync_launcher_icon') as sync:
            for asset in assets:
                app.selected_logo_path = lambda *_: asset
                DesktopPlus.refresh_logo(app, 'dark')
            sync.assert_not_called()
            self.assertEqual(len(jobs), 1)
            while jobs:
                operation, success, failure = jobs.pop(0)
                success(asyncio.run(operation))
            self.assertEqual([x.args[0] for x in sync.call_args_list], [assets[0], assets[-1]])


@skipIf(sys.platform == 'win32', 'Unix package links')
class DebianMetadata(TestCase):
    def test_x64_declares_runtime_floor_for_multimedia(self):
        path = Path(__file__).resolve().parents[1] / 'tools' / 'package_deb.py'
        spec = importlib.util.spec_from_file_location('deb_test', path)
        deb = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(deb)
        with tempfile.TemporaryDirectory() as folder:
            archive = Path(folder) / 'TeleGraph-5.4.1-linux-x86_64.zip'
            with zipfile.ZipFile(archive, 'w') as bundle:
                from test_linux_package_541 import stub
                bundle.writestr(archive.stem + '/TeleGraph', stub(62, 'GLIBC_2.39'))
            def inspect(command, check):
                control = (Path(command[-2]) / 'DEBIAN/control').read_text(encoding='utf-8')
                self.assertIn('Architecture: amd64', control)
                self.assertIn('Depends: libc6 (>= 2.39),', control)
            with patch.object(deb.subprocess, 'run', side_effect=inspect):
                deb.package(archive)
