"""Settings, device sessions and Wear must agree with the release being built."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import tomllib
import unittest
from unittest.mock import patch

from tg_ascii_mobile import __version__
from tg_ascii_mobile.core import Core
from tools.app_names import check_runtime_version

ROOT = Path(__file__).resolve().parents[1]
VERSION = tomllib.loads((ROOT / 'pyproject.toml').read_text())['tool']['briefcase']['version']


class ReleaseVersionTests(unittest.TestCase):
    def test_settings_version(self):
        self.assertEqual(__version__, VERSION)
        with patch.dict(os.environ), TemporaryDirectory() as data:
            for platform in ('iOS', 'Android'):
                core = Core(Path(data), platform)
                try:
                    self.assertEqual(core.state_snapshot()['version'], VERSION)
                finally:
                    core.loop.close()

    def test_build_rejects_stale_or_missing_version(self):
        check_runtime_version((ROOT / 'src/tg_ascii_mobile/__init__.py').read_text(), VERSION)
        for source in ('', "__version__ = '0.0.0'"):
            with self.assertRaisesRegex(ValueError, 'pyproject.toml'):
                check_runtime_version(source, VERSION)
