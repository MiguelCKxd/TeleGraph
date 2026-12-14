"""The bundled web feed in Chromium with local synthetic data."""
from pathlib import Path
import shutil
import subprocess
import unittest


NODE = shutil.which('node')


class NewsWeb(unittest.TestCase):
    @unittest.skipUnless(NODE, 'Requires Node')
    def test_feed_and_settings(self):
        script = Path(__file__).with_name('news_43_browser.cjs')
        result = subprocess.run([NODE, str(script)], text=True, capture_output=True, timeout=60)
        if result.returncode == 77:
            self.skipTest('Requires Playwright and Chromium')
        self.assertEqual(result.returncode, 0, result.stderr)
