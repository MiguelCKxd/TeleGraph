"""Validate the generated catalogue and platform-specific resources before signing."""
from io import BytesIO
import json
from pathlib import Path
import sys
from zipfile import Path as ZipPath, ZipFile
import zlib

INDEX = Path(__file__).resolve().parents[1] / 'src/tg_ascii_mobile/web_keys.json'


def check_languages(package):
    """Check all mobile overlays in the actual Apple bundle or Chaquopy archive."""
    directory = package / 'locales'
    index = directory / 'index.zlib'
    if not index.is_file() and not any((package / name).is_file()
                                       for name in ('packed_languages.py', 'packed_languages.pyc')):
        return  # Packages before the compiled mobile catalogues.
    data = json.loads(zlib.decompress(index.read_bytes()))
    expected = set(data['codes'])
    packs = {p.name[:-5]: p for p in directory.iterdir() if p.name.endswith('.zlib') and p.name != 'index.zlib'}
    if expected != packs.keys() or not (set(data['languages']) - {'en', 'ro-MD'}) <= expected:
        raise ValueError('Incomplete mobile language packs')
    for code, path in packs.items():
        labels = json.loads(zlib.decompress(path.read_bytes()))
        if len(labels) != len(data['keys']) or not any(labels):
            raise ValueError(f'Incomplete language pack: {code}')


def check_android(path, app):
    prefix = 'base/' if path.suffix == '.aab' else ''
    with ZipFile(path) as outer:
        def inner(name):
            return ZipFile(BytesIO(outer.read(prefix + 'assets/chaquopy/' + name + '.imy')))
        with inner('app') as modules, inner('requirements-common') as requirements:
            check_languages(ZipPath(modules) / 'tg_ascii_mobile')
            if modules.read('tg_ascii_mobile/web_keys.json') != INDEX.read_bytes():
                raise ValueError('Incorrect Android mobile translation index')
            web = {i.filename.removeprefix('tg_ascii_mobile/web/') for i in modules.infolist()
                   if not i.is_dir() and i.filename.startswith('tg_ascii_mobile/web/')}
            licence = 'vendor/lottie-LICENSE.md'
            if app == 'tg_ascii_watch' and web != {licence}:
                raise ValueError('Unexpected Wear WebView resources')
            if app == 'tg_ascii_mobile' and not {licence, 'index.html', 'app.js', 'news.js'} <= web:
                raise ValueError('Phone WebView resources are incomplete')
            if any(n.startswith('qrcode/tests/') for n in requirements.namelist()):
                raise ValueError('Packaged QR regression tests')
            if not {'qrcode/main.py', 'qrcode/main.pyc'}.intersection(requirements.namelist()):
                raise ValueError('Missing QR code generation module')


def check_apple(phone):
    check_languages(phone / 'app/tg_ascii_mobile')
    if (phone / 'app/tg_ascii_mobile/web_keys.json').read_bytes() != INDEX.read_bytes():
        raise ValueError('Incorrect Apple mobile translation index')
    stdlib, = (phone / 'python/lib').glob('python3.*')
    if stdlib.name == 'python3.12':
        from prune_ios_support import NATIVE_TEST_MODULES
        for name in NATIVE_TEST_MODULES:
            if (phone / 'Frameworks' / f'{name}.framework').exists() or any((stdlib / 'lib-dynload').glob(f'{name}.*')):
                raise ValueError(f'Native CPython test or sample in iOS bundle: {name}')
    from prune_ios_support import DEVELOPMENT_PACKAGES
    excluded = ('test', 'idlelib', 'ensurepip')
    if any((stdlib / name).exists() for name in DEVELOPMENT_PACKAGES) or (phone / 'app_packages/qrcode/tests').exists():
        raise ValueError('Development resources in the phone runtime')
    from app_names import WATCH_APP
    watch = phone / 'Watch' / WATCH_APP
    with ZipFile(watch / 'python-stdlib.zip') as std, ZipFile(watch / 'app_packages.zip') as packages:
        if any(n.partition('/')[0] in excluded for n in std.namelist()) or any(
                n.startswith('qrcode/tests/') for n in packages.namelist()):
            raise ValueError('Development resources in the Watch runtime')
        if 'encodings/__init__.py' not in std.namelist() or 'qrcode/main.py' not in packages.namelist():
            raise ValueError('Incomplete Watch runtime')


if __name__ == '__main__':
    target, path = sys.argv[1:]
    if target == 'ios':
        check_apple(Path(path))
    elif target in ('tg_ascii_mobile', 'tg_ascii_watch'):
        check_android(Path(path), target)
    else:
        raise SystemExit('Unknown mobile target')
