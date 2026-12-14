"""5.0: App Store Connect warning 90626. Every SiriKit intent the iPhone app supports has English
example phrases in en.lproj/AppIntentVocabulary.plist."""
import ast
import re
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1] / 'tools'


class SiriVocabulary(unittest.TestCase):
    def test_every_supported_intent_has_examples(self):
        siri = (TOOLS / 'configure_siri.py').read_text()
        supported = set(re.findall(r"'(IN\w+Intent)'", siri.split('actions = ', 1)[1].split('\n', 1)[0]))
        patch = (TOOLS / 'patch_ids.py').read_text()
        phrases = ast.literal_eval(patch.split('SIRI_PHRASES = ', 1)[1].split('\n}\n', 1)[0] + '\n}')
        self.assertEqual(set(phrases), supported)
        for name, examples in phrases.items():
            self.assertTrue(examples and all('TeleGraph' in line for line in examples), name)

    def test_the_vocabulary_reaches_the_phone_bundle(self):
        patch = (TOOLS / 'patch_ids.py').read_text()
        self.assertIn('text = ios_siri_vocabulary(project, text)', patch)
        self.assertIn("path = en.lproj/AppIntentVocabulary.plist", patch)
        self.assertIn('AppIntentVocabulary.plist in Resources', patch)


if __name__ == '__main__':
    unittest.main()
