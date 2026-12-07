"""3.5.1: every text of the mobile interface has a translation (points 4 and 11 of PENDIENTES-3.5.1)."""
import ast
import importlib.util
import json
from pathlib import Path
import re
import unittest

from tg_ascii import i18n
from tg_ascii_mobile import strings, translations_mobile_351

LANGUAGES = ('ru', 'pl', 'ca', 'ca-valencia', 'uk', 'zh-Hans', 'ko', 'ja', 'it', 'pt', 'el', 'eu', 'gl', 'oc-aran',
             'an', 'ar', 'fr', 'nl', 'fi', 'be', 'ro', 'sv', 'nb', 'hi', 'th', 'bn', 'fil', 'ur', 'vi', 'he')
# Brand names that stay the same everywhere.
SAME_EVERYWHERE = {'Quit Tg-As', 'Telegram Premium'}


def translated(language, key):
    i18n.set_language(language)
    return i18n.tr(key)


class MobileTranslations351Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.previous = i18n.get_language()
        strings.install()

    @classmethod
    def tearDownClass(cls):
        i18n.set_language(cls.previous)

    def test_no_interface_text_is_left_untranslated_in_every_language(self):
        missing = []
        for key in strings.web_keys():
            if key in SAME_EVERYWHERE:
                continue
            english = translated('en', key)
            if not re.search('[A-Za-z]{3}', english):
                continue
            untranslated = [code for code in LANGUAGES if translated(code, key) == english]
            if len(untranslated) >= 20:
                missing.append(key)
        self.assertEqual(missing, [])

    def test_spanish_keys_added_in_351_have_english(self):
        for key in ('Pausar', 'Reanudar', 'Eliminar archivo', 'Guardar en galería', 'Guardado en la galería.',
                    'Historial de descargas', 'Historial de notificaciones', 'Limpiar', 'Historial borrado.'):
            self.assertNotEqual(translated('en', key), key)

    def test_rows_keep_their_placeholders(self):
        for language, rows in translations_mobile_351.ROWS.items():
            for key, row in zip(translations_mobile_351.KEYS, rows, strict=True):
                self.assertEqual(sorted(re.findall(r'\{\w+\}', key)), sorted(re.findall(r'\{\w+\}', row)),
                                 (language, key))

    def test_downloads_panel_is_part_of_the_translation_index(self):
        keys = set(strings.web_keys())
        self.assertTrue({'Pausar', 'Reanudar', 'Eliminar archivo',
                         '¿Eliminar el archivo descargado? No se puede deshacer.'} <= keys)
        self.assertEqual(translated('ja', 'Reanudar'), '再開')


ROOT = Path(__file__).resolve().parents[1]


def load_watch_tool():
    spec = importlib.util.spec_from_file_location('generate_watch_strings', ROOT / 'tools' / 'generate_watch_strings.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class WatchTranslations351Tests(unittest.TestCase):
    """Point 4: both watches show their texts in the app's language."""

    @classmethod
    def setUpClass(cls):
        cls.previous = i18n.get_language()
        strings.install()

    @classmethod
    def tearDownClass(cls):
        i18n.set_language(cls.previous)

    def test_apple_watch_table_is_up_to_date(self):
        tool = load_watch_tool()
        self.assertEqual((ROOT / 'watch' / 'watch_strings.json').read_text('utf-8'), tool.table_text())

    def test_apple_watch_texts_are_translated(self):
        tool = load_watch_tool()
        texts = [text for text in tool.watch_texts() if re.search('[A-Za-z]{3}', text)]
        table = json.loads(tool.table_text())
        missing = [text for text in texts if sum(text not in row for row in table.values()) >= 20]
        self.assertEqual(missing, [])

    def test_wear_os_texts_are_translated(self):
        keys = set()
        for path in (ROOT / 'src' / 'tg_ascii_watch').glob('*.py'):
            for node in ast.walk(ast.parse(path.read_text('utf-8'))):
                if (isinstance(node, ast.Call) and getattr(node.func, 'id', None) == 'tr' and node.args
                        and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str)):
                    keys.add(node.args[0].value)
        self.assertGreater(len(keys), 50)
        missing = []
        for key in sorted(keys):
            english = translated('en', key)
            if re.search('[A-Za-z]{3}', english) and sum(translated(code, key) == english for code in LANGUAGES) >= 10:
                missing.append(key)
        self.assertEqual(missing, [])


if __name__ == '__main__':
    unittest.main()
