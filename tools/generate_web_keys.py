"""Generate the mobile translation index from its source UI, retaining key order."""
import json
from pathlib import Path
import re
import runpy


MOBILE = Path(__file__).resolve().parents[1] / 'src/tg_ascii_mobile'
SCRIPTS = ('app.js', 'folder_manager.js', 'stories.js', 'wallpapers.js', 'media_gallery.js', 'mobile_controls.js',
           'forums.js', 'presentation.js', 'news.js', 'chat_export.js', 'downloads.js', 'ai_writer.js',
           'account_options.js', 'account_style.js', 'qr_card.js', 'home_icons.js', 'chat_themes.js', 'cloud.js', 'telegram_tools.js')


def index_text():
    script = ''.join((MOBILE / 'web' / name).read_text('utf-8') for name in SCRIPTS)
    start = script.index('const KEYS = [')
    block = script[start:script.index('];', start)]
    explicit = re.findall(r"'([^']*)'", block)
    literals = re.findall(r"\bt\('((?:[^'\\]|\\.)*)'", script)
    mobile = runpy.run_path(str(MOBILE / 'strings.py'))
    mobile_keys = mobile['MOBILE']
    explicit.extend(runpy.run_path(str(MOBILE / 'home_icon_keys.py'))['ICON_KEYS'])
    keys = dict.fromkeys([*explicit, *mobile_keys, *(re.sub(r"\\(.)", r"\1", key) for key in literals)])
    for key in (*mobile['NATIVE_PROFILE_LIST_KEYS'], *mobile['NATIVE_WINDOW_KEYS'], *mobile['NATIVE_COMPOSE_AI_KEYS'],
                *mobile['NATIVE_CHAT_KEYS'], *mobile['NATIVE_ACCESSIBILITY_KEYS'],
                *mobile['NATIVE_LIST_KEYS']):
        keys.pop(key, None)
        keys[key] = None
    return json.dumps(list(keys), ensure_ascii=False, separators=(',', ':')) + '\n'


if __name__ == '__main__':
    dest = MOBILE / 'web_keys.json'
    data = index_text()
    if not dest.exists() or dest.read_text('utf-8') != data:
        dest.write_text(data, encoding='utf-8')
