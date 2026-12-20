"""Compile mobile translations once in the generated app, never in the sources.

Run from patch_ids.py in a fresh interpreter. Snapshot the shared catalogues
before strings.install() mutates them, then keep just the changed entries, in
a common key order. All overlay precedence rules stay in strings.install().
"""
import json
from pathlib import Path
import sys
import zlib


def encode(data):
    return zlib.compress(json.dumps(data, ensure_ascii=False, separators=(',', ':')).encode(), 9)


def differences(current, previous):
    if previous.keys() - current.keys():
        raise ValueError('The mobile overlay unexpectedly removed a shared label')
    return {key: text for key, text in current.items() if previous.get(key) != text}


def ios_sources():
    """app_names.IOS_SOURCES, loaded by path: this script runs isolated (-I), without tools/ on sys.path."""
    import importlib.util
    spec = importlib.util.spec_from_file_location('telegraph_app_names', Path(__file__).with_name('app_names.py'))
    names = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(names)
    return names.IOS_SOURCES


def pack(build, platform):
    subdir = {'ios': f'ios/xcode/{ios_sources()}/app', 'android': 'android/gradle/app/src/main/python'}
    build = Path(build).resolve()
    app = build / subdir[platform]
    directory = app / 'tg_ascii_mobile/locales'
    if directory.resolve() != directory or any(path.is_symlink() for path in directory.iterdir()):
        raise ValueError('Refusing to edit linked language resources')
    if not (app / 'tg_ascii_mobile/packed_languages.py').is_file():
        raise ValueError('Missing mobile language loader')
    index = directory / 'index.zlib'
    if index.exists() and not any(directory.glob('*.json')):
        return  # Re-running patch_ids.py on the same staged app.

    sys.path.insert(0, str(app))
    from tg_ascii import i18n
    from tg_ascii.translations import CATALOGUES
    from tg_ascii_mobile import languages, strings

    sources = [directory / (code + '.json') for code in languages.PACKS]
    # The runtime can fall back to English for a damaged pack. A build must
    # instead fail before removing any staged JSON source.
    for source in sources:
        data = json.loads(source.read_bytes())
        if not data or not isinstance(data, dict) or not all(isinstance(v, str) for v in data.values()):
            raise ValueError(f'Invalid mobile language resource: {source.name}')
    index.unlink(missing_ok=True)
    desktop = {code: dict(labels) for code, labels in CATALOGUES.items()}
    translations = i18n.TRANSLATIONS.copy()
    fallback = i18n._SPANISH_FALLBACK.copy()
    strings.install()
    # Only the modules actually consumed by strings.install() are input tables.
    # Shared tg_ascii catalogues, the loader and the source tree stay intact.
    tables = [path for path in directory.parent.glob('translations*.py')
              if 'tg_ascii_mobile.' + path.stem in sys.modules]
    if not tables or any(path.is_symlink() for path in tables):
        raise ValueError('Missing or linked mobile translation tables')
    if CATALOGUES['ro-MD'] is not CATALOGUES['ro']:
        raise ValueError('The Romanian language alias has changed')
    overlays = {code: differences(dict(labels), desktop.get(code, {}))
                for code, labels in CATALOGUES.items() if code != 'ro-MD'}
    keys = sorted(set().union(*overlays.values()))
    for code, labels in overlays.items():
        (directory / (code + '.zlib')).write_bytes(encode([labels.get(key) for key in keys]))
    index.write_bytes(encode({
        'keys': keys, 'codes': list(overlays),
        'languages': i18n.LANGUAGES, 'rtl': sorted(i18n.RTL_LANGUAGES),
        'translations': differences(i18n.TRANSLATIONS, translations),
        'fallback': differences(i18n._SPANISH_FALLBACK, fallback),
    }))
    for source in sources + tables:
        source.unlink()


if __name__ == '__main__':
    pack(*sys.argv[1:])
