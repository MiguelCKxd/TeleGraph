"""Release packaging removes only CPython regression data in its staging tree."""
from pathlib import Path
import importlib.util
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase

TOOLS = Path(__file__).resolve().parents[1] / 'tools'
spec = importlib.util.spec_from_file_location('prune_ios_support', TOOLS / 'prune_ios_support.py')
module = importlib.util.module_from_spec(spec)
sys.path.insert(0, str(TOOLS))  # app_names
try:
    spec.loader.exec_module(module)
finally:
    sys.path.remove(str(TOOLS))


class IOSSupportPackagingTests(TestCase):
    def test_regression_data_removed_without_altering_runtime_or_app_tests(self):
        with TemporaryDirectory() as directory:
            project = Path(directory)
            lib = project / 'Support/Python.xcframework/lib/python3.12'
            (lib / 'test/wheeldata').mkdir(parents=True)
            (lib / 'test/wheeldata/unneeded.whl').write_bytes(b'wheel')
            (lib / 'unittest').mkdir()
            (lib / 'unittest/__init__.py').write_bytes(b'keep unittest')
            (lib / 'asyncio').mkdir()
            (lib / 'asyncio/__init__.py').write_bytes(b'keep asyncio')
            (project / 'TeleGraph/app/test').mkdir(parents=True)
            (project / 'TeleGraph/app/test/needed.json').write_bytes(b'app data')
            result = module.prune_ios_support(project)
            self.assertEqual(result, {'removed_files': 1, 'removed_bytes': 5})
            self.assertFalse((lib / 'test').exists())
            self.assertEqual((lib / 'unittest/__init__.py').read_bytes(), b'keep unittest')
            self.assertEqual((lib / 'asyncio/__init__.py').read_bytes(), b'keep asyncio')
            self.assertEqual((project / 'TeleGraph/app/test/needed.json').read_bytes(), b'app data')
            self.assertEqual(module.prune_ios_support(project)['removed_files'], 0)

    def test_tools_and_qr_fixtures_are_excluded_but_runtime_and_licenses_survive(self):
        with TemporaryDirectory() as directory:
            project = Path(directory)
            stdlib = project / 'Support/Python.xcframework/lib/python3.12'
            for name in ('ensurepip', 'idlelib', 'encodings'):
                path = stdlib / name
                path.mkdir(parents=True)
                (path / '__init__.py').touch()
            for sdk in ('iphoneos', 'iphonesimulator'):
                qr = project / 'TeleGraph' / ('app_packages.' + sdk) / 'qrcode'
                (qr / 'tests').mkdir(parents=True)
                (qr / 'tests/test_example.py').touch()
                (qr / '__init__.py').touch()
                (qr / 'LICENSE').touch()
            self.assertEqual(module.prune_ios_support(project)['removed_files'], 4)
            self.assertTrue((stdlib / 'encodings/__init__.py').is_file())
            self.assertFalse((stdlib / 'ensurepip').exists())
            self.assertFalse((stdlib / 'idlelib').exists())
            self.assertTrue((qr / '__init__.py').is_file())
            self.assertTrue((qr / 'LICENSE').is_file())
            self.assertFalse((qr / 'tests').exists())

    def test_support_symlink_cannot_delete_global_runtime_files(self):
        with TemporaryDirectory() as directory, TemporaryDirectory() as external:
            project, global_lib = Path(directory), Path(external)
            support = project / 'Support/Python.xcframework/lib'
            support.mkdir(parents=True)
            (global_lib / 'test').mkdir()
            fixture = global_lib / 'test/fixture.bin'
            fixture.write_bytes(b'global')
            (support / 'python3.12').symlink_to(global_lib, target_is_directory=True)
            with self.assertRaises(ValueError):
                module.prune_ios_support(project)
            self.assertEqual(fixture.read_bytes(), b'global')

    def test_missing_staging_runtime_fails_before_archive(self):
        with TemporaryDirectory() as directory:
            with self.assertRaises(ValueError):
                module.prune_ios_support(Path(directory))

    def test_known_mac_launchers_removed_but_imported_libraries_and_other_tools_survive(self):
        with TemporaryDirectory() as directory:
            project = Path(directory)
            (project / 'Support/Python.xcframework/lib/python3.12').mkdir(parents=True)
            for platform in ('iphoneos', 'iphonesimulator'):
                packages = project / 'TeleGraph' / ('app_packages.' + platform)
                (packages / 'bin').mkdir(parents=True)
                for name in module.CONSOLE_SCRIPTS:
                    (packages / 'bin' / name).write_bytes(b'#!/bin/sh\n# host launcher\n')
                (packages / 'bin/unknown-runtime-tool').write_bytes(b'keep unknown executable')
                for name in ('qrcode', 'rsa', 'fontTools'):
                    (packages / name).mkdir()
                    (packages / name / '__init__.py').write_bytes(b'# imported runtime\n')
            result = module.prune_ios_support(project)
            self.assertEqual(result['removed_files'], 22)
            for packages in (project / 'TeleGraph').iterdir():
                self.assertEqual([p.name for p in (packages / 'bin').iterdir()], ['unknown-runtime-tool'])
                for name in ('qrcode', 'rsa', 'fontTools'):
                    self.assertEqual((packages / name / '__init__.py').read_bytes(), b'# imported runtime\n')
            self.assertEqual(module.prune_ios_support(project)['removed_files'], 0)

    def test_linked_console_directory_cannot_modify_the_build_mac(self):
        with TemporaryDirectory() as directory, TemporaryDirectory() as external:
            project, host = Path(directory), Path(external)
            (project / 'Support/Python.xcframework/lib/python3.12').mkdir(parents=True)
            packages = project / 'TeleGraph/app_packages.iphoneos'
            packages.mkdir(parents=True)
            (host / 'qr').write_bytes(b'#!/bin/sh\n# original host tool\n')
            (packages / 'bin').symlink_to(host, target_is_directory=True)
            with self.assertRaises(ValueError):
                module.prune_ios_support(project)
            self.assertTrue((host / 'qr').is_file())

    def test_unexpected_content_is_preserved_and_stops_packaging(self):
        with TemporaryDirectory() as directory:
            project = Path(directory)
            (project / 'Support/Python.xcframework/lib/python3.12').mkdir(parents=True)
            folder = project / 'TeleGraph/app_packages.iphoneos/bin'
            folder.mkdir(parents=True)
            (folder / 'fonttools').write_bytes(b'#!/bin/sh\n# standard launcher\n')
            (folder / 'qr').write_bytes(b'Unexpected binary runtime')
            with self.assertRaises(ValueError):
                module.prune_ios_support(project)
            self.assertTrue((folder / 'fonttools').exists())
            self.assertEqual((folder / 'qr').read_bytes(), b'Unexpected binary runtime')

    def test_only_named_cpython_312_device_and_simulator_extensions_are_removed(self):
        with TemporaryDirectory() as directory:
            project = Path(directory)
            support = project / 'Support/Python.xcframework'
            (support / 'lib/python3.12').mkdir(parents=True)
            for slice_name, arch, sdk in [('ios-arm64', 'arm64', 'iphoneos'),
                                          ('ios-arm64_x86_64-simulator', 'x86_64', 'iphonesimulator'),
                                          ('ios-arm64_x86_64-simulator', 'arm64', 'iphonesimulator')]:
                folder = support / slice_name / ('lib-' + arch) / 'python3.12/lib-dynload'
                folder.mkdir(parents=True)
                for name in (*module.NATIVE_TEST_MODULES, '_xxsubinterpreters', '_xxinterpchannels', '_ssl', '_test_unknown'):
                    (folder / f'{name}.cpython-312-{sdk}.so').write_bytes(b'x')
            future = support / 'ios-arm64/lib-arm64/python3.13/lib-dynload/_testcapi.cpython-313-iphoneos.so'
            future.parent.mkdir(parents=True)
            future.touch()
            self.assertEqual(module.prune_ios_support(project), {'removed_files':36, 'removed_bytes':36})
            self.assertEqual(len(list(support.rglob('*.so'))), 13)
            self.assertTrue(future.is_file())
            self.assertEqual(module.prune_ios_support(project)['removed_files'], 0)

    def test_linked_native_extension_preserves_every_slice_and_the_external_file(self):
        with TemporaryDirectory() as directory, TemporaryDirectory() as external:
            project = Path(directory)
            support = project / 'Support/Python.xcframework'
            (support / 'lib/python3.12').mkdir(parents=True)
            lib = support / 'ios-arm64/lib-arm64/python3.12/lib-dynload'
            lib.mkdir(parents=True)
            regular = lib / '_testbuffer.cpython-312-iphoneos.so'
            regular.touch()
            host = Path(external) / 'shared-library'
            host.write_bytes(b'preserve')
            (lib / '_testcapi.cpython-312-iphoneos.so').symlink_to(host)
            with self.assertRaises(ValueError):
                module.prune_ios_support(project)
            self.assertTrue(regular.exists())
            self.assertEqual(host.read_bytes(), b'preserve')

    def test_incremental_cleanup_removes_only_the_framework_with_the_expected_origin(self):
        import json
        import os
        import subprocess
        with TemporaryDirectory() as directory:
            project = Path(directory)
            (project / 'Support/Python.xcframework/lib/python3.12').mkdir(parents=True)
            app = project / 'Synthetic iPhone.app'
            for name, origin in [('_testcapi', 'python/lib/python3.12/lib-dynload/_testcapi.cpython-312-iphonesimulator.fwork'),
                                 ('xxlimited', 'app_packages/other/module.fwork'), ('_xxsubinterpreters', 'keep')]:
                framework = app / 'Frameworks' / f'{name}.framework'
                framework.mkdir(parents=True)
                (framework / f'{name}.origin').write_text(origin + '\n')
            source = 'install_python Support/Python.xcframework app app_packages'
            patched = module.clean_incremental_frameworks(json.dumps(source))
            self.assertEqual(patched, module.clean_incremental_frameworks(patched))
            shell = json.loads(patched).removesuffix(source)
            subprocess.run(['/bin/sh', '-ec', shell], check=True, env={**os.environ, 'PROJECT_DIR':str(project),
                           'CODESIGNING_FOLDER_PATH':str(app), 'PLATFORM_NAME':'iphonesimulator'})
            self.assertFalse((app / 'Frameworks/_testcapi.framework').exists())
            self.assertTrue((app / 'Frameworks/xxlimited.framework').is_dir())
            self.assertTrue((app / 'Frameworks/_xxsubinterpreters.framework').is_dir())


class PhoneOnlyStandardLibrary(TestCase):
    """4.2: Tk, the turtle demos, 2to3 and pydoc's help topics leave the phone; what the app imports stays."""

    UNUSED = ('tkinter', 'turtledemo', 'lib2to3', 'pydoc_data')
    KEPT = ('encodings', 'asyncio', 'email', 'json')

    def test_unused_packages_are_removed_and_the_runtime_stays(self):
        with TemporaryDirectory() as directory:
            project = Path(directory)
            stdlib = project / 'Support/Python.xcframework/lib/python3.12'
            for name in self.UNUSED + self.KEPT:
                (stdlib / name).mkdir(parents=True)
                (stdlib / name / '__init__.py').touch()
            self.assertEqual(module.prune_ios_support(project)['removed_files'], len(self.UNUSED))
            for name in self.UNUSED:
                self.assertFalse((stdlib / name).exists(), name)
            for name in self.KEPT:
                self.assertTrue((stdlib / name / '__init__.py').is_file(), name)
