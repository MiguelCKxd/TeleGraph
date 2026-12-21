"""File names of the generated projects and packages (5.1.1: TeleGraph, no longer TG-ASCII).

Briefcase names the iOS project after the phone app's ``formal_name`` in pyproject.toml:
``build/tg_ascii_mobile/ios/xcode/<formal_name>.xcodeproj``, its scheme and target, the
``<formal_name>.app`` it builds (and so the executable and the IPA), and the source folder
``<class name>/`` with ``<class name>-Info.plist``. Android packages land in
``dist/<formal_name>-<version>.apk``. The tools read those names here, never spelled out.

Only file names: the bundle ids (org.tgas.ios, org.tgas.android, org.tgas.wear), the App Group,
the Python packages (tg_ascii_mobile, tg_ascii_watch) and the data folders (tg-ascii) stay.
"""
from pathlib import Path
import tomllib
import unicodedata

ROOT = Path(__file__).resolve().parents[1]
_PROJECT = tomllib.loads((ROOT / 'pyproject.toml').read_text())['tool']['briefcase']
_APPS = _PROJECT['app']


def check_runtime_version(source, expected):
    """Stop packaging if Settings and Telegram would report a stale release."""
    import ast
    for node in ast.parse(source).body:
        if isinstance(node, ast.Assign) and any(
                isinstance(t, ast.Name) and t.id == '__version__' for t in node.targets):
            if ast.literal_eval(node.value) == expected:
                return
            break
    raise ValueError(f'Update tg_ascii_mobile.__version__ to match pyproject.toml ({expected})')


def class_name(formal_name):
    """Briefcase's make_class_name for a name that is already a valid start (TeleGraph -> TeleGraph)."""
    keep = {'Lu', 'Ll', 'Lt', 'Lm', 'Lo', 'Nl', 'Mn', 'Mc', 'Nd', 'Pc'}
    name = ''.join(ch for ch in formal_name if unicodedata.category(ch) in keep)
    if not name or not name[0].isalpha():
        raise ValueError(f'Unsupported formal name: {formal_name!r}')
    return name


PHONE = _APPS['tg_ascii_mobile']['formal_name']            # TeleGraph
WEAR = _APPS['tg_ascii_watch']['formal_name']              # TeleGraph Watch (Wear OS and Wear OS Legacy)
IOS_SOURCES = class_name(PHONE)                            # build/.../xcode/TeleGraph/
IOS_PROJECT = f'{PHONE}.xcodeproj'                         # TeleGraph.xcodeproj, scheme and target TeleGraph
IOS_APP = f'{PHONE}.app'                                   # TeleGraph.app/TeleGraph
IOS_INFO_PLIST = f'{IOS_SOURCES}-Info.plist'
# The Apple Watch app embedded in the phone (add_watch_target.py): TeleGraph.app/Watch/TeleGraphWatch.app.
# Its Xcode target and sources keep their folder name (watch/TGASCIIWatch); only the product is renamed.
WATCH_PRODUCT = 'TeleGraphWatch'
WATCH_APP = f'{WATCH_PRODUCT}.app'


def android_formal_name(app):
    return _APPS[app]['formal_name']


if __name__ == '__main__':
    # tools/*.sh: `python3 tools/app_names.py IOS_PROJECT`
    import sys
    check_runtime_version((ROOT / 'src/tg_ascii_mobile/__init__.py').read_text(), _PROJECT['version'])
    print(globals()[sys.argv[1]])
