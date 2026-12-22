"""Install custom icon components into the phone variant only."""
import re
import shutil
from pathlib import Path


def install_home_icons(manifest, resources):
    source = Path(__file__).with_name('home')
    components = (source / 'components.xml').read_text(encoding='utf-8')
    manifest = re.sub(r'[ \t]*<!-- telegraph home icons -->.*?<!-- /telegraph home icons -->\n?',
                      '', manifest, flags=re.DOTALL)
    if manifest.count('</application>') != 1:
        raise ValueError('Expected one application in AndroidManifest.xml')
    shutil.copytree(source / 'res', resources, dirs_exist_ok=True)
    return re.sub(r'[ \t]*</application>', components + '    </application>', manifest)
