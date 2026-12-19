"""The phone core may only import shared-core modules that the phone builds ship.

tools/prune_core.py leaves the desktop-only (Tk) modules out of src/tg_ascii; an import of one of them
fails only at run time, and a surrounding `except Exception` would hide it for good (5.1: voice messages
were never marked as played on Telegram for that reason)."""
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
CORE = ROOT / 'src' / 'tg_ascii'
PHONE = ROOT / 'src' / 'tg_ascii_mobile'
IMPORT = re.compile(r'^\s*(?:from|import)\s+tg_ascii\.([A-Za-z0-9_]+)', re.MULTILINE)


@unittest.skipUnless((CORE / 'CORE_REVISION').exists(), 'the shared core is not synced (tools/sync_core.sh)')
class PhoneCoreImports(unittest.TestCase):
    def test_every_shared_core_import_is_shipped(self):
        missing = []
        for path in sorted(PHONE.rglob('*.py')):
            for module in IMPORT.findall(path.read_text(encoding='utf-8')):
                if not (CORE / f'{module}.py').exists() and not (CORE / module).is_dir():
                    missing.append(f'{path.relative_to(ROOT)}: tg_ascii.{module}')
        self.assertEqual(missing, [])


if __name__ == '__main__':
    unittest.main()
