import importlib.util
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from tg_ascii_mobile import strings

TOOLS = Path(__file__).resolve().parents[1] / 'tools'


def tool(name):
    spec = importlib.util.spec_from_file_location(name, TOOLS / (name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class MobileIndexTests(TestCase):
    def test_committed_index_matches_current_features_and_mobile_keys_in_order(self):
        generator = tool('generate_web_keys')
        generated = generator.index_text()
        self.assertEqual((generator.MOBILE / 'web_keys.json').read_text('utf-8'), generated)
        self.assertEqual(tuple(json.loads(generated)), strings.web_keys())
        self.assertIn('Información del patrocinador', strings.web_keys())

    def test_wear_keeps_index_and_license_on_repeated_staging(self):
        prune = tool('prune_wear_web').prune_wear_web
        with TemporaryDirectory() as temp:
            stage = Path(temp)
            package = stage / 'src/main/python/tg_ascii_mobile'
            web = package / 'web'
            (web / 'vendor').mkdir(parents=True)
            index = package / 'web_keys.json'
            license_file = web / 'vendor/lottie-LICENSE.md'
            for path in (web / 'app.js', web / 'vendor/lottie_light.min.js', license_file):
                path.write_bytes(b'fixture')
            with self.assertRaises(ValueError):
                prune(stage)
            self.assertTrue((web / 'app.js').exists())
            index.write_bytes(b'["News"]')
            prune(stage)
            prune(stage)
            self.assertEqual(index.read_bytes(), b'["News"]')
            self.assertEqual([p for p in web.rglob('*') if p.is_file()], [license_file])
