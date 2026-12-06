"""Remove the phone WebView's resources from the separate native Wear build."""
from pathlib import Path
import shutil


def prune_wear_web(project):
    project = Path(project).resolve()
    package = project / 'src/main/python/tg_ascii_mobile'
    web = package / 'web'
    if not package.resolve().is_relative_to(project) or web.is_symlink():
        raise ValueError('Refusing to prune a linked Wear resource directory')
    if not (package / 'web_keys.json').is_file():
        raise ValueError('The Wear translation index is missing')
    vendor = web / 'vendor'
    if vendor.is_symlink() or not (vendor / 'lottie-LICENSE.md').is_file():
        raise ValueError('The WebView resource license is missing or linked')
    for parent in (web, vendor):
        for item in parent.iterdir():
            if item in (vendor, vendor / 'lottie-LICENSE.md'):
                continue
            if item.is_dir() and not item.is_symlink():
                shutil.rmtree(item)
            else:
                item.unlink()
