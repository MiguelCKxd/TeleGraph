"""5.1.1: every file users receive is called TeleGraph; identities and data stay as they were."""
import importlib.util
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import zipfile

from tg_ascii import EXECUTABLE_NAME, LEGACY_EXECUTABLE_NAME, __version__
from tg_ascii import autostart, linux_runtime, updater

ROOT = Path(__file__).resolve().parents[1]


def load_tool(name):
    spec = importlib.util.spec_from_file_location(name + '_511', ROOT / 'tools' / f'{name}.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def newer_version():
    parts = updater.version_tuple(__version__)
    return '.'.join(str(part) for part in (*parts[:-1], parts[-1] + 1))


class ReleaseNameTests(unittest.TestCase):
    def test_built_app_and_executables_are_called_telegraph(self):
        self.assertEqual(EXECUTABLE_NAME, 'TeleGraph')
        release = load_tool('build_release')
        dist = Path('dist')
        self.assertEqual(release.built_app(dist, 'darwin'), dist / 'TeleGraph.app')
        self.assertEqual(release.built_app(dist, 'windows'), dist / 'TeleGraph')
        self.assertEqual(release.app_executable(dist / 'TeleGraph.app', 'darwin'),
                         dist / 'TeleGraph.app/Contents/MacOS/TeleGraph')
        self.assertEqual(release.app_executable(dist / 'TeleGraph', 'windows'), dist / 'TeleGraph/TeleGraph.exe')
        self.assertEqual(release.app_executable(dist / 'TeleGraph', 'linux'), dist / 'TeleGraph/TeleGraph')
        with tempfile.TemporaryDirectory() as folder:
            text = release.windows_version_resource(Path(folder)).read_text(encoding='utf-8')
        self.assertIn("StringStruct('OriginalFilename', 'TeleGraph.exe')", text)
        self.assertNotIn('TG-ASCII', text)

    def test_launch_built_app_uses_the_new_executable(self):
        release = load_tool('build_release')
        with tempfile.TemporaryDirectory() as folder:
            archive = Path(folder) / 'TeleGraph-5.1.1-windows-x64.zip'
            app = archive.with_suffix('')
            app.mkdir()
            (app / 'TeleGraph.exe').write_bytes(b'fixture')
            with patch.object(release.subprocess, 'Popen') as popen, \
                    patch.object(release.subprocess, 'CREATE_NEW_PROCESS_GROUP', 0x200, create=True), \
                    patch.object(release.subprocess, 'DETACHED_PROCESS', 0x8, create=True):
                release.launch_built_app(archive, 'windows')
            self.assertEqual(popen.call_args.args[0], [str((app / 'TeleGraph.exe').resolve())])


class UpdaterNameTests(unittest.TestCase):
    def archive(self, folder, target, files, app=EXECUTABLE_NAME, version='99.0.0'):
        path = Path(folder) / f'{app}-{target}.zip'
        with zipfile.ZipFile(path, 'w') as bundle:
            bundle.writestr('release/release.json', json.dumps({'app': app, 'target': target, 'version': version}))
            for name in files:
                bundle.writestr('release/' + name, b'fixture, never executed')
        return path

    def test_new_packages_are_accepted_on_every_system(self):
        self.assertEqual(updater.release_executable('darwin'), 'Contents/MacOS/TeleGraph')
        self.assertEqual(updater.release_executable('win32'), 'TeleGraph.exe')
        self.assertEqual(updater.release_executable('linux'), 'TeleGraph')
        with tempfile.TemporaryDirectory() as folder:
            for target, executable in (('windows-x64', 'TeleGraph.exe'), ('linux-x86_64', 'TeleGraph'),
                                       ('darwin-arm64', 'TeleGraph.app/Contents/MacOS/TeleGraph')):
                with self.subTest(target=target):
                    archive = self.archive(folder, target, [executable])
                    manifest, root, _ = updater.validate_archive(archive, target)
                    self.assertEqual((manifest['app'], root), ('TeleGraph', 'release'))

    def test_new_manifest_needs_the_new_executable(self):
        with tempfile.TemporaryDirectory() as folder:
            for target, executable in (('windows-x64', 'TG-ASCII.exe'), ('darwin-arm64', 'TG-ASCII.app/Contents/MacOS/TG-ASCII')):
                with self.subTest(target=target), self.assertRaises(ValueError):
                    updater.validate_archive(self.archive(folder, target, [executable]), target)
            with self.assertRaises(ValueError):
                updater.validate_archive(self.archive(folder, 'windows-x64', ['TeleGraph.exe'], app='Other'), 'windows-x64')

    def test_archive_without_manifest_or_app_name_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            empty = Path(folder) / 'empty.zip'
            with zipfile.ZipFile(empty, 'w'):
                pass
            with self.assertRaises(ValueError):
                updater.validate_archive(empty, 'windows-x64')
            nameless = Path(folder) / 'nameless.zip'
            with zipfile.ZipFile(nameless, 'w') as bundle:
                bundle.writestr('release/release.json', json.dumps({'target': 'windows-x64', 'version': '99.0.0'}))
                bundle.writestr('release/TeleGraph.exe', b'fixture')
            with self.assertRaises(ValueError):
                updater.validate_archive(nameless, 'windows-x64')

    def test_packages_named_tg_ascii_are_still_understood(self):
        with tempfile.TemporaryDirectory() as folder:
            archive = self.archive(folder, 'darwin-arm64', ['TG-ASCII.app/Contents/MacOS/TG-ASCII'], app=LEGACY_EXECUTABLE_NAME)
            manifest, _, _ = updater.validate_archive(archive, 'darwin-arm64')
            self.assertEqual(manifest['app'], 'TG-ASCII')

    def test_install_plan_names_the_executables_it_launches(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            current = root / 'TeleGraph'
            current.mkdir()
            (current / 'TeleGraph.exe').write_bytes(b'running copy')
            archive = self.archive(folder, 'windows-x64', ['TeleGraph.exe'], version=newer_version())
            checked = []

            def self_test(command, **kwargs):
                checked.append(Path(command[0]))
                Path(command[2]).write_text(json.dumps({'version': newer_version()}), encoding='utf-8')
                return SimpleNamespace(returncode=0)

            with patch.object(sys, 'frozen', True, create=True), patch.object(sys, 'platform', 'win32'), \
                    patch.object(sys, 'executable', str(current / 'TeleGraph.exe')), \
                    patch.object(updater, 'target_id', return_value='windows-x64'), \
                    patch.object(updater.subprocess, 'run', side_effect=self_test), \
                    patch.object(updater.subprocess, 'Popen') as popen:
                staging = updater.prepare_install(archive)
            plan = json.loads((staging / 'update-plan.json').read_text(encoding='utf-8'))
            self.assertEqual(plan['executable'], 'TeleGraph.exe')
            self.assertEqual(checked, [Path(plan['incoming']) / 'TeleGraph.exe'])
            self.assertEqual(popen.call_args.args[0][0], str(staging / 'TeleGraph' / 'TeleGraph.exe'))
            # The helper replaces the app and opens the executable the plan names.
            with patch.object(sys, 'platform', 'win32'), patch.object(updater, 'process_alive', return_value=False), \
                    patch.object(updater.subprocess, 'Popen') as launch:
                updater.apply_update(staging / 'update-plan.json')
            self.assertEqual(launch.call_args.args[0], [str(current.resolve() / 'TeleGraph.exe')])
            self.assertTrue((current / 'TeleGraph.exe').is_file())
            for escape in ('../outside.exe', '/absolute.exe'):
                plan['executable'] = escape
                (staging / 'update-plan.json').write_text(json.dumps(plan), encoding='utf-8')
                with self.assertRaises(ValueError):
                    updater.apply_update(staging / 'update-plan.json')

    def test_update_index_lists_telegraph_packages(self):
        index = load_tool('make_update_index')
        with tempfile.TemporaryDirectory() as folder:
            archive = self.archive(folder, 'windows-x64', ['TeleGraph.exe'])
            result = index.make_index([archive], 'https://example.invalid/releases')
            self.assertEqual(result['app'], 'TeleGraph')
            self.assertEqual(result['releases']['windows-x64']['version'], '99.0.0')
            with self.assertRaises(ValueError):
                index.make_index([self.archive(folder, 'linux-x86_64', ['TG-ASCII'], app='TG-ASCII')], 'https://example.invalid')


@unittest.skipIf(sys.platform == 'win32', 'symbolic links in the package tree')
class DebianNameTests(unittest.TestCase):
    def test_telegraph_package_replaces_tg_ascii(self):
        deb = load_tool('package_deb')
        seen = {}

        def build(command, check):
            tree = Path(command[-2])
            seen['files'] = sorted('/' + path.relative_to(tree).as_posix() for path in tree.rglob('*')
                                   if not path.relative_to(tree).as_posix().startswith('DEBIAN'))
            seen['links'] = {'/' + path.relative_to(tree).as_posix(): os.readlink(path) for path in tree.rglob('*') if path.is_symlink()}
            seen['control'] = dict(line.split(': ', 1) for line in (tree / 'DEBIAN/control').read_text(encoding='utf-8').splitlines()
                                   if ': ' in line and not line.startswith(' '))
            seen['desktop'] = (tree / 'usr/share/applications/telegraph.desktop').read_text(encoding='utf-8')

        with tempfile.TemporaryDirectory() as folder:
            archive = Path(folder) / 'TeleGraph-9.9.9-linux-x86_64.zip'
            with zipfile.ZipFile(archive, 'w') as bundle:
                info = zipfile.ZipInfo(f'{archive.stem}/TeleGraph')
                info.external_attr = 0o755 << 16
                bundle.writestr(info, '#!/bin/sh\n')
            with patch.object(deb.subprocess, 'run', side_effect=build):
                self.assertEqual(deb.package(archive).name, 'TeleGraph-9.9.9-linux-amd64.deb')
        for path in ('/opt/telegraph/TeleGraph', '/usr/bin/telegraph', '/usr/share/applications/telegraph.desktop',
                     '/usr/share/icons/hicolor/512x512/apps/telegraph.png'):
            self.assertIn(path, seen['files'])
        self.assertFalse([path for path in seen['files'] if 'tg-ascii' in path.lower()])
        self.assertEqual(seen['links']['/usr/bin/telegraph'], '/opt/telegraph/TeleGraph')
        self.assertEqual(seen['links']['/usr/share/icons/hicolor/512x512/apps/org.tgas.desktop.selected.png'], 'telegraph.png')
        control = seen['control']
        self.assertEqual(control['Package'], 'telegraph')
        self.assertEqual((control['Provides'], control['Conflicts'], control['Replaces']), ('tg-ascii',) * 3)
        self.assertEqual(control['Maintainer'], 'TeleGraph <noreply@telegraph.invalid>')
        self.assertIn('Exec=/opt/telegraph/TeleGraph %U\n', seen['desktop'])
        self.assertIn('Icon=org.tgas.desktop.selected\n', seen['desktop'])


@unittest.skipIf(sys.platform == 'win32', 'Linux launchers lock their files with fcntl (POSIX only)')
class LinuxLauncherMigrationTests(unittest.TestCase):
    def sync(self, base, executable='/opt/telegraph/TeleGraph'):
        asset = base / 'logo.png'
        asset.write_bytes(b'logo')
        with patch.dict(os.environ, {'XDG_DATA_HOME': str(base)}), \
                patch.object(linux_runtime, 'SYSTEM_DESKTOP', base / 'missing-system.desktop'), \
                patch.object(linux_runtime, 'carry_gnome_pin') as pin, patch.object(linux_runtime, '_pin_checked', False), \
                patch.object(sys, 'executable', executable), patch.object(sys, 'frozen', True, create=True):
            linux_runtime.sync_launcher_icon(asset)
        return pin

    def test_ids_match_between_launcher_and_notifications(self):
        from tg_ascii.linux_notifications import DESKTOP_ENTRY
        self.assertEqual(linux_runtime.DESKTOP_ID, 'telegraph.desktop')
        self.assertEqual(DESKTOP_ENTRY + '.desktop', linux_runtime.DESKTOP_ID)
        self.assertEqual(linux_runtime.INSTALLED_EXECUTABLE, Path('/opt/telegraph/TeleGraph'))

    def test_old_managed_entry_moves_to_the_new_id(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            legacy = base / 'applications' / 'tg-ascii.desktop'
            legacy.parent.mkdir(parents=True)
            legacy.write_text('[Desktop Entry]\nType=Application\nName=Mi chat\nExec="/home/u/TeleGraph-5.1/TG-ASCII" %U\n'
                              'X-TeleGraph-Managed=true\n', encoding='utf-8')
            executable = (base / 'TeleGraph-5.1.1' / 'TeleGraph').resolve()
            pin = self.sync(base, str(executable))
            launcher = base / 'applications' / 'telegraph.desktop'
            self.assertFalse(legacy.exists())
            text = launcher.read_text(encoding='utf-8')
            self.assertIn(f'Exec="{executable}" %U\n', text)
            self.assertIn('X-TeleGraph-Managed=true', text)
            self.assertNotIn('TG-ASCII', text)
            pin.assert_called_once_with()

    def test_old_packaged_override_keeps_its_keys_with_the_new_command(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            legacy = base / 'applications' / 'tg-ascii.desktop'
            legacy.parent.mkdir(parents=True)
            legacy.write_text(linux_runtime.DESKTOP_ENTRY.format(command='/usr/bin/tg-ascii', icon='old') + 'X-Extra=keep\n',
                              encoding='utf-8')
            self.sync(base)
            text = (base / 'applications' / 'telegraph.desktop').read_text(encoding='utf-8')
            self.assertFalse(legacy.exists())
            self.assertIn('X-Extra=keep', text)
            self.assertIn('Exec=/usr/bin/telegraph %U', text)
            self.assertIn('Icon=' + linux_runtime.ICON_NAME, text)

    def test_someone_elses_tg_ascii_entry_is_left_alone(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            legacy = base / 'applications' / 'tg-ascii.desktop'
            legacy.parent.mkdir(parents=True)
            legacy.write_text('[Desktop Entry]\nExec=/bin/true\nName=Other\n', encoding='utf-8')
            self.sync(base)
            self.assertEqual(legacy.read_text(encoding='utf-8'), '[Desktop Entry]\nExec=/bin/true\nName=Other\n')
            self.assertIn('X-TeleGraph-Managed=true', (base / 'applications' / 'telegraph.desktop').read_text(encoding='utf-8'))

    def test_old_executable_name_is_not_managed(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            self.sync(base, '/home/u/TeleGraph-5.1/TG-ASCII')
            self.assertFalse((base / 'applications').exists())


class GnomePinTests(unittest.TestCase):
    def fake(self, listing, code=0):
        calls = []

        def run(command, **kwargs):
            calls.append(command)
            self.assertNotIn('LD_LIBRARY_PATH', kwargs['env'])
            return SimpleNamespace(returncode=code, stdout=listing if command[1] == 'get' else '')
        return run, calls

    def test_pinned_tg_ascii_becomes_telegraph_in_place(self):
        run, calls = self.fake("['org.gnome.Nautilus.desktop', 'tg-ascii.desktop', 'firefox.desktop']\n")
        with patch.dict(os.environ, {'LD_LIBRARY_PATH': '/bundle'}):
            self.assertTrue(linux_runtime.carry_gnome_pin(run))
        self.assertEqual(calls[-1], ['gsettings', 'set', 'org.gnome.shell', 'favorite-apps',
                                     "['org.gnome.Nautilus.desktop', 'telegraph.desktop', 'firefox.desktop']"])
        run, calls = self.fake("['tg-ascii.desktop', 'telegraph.desktop']")
        self.assertTrue(linux_runtime.carry_gnome_pin(run))
        self.assertEqual(calls[-1][-1], "['telegraph.desktop']")

    def test_nothing_changes_without_an_old_pin_or_with_an_unusual_list(self):
        for listing, code in (("['firefox.desktop']", 0), ('@as []', 0), ("['tg-ascii.desktop', \"it's.desktop\"]", 0),
                              ('not a list', 0), ('', 1)):
            with self.subTest(listing=listing):
                run, calls = self.fake(listing, code)
                self.assertFalse(linux_runtime.carry_gnome_pin(run))
                self.assertEqual([command[1] for command in calls], ['get'])

    def test_missing_gsettings_is_harmless(self):
        def run(command, **kwargs):
            raise FileNotFoundError('gsettings')
        self.assertFalse(linux_runtime.carry_gnome_pin(run))


class LinuxAutostartTests(unittest.TestCase):
    def test_login_entry_moves_to_telegraph_desktop(self):
        with tempfile.TemporaryDirectory() as home, patch.object(sys, 'platform', 'linux'), \
                patch.dict(os.environ, {}, clear=False) as env:
            env.pop('XDG_CONFIG_HOME', None)
            folder = Path(home) / '.config' / 'autostart'
            folder.mkdir(parents=True)
            legacy = folder / 'tg-ascii.desktop'
            legacy.write_text('[Desktop Entry]\nExec="/opt/tg-ascii/TG-ASCII"\n', encoding='utf-8')
            self.assertTrue(autostart.is_enabled(home))
            autostart.set_enabled(True, home)
            self.assertFalse(legacy.exists())
            self.assertTrue((folder / 'telegraph.desktop').is_file())
            self.assertTrue(autostart.is_enabled(home))
            legacy.write_text('[Desktop Entry]\n', encoding='utf-8')
            autostart.set_enabled(False, home)
            self.assertEqual(list(folder.iterdir()), [])
            self.assertFalse(autostart.is_enabled(home))


class WindowsInstallerTests(unittest.TestCase):
    def test_installer_installs_telegraph_exe_over_the_same_installation(self):
        script = (ROOT / 'tools/installer/installer.iss').read_text(encoding='utf-8')
        self.assertIn('#define MyAppExeName "TeleGraph.exe"', script)
        self.assertIn('AppId={{D37E6B41-7A85-42F3-9118-B5490AE84A22}', script)
        self.assertIn('Type: files; Name: "{app}\\{#LegacyExeName}"', script)
        self.assertIn('#define LegacyExeName "TG-ASCII.exe"', script)
        for folder in ('{autoprograms}', '{autodesktop}', 'User Pinned\\TaskBar'):
            self.assertIn(folder, script[script.index('procedure CurStepChanged'):])
        self.assertEqual(script.count('AppUserModelID: "org.tgas.desktop"'), 2)
        builder = (ROOT / 'tools/installer/build_installer_vm.ps1').read_text(encoding='utf-8')
        self.assertIn("'TeleGraph.exe'", builder)

    def test_notification_identities_do_not_change(self):
        from tg_ascii import windows_activation
        self.assertEqual(windows_activation.CLSID, '{1CB125E9-67B5-4D07-BF80-AEE48129FAD2}')
        with patch.object(sys, 'frozen', True, create=True), patch.object(sys, 'executable', '/opt/telegraph/TeleGraph'):
            self.assertEqual(autostart.bundle_identifier(), 'org.tgas.desktop')
        release = (ROOT / 'tools/build_release.py').read_text(encoding='utf-8')
        self.assertIn("info['CFBundleIdentifier'] = 'org.tgas.desktop'", release)


if __name__ == '__main__':
    unittest.main()
