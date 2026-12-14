"""Read the mobile overlays prepared by tools/pack_languages.py in Briefcase."""
from collections import ChainMap
from collections.abc import Mapping
from functools import lru_cache
import json
from pathlib import Path
import zlib


def _load(path):
    return json.loads(zlib.decompress(path.read_bytes()))


class _Overlay(Mapping):
    def __init__(self, read, code):
        self.read = read
        self.code = code

    def __getitem__(self, key):
        return self.read(self.code)[key]

    def __iter__(self):
        return iter(self.read(self.code))

    def __len__(self):
        return len(self.read(self.code))


def install(i18n, catalogues):
    directory = Path(__file__).with_name('locales')
    try:
        index = _load(directory / 'index.zlib')
        if not (isinstance(index, dict) and
                all(isinstance(index.get(name), list) for name in ('keys', 'codes', 'rtl')) and
                all(isinstance(index.get(name), dict) for name in ('languages', 'translations', 'fallback'))):
            return False
    except (OSError, ValueError, zlib.error):
        # Source checkouts, previews and targets without a packed index.
        return False

    keys = index['keys']

    @lru_cache(maxsize=3)
    def read(code):
        try:
            values = _load(directory / (code + '.zlib'))
            if not isinstance(values, list):
                return {}
            return {key: value for key, value in zip(keys, values, strict=True)
                    if isinstance(value, str)}
        except (OSError, ValueError, TypeError, zlib.error):
            # A damaged optional language falls back to the shared catalogue.
            return {}

    for code in index['codes']:
        overlay = _Overlay(read, code)
        catalogues[code] = ChainMap(overlay, catalogues[code]) if code in catalogues else overlay
    catalogues['ro-MD'] = catalogues['ro']
    i18n.LANGUAGES.update(index['languages'])
    for code in i18n.LANGUAGES.keys() - index['languages'].keys():
        i18n.LANGUAGES.pop(code)
    i18n.RTL_LANGUAGES = frozenset(index['rtl'])
    i18n.TRANSLATIONS.update(index['translations'])
    i18n._SPANISH_FALLBACK.update(index['fallback'])
    return True
