"""Compare the release language data with the editable catalogues, offline."""
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile
import unittest
from zipfile import Path as ZipPath, ZipFile

import tg_ascii

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / 'tools'
CHECK = runpy.run_path(str(TOOLS / 'check_mobile_resources.py'))['check_languages']

# Use independent interpreters. strings.install() intentionally mutates the
# shared dictionaries once per process, as it does at the start of the app.
COMPARE = '''
import hashlib, json, sys
sys.path.insert(0, sys.argv[1])
from tg_ascii import i18n
from tg_ascii.translations import CATALOGUES
from tg_ascii_mobile import strings
strings.install()
strings.install()
assert CATALOGUES['ro-MD'] is CATALOGUES['ro']
assert len(i18n.LANGUAGES) >= 80
catalogues = {code: dict(labels) for code, labels in CATALOGUES.items()}
data = [catalogues, i18n.TRANSLATIONS, i18n._SPANISH_FALLBACK,
        list(i18n.LANGUAGES.items()), sorted(i18n.RTL_LANGUAGES)]
print(hashlib.sha256(json.dumps(data, sort_keys=True, ensure_ascii=False).encode()).hexdigest())
'''


def stage(app):
    # Copy only language sources, never a developer's credentials or build state.
    for source in (Path(tg_ascii.__file__).parent, ROOT / 'src/tg_ascii_mobile'):
        package = app / source.name
        shutil.copytree(source / 'locales', package / 'locales')
        for pattern in ('__init__.py', 'i18n.py', 'translations*.py', 'spanish_latam.py',
                        'home_icon_keys.py', 'packed_languages.py', 'strings.py', 'languages.py', 'web_keys.json'):
            for path in source.glob(pattern):
                shutil.copyfile(path, package / path.name)
    return app / 'tg_ascii_mobile'


def invoke(*args):
    return subprocess.check_output([sys.executable, '-I', '-B', *args], stderr=subprocess.PIPE)


class PackedLanguages(unittest.TestCase):
    def test_release_catalogues_match_all_source_texts_and_aliases(self):
        with tempfile.TemporaryDirectory() as temp:
            build = Path(temp)
            app = build / 'ios/xcode/TeleGraph/app'
            mobile = stage(app)
            expected = invoke('-c', COMPARE, app)
            invoke(TOOLS / 'pack_languages.py', build, 'ios')
            self.assertFalse(any((mobile / 'locales').glob('*.json')))
            self.assertFalse(list(mobile.glob('translations*.py')))
            self.assertTrue((app / 'tg_ascii/translations.py').is_file())
            CHECK(mobile)
            invoke(TOOLS / 'pack_languages.py', build, 'ios')
            self.assertEqual(invoke('-c', COMPARE, app), expected)
            invoke('-c', '''
import sys
sys.path.insert(0, sys.argv[1])
from tg_ascii.translations import CATALOGUES
from tg_ascii_mobile import strings
strings.install()
cache = CATALOGUES['lv'].read.cache_info
assert not cache().currsize
for code in ('lv', 'lv', 'da', 'tr', 'hr'):
    assert CATALOGUES[code]['Settings']
assert cache().currsize == 3 and cache().misses == 4
''', app)
            # A single broken pack must not affect other languages.
            (mobile / 'locales/lv.zlib').write_bytes(b'broken')
            invoke('-c', '''
import sys
sys.path.insert(0, sys.argv[1])
from tg_ascii import i18n
from tg_ascii_mobile import strings
strings.install()
i18n.set_language('lv')
assert i18n.tr('Settings') == 'Settings'
i18n.set_language('da')
assert i18n.tr('Settings') != 'Settings'
''', app)
            (mobile / 'locales/index.zlib').write_bytes(b'broken')
            invoke('-c', '''
import sys
sys.path.insert(0, sys.argv[1])
from tg_ascii import i18n
from tg_ascii_mobile import strings
strings.install()
i18n.set_language('es')
assert i18n.tr('Settings') == 'Ajustes'
''', app)

    def test_android_archive_keeps_every_language_and_detects_missing_packs(self):
        with tempfile.TemporaryDirectory() as temp:
            build = Path(temp)
            mobile = stage(build / 'android/gradle/app/src/main/python')
            expected = invoke('-c', COMPARE, mobile.parent)
            invoke(TOOLS / 'pack_languages.py', build, 'android')
            self.assertFalse(list(mobile.glob('translations*.py')))
            self.assertEqual(invoke('-c', COMPARE, mobile.parent), expected)
            path = build / 'app.imy'
            with ZipFile(path, 'w') as archive:
                for file in (mobile / 'locales').iterdir():
                    archive.write(file, 'tg_ascii_mobile/locales/' + file.name)
            with ZipFile(path) as archive:
                CHECK(ZipPath(archive) / 'tg_ascii_mobile')
            (mobile / 'locales/lv.zlib').unlink()
            with self.assertRaises(ValueError):
                CHECK(mobile)

    def test_old_builds_and_linked_resources(self):
        with tempfile.TemporaryDirectory() as temp:
            build = Path(temp)
            mobile = build / 'ios/xcode/TeleGraph/app/tg_ascii_mobile'
            mobile.mkdir(parents=True)
            CHECK(mobile)  # Previous releases had no packed loader.
            source = build / 'original'
            source.mkdir()
            (mobile / 'locales').symlink_to(source, target_is_directory=True)
            with self.assertRaises(subprocess.CalledProcessError) as failure:
                invoke(TOOLS / 'pack_languages.py', build, 'ios')
            self.assertIn(b'linked language resources', failure.exception.stderr)
