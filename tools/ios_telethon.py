"""Preserve Python's exact import name when staging wheels on a case-insensitive Mac."""
from pathlib import Path
import sys


def telethon_package(folder, *, repair=False):
    folder = Path(folder)
    temporary = folder / '.telegraph-telethon-rename'
    matches = [p for p in folder.iterdir() if p.name.casefold() == 'telethon' or p == temporary]
    if len(matches) != 1:
        raise ValueError(f'Expected exactly one Telethon package in {folder}, found {len(matches)}')
    source = matches[0]
    required = ('__init__.py', 'tl/functions/feed.py', 'tl/types/feed.py')
    if source.is_symlink() or not source.is_dir() or not all((source / name).is_file() for name in required):
        raise ValueError(f'Incomplete Telethon feed package in {folder}')
    if source.name == 'telethon':
        return
    if not repair:
        raise ValueError(f'Python requires the exact import directory telethon, found {source.name}')
    # A direct case-only rename may preserve the old spelling. Both moves are
    # within this staging directory. A retry can finish an interrupted rename.
    if source != temporary:
        source.rename(temporary)
    temporary.rename(folder / 'telethon')
    telethon_package(folder)


if __name__ == '__main__':
    telethon_package(Path(sys.argv[1]))  # Signed archives are verified read-only.
