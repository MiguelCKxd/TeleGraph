"""Desktop integrations omitted from the phone and watch have no mobile callers."""
import ast
from pathlib import Path
import runpy
import unittest

import tg_ascii


ROOT = Path(__file__).resolve().parents[1]
CORE = Path(tg_ascii.__file__).parent


def imports(path, shared):
    for node in ast.walk(ast.parse(path.read_bytes())):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.startswith('tg_ascii.'):
                    yield alias.name.split('.')[1]
        elif isinstance(node, ast.ImportFrom):
            module = node.module or ''
            if node.level == 1 and shared:
                if module:
                    yield module.split('.')[0]
                else:
                    yield from (alias.name for alias in node.names)
            elif module == 'tg_ascii':
                yield from (alias.name for alias in node.names)
            elif module.startswith('tg_ascii.'):
                yield module.split('.')[1]
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            # Also catch explicit dynamic imports such as __import__('tg_ascii.…').
            if node.value.startswith('tg_ascii.'):
                yield node.value.split('.')[1]


class MobileCorePackagingTests(unittest.TestCase):
    def test_mobile_imports_no_desktop_helpers_even_lazily(self):
        prune = runpy.run_path(str(ROOT / 'tools/prune_core.py'))
        dead = prune['desktop_only'](CORE)
        helpers = prune['DESKTOP_TOOLS']
        for path in CORE.glob('*.py'):
            if path.stem not in dead:
                self.assertFalse(helpers.intersection(imports(path, True)), path)
        for folder in ('src/tg_ascii_mobile', 'src/tg_ascii_watch', 'watch', 'tv', 'tools'):
            for path in (ROOT / folder).rglob('*.py'):
                self.assertFalse(helpers.intersection(imports(path, False)), path)
