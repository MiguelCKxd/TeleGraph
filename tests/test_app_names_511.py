"""5.1.1: the files of the apps are named TeleGraph; identifiers and data folders do not change."""
import importlib.util
from pathlib import Path
import re
import sys
import tomllib
import unittest

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / 'tools'
spec = importlib.util.spec_from_file_location('telegraph_app_names_test', TOOLS / 'app_names.py')
names = importlib.util.module_from_spec(spec)
spec.loader.exec_module(names)
CONFIG = tomllib.loads((ROOT / 'pyproject.toml').read_text())['tool']['briefcase']


class AppNames(unittest.TestCase):
    def test_generated_projects_and_packages_are_named_telegraph(self):
        self.assertEqual(CONFIG['project_name'], 'TeleGraph')
        self.assertEqual((names.PHONE, names.WEAR), ('TeleGraph', 'TeleGraph Watch'))
        self.assertEqual((names.IOS_PROJECT, names.IOS_APP, names.IOS_SOURCES, names.IOS_INFO_PLIST),
                         ('TeleGraph.xcodeproj', 'TeleGraph.app', 'TeleGraph', 'TeleGraph-Info.plist'))
        self.assertEqual(names.WATCH_APP, 'TeleGraphWatch.app')
        self.assertEqual(names.android_formal_name('tg_ascii_watch'), 'TeleGraph Watch')

    def test_source_folder_follows_briefcase(self):
        try:
            from briefcase.config import make_class_name
        except ImportError:
            self.skipTest('Briefcase is not installed')
        for formal in ('TeleGraph', 'TeleGraph Watch', 'TG-ASCII'):
            self.assertEqual(names.class_name(formal), make_class_name(formal))

    def test_identifiers_and_data_folders_stay(self):
        # Briefcase's ids come from bundle + app name; patch_ids.py replaces them with the store ids.
        self.assertEqual(CONFIG['bundle'], 'org.tgas')
        self.assertEqual(set(CONFIG['app']), {'tg_ascii_mobile', 'tg_ascii_watch'})
        patch = (TOOLS / 'patch_ids.py').read_text()
        self.assertIn("IOS_ID = 'org.tgas.ios'", patch)
        # The Android ids live in patch_ids.py, or in play_config.py on the Google Play branch.
        android = patch + ''.join(path.read_text() for path in (TOOLS / 'android').glob('play_config.py'))
        for identifier in ("'org.tgas.android'", "'org.tgas.wear'"):
            self.assertIn(identifier, android)
        watch = (TOOLS / 'add_watch_target.py').read_text()
        self.assertIn("PRODUCT_BUNDLE_IDENTIFIER = {bundle}.watchkitapp;", watch)
        self.assertIn("bundle='org.tgas.ios'", watch)
        app = (ROOT / 'src/tg_ascii_mobile/app.py').read_text()
        self.assertIn("Path.home() / 'Library' / 'Application Support' / 'tg-ascii'", app)
        self.assertIn("return default / 'tg-ascii'", app)

    def test_tools_do_not_spell_the_old_file_names(self):
        old = re.compile(r"TG-ASCII\.(?:xcodeproj|app)|TGASCIIWatch\.app|-scheme TG-ASCII|TGASCII-Info|'TGASCII'|TGASCII/")
        for path in [*TOOLS.glob('*.py'), *TOOLS.glob('*.sh'), *(TOOLS / 'ios').glob('*')]:
            with self.subTest(path=path.name):
                self.assertIsNone(old.search(path.read_text(errors='replace')))
        archive = (TOOLS / 'archive_ios.sh').read_text()
        self.assertIn('xcodebuild archive -project "$project.xcodeproj" -scheme "$project"', archive)
        self.assertIn('app_names.py" IOS_APP', archive)
        self.assertIn('app_names.py" WATCH_APP', archive)
        build = (TOOLS / 'build.sh').read_text()
        self.assertIn('xcodebuild build -project "$project.xcodeproj" -scheme "$project"', build)
        # An Xcode project generated as TG-ASCII.xcodeproj is set aside and created again, not deleted.
        self.assertIn('! -d build/$app/ios/xcode/$project.xcodeproj', build)
        self.assertIn('mv build/$app/ios "$stale"', build)
        # Android: Briefcase's dist/<formal_name>-<version>.apk, read from pyproject.toml.
        package = (TOOLS / 'package_android.sh').read_text()
        self.assertIn("config['app'][sys.argv[1]]['formal_name']", package)
        self.assertIn('unsigned="$here/dist/$formal_name-$version.apk"', package)

    def test_watch_target_builds_telegraph_watch(self):
        sys.path.insert(0, str(TOOLS))
        try:
            import add_watch_target
        finally:
            sys.path.remove(str(TOOLS))
        self.assertEqual(add_watch_target.PROJECT.parent.name, 'TeleGraph.xcodeproj')
        source = (TOOLS / 'add_watch_target.py').read_text()
        self.assertIn("PRODUCT_NAME = {WATCH_PRODUCT};", source)
        self.assertIn("path = {WATCH_APP}; sourceTree = BUILT_PRODUCTS_DIR", source)


if __name__ == '__main__':
    unittest.main()
