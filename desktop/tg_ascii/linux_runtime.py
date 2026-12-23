"""Linux startup details for the packaged app (1.5.5).

PyInstaller's GObject hook points GI_TYPELIB_PATH at the bundle only. The
tray icon's AppIndicator typelib comes from the system (the .deb depends on
gir1.2-ayatanaappindicator3-0.1), so the system folders are added after the
bundled one. Nothing here runs on macOS or Windows.
"""
import ast
from configparser import ConfigParser, Error as ConfigError
import glob
from pathlib import Path
import re
import subprocess
from tempfile import NamedTemporaryFile
import os
from io import StringIO
import sys

from . import EXECUTABLE_NAME

SYSTEM_TYPELIBS = ('/usr/lib/*-linux-gnu/girepository-1.0', '/usr/lib/girepository-1.0',
                   '/usr/lib64/girepository-1.0')


def prepare():
    if not sys.platform.startswith('linux'):
        return
    current = [part for part in os.environ.get('GI_TYPELIB_PATH', '').split(os.pathsep) if part]
    for pattern in SYSTEM_TYPELIBS:
        for folder in sorted(glob.glob(pattern)):
            if folder not in current and os.path.isdir(folder):
                current.append(folder)
    if current:
        os.environ['GI_TYPELIB_PATH'] = os.pathsep.join(current)


DESKTOP_ID = 'telegraph.desktop'
ICON_NAME = 'org.tgas.desktop.selected'
SYSTEM_DESKTOP = Path('/usr/share/applications') / DESKTOP_ID
INSTALLED_EXECUTABLE = Path('/opt/telegraph') / EXECUTABLE_NAME
# The .deb's own Exec lines. Up to 5.1 the package was tg-ascii, installed in
# /opt/tg-ascii/TG-ASCII with the desktop ID tg-ascii.desktop; an entry with
# an old line moves to the matching new one.
PACKAGED_COMMANDS = (f'{INSTALLED_EXECUTABLE} %U', '/usr/bin/telegraph %U', 'telegraph %U')
LEGACY_DESKTOP_ID = 'tg-ascii.desktop'
LEGACY_COMMANDS = dict(zip(('/opt/tg-ascii/TG-ASCII %U', '/usr/bin/tg-ascii %U', 'tg-ascii %U'), PACKAGED_COMMANDS))
MARKER = 'X-TeleGraph-Managed'
DESKTOP_ENTRY = """[Desktop Entry]
Type=Application
Name=TeleGraph
GenericName=Telegram client
Comment=Unofficial Telegram client with an ASCII look
Exec={command} %U
Icon={icon}
Terminal=false
Categories=Network;InstantMessaging;Chat;
Keywords=telegram;chat;messages;
StartupWMClass=Tg-ascii
"""


def _write_new(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as handle:
        temporary = Path(handle.name)
        try:
            handle.write(content)
            handle.flush()
            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)


def _desktop_string(value):
    return str(value).replace('\\', '\\\\').replace('\n', '\\n').replace('\r', '\\r').replace('\t', '\\t')


def desktop_argument(value):
    # Exec is a desktop-entry argument list, not a shell command. A filename
    # containing % must survive field-code expansion and reserved characters
    # inside the double quotes need a second escaping layer in the key file.
    quoted = str(value).replace('%', '%%')
    for char in ('\\', '"', '`', '$'):
        quoted = quoted.replace(char, '\\' + char)
    return _desktop_string('"' + quoted + '"')


def schedule_launcher_icon(app, asset, name):
    """Serialize desktop I/O outside Tk. Keep only the newest waiting update."""
    import asyncio
    if getattr(app, '_launcher_busy', False):
        app._launcher_next = (asset, name)
        return
    app._launcher_busy = True

    def finished(_):
        app._launcher_busy = False
        pending = app.__dict__.pop('_launcher_next', None)
        if pending and not app.closed and not app.closing:
            schedule_launcher_icon(app, *pending)

    app.worker.submit(asyncio.to_thread(sync_launcher_icon, asset, name), finished, finished)


def sync_launcher_icon(asset, name=None):
    """Update the user's existing desktop ID, including its pinned GNOME icon."""
    if not getattr(sys, 'frozen', False):
        return
    executable = Path(sys.executable).resolve()
    if executable.name != EXECUTABLE_NAME or (INSTALLED_EXECUTABLE.is_file() and executable != INSTALLED_EXECUTABLE.resolve()):
        return
    base = Path(os.environ.get('XDG_DATA_HOME') or Path.home() / '.local/share')
    try:
        import fcntl
        folder = base / 'telegraph' / 'launcher-icons'
        folder.mkdir(parents=True, exist_ok=True)
        with (folder / '.update.lock').open('a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            _sync_desktop_entry(executable, Path(asset), base, folder, name)
    except (OSError, UnicodeError, ConfigError, KeyError):
        # An invalid or read-only desktop override must not break the window icon.
        return
    global _pin_checked
    if not _pin_checked and ((base / 'applications' / DESKTOP_ID).is_file() or SYSTEM_DESKTOP.is_file()):
        _pin_checked = True
        carry_gnome_pin()


def _own_entry(text):
    """(entry, managed) when the desktop entry is this app's; None for anyone else's."""
    entry = ConfigParser(interpolation=None, strict=False, delimiters=('=',))
    entry.optionxform = str
    entry.read_string(text)
    main = entry['Desktop Entry']
    if main.get(MARKER) == 'true':
        return entry, True
    if main.get('Exec') in PACKAGED_COMMANDS or main.get('Exec') in LEGACY_COMMANDS:
        return entry, False
    return None


def _legacy_entry(launcher):
    """5.1.1: the user's tg-ascii.desktop from an older version, when it is ours."""
    legacy = launcher.with_name(LEGACY_DESKTOP_ID)
    if launcher.exists() or legacy.is_symlink() or not legacy.is_file():
        return None, ''
    try:
        text = legacy.read_text(encoding='utf-8')
        return (legacy, text) if _own_entry(text) else (None, '')
    except (OSError, UnicodeError, ConfigError, KeyError):
        return None, ''  # Someone else's file: left as it is.


def _sync_desktop_entry(executable, asset, base, folder, name=None):
    name = ' '.join(str(name or 'TeleGraph').split())[:64] or 'TeleGraph'
    launcher = base / 'applications' / DESKTOP_ID
    if launcher.is_symlink() or (launcher.exists() and not launcher.is_file()):
        return
    legacy, old = _legacy_entry(launcher)
    if launcher.exists():
        old = launcher.read_text(encoding='utf-8')
    entry = None
    if old:
        found = _own_entry(old)
        if found is None:
            return
        entry = None if found[1] else found[0]
    # Keep a stable GIcon. Replacing the Icon key makes GNOME detach a
    # running window from the object used by the pinned launcher.
    theme = base / 'icons' / 'hicolor'
    themed = theme / '512x512' / 'apps' / (ICON_NAME + '.png')
    selected = folder / 'selected.png'
    if themed.is_symlink():
        if themed.readlink() != selected:
            return
    elif themed.exists():
        return
    if selected.is_symlink() or (selected.exists() and not selected.is_file()):
        return
    image = asset.read_bytes()
    changed = not selected.exists() or image != selected.read_bytes()
    if changed:
        _write_new(selected, image)
    if not themed.is_symlink():
        themed.parent.mkdir(parents=True, exist_ok=True)
        themed.symlink_to(selected)
        changed = True
    content = DESKTOP_ENTRY.format(command=desktop_argument(executable), icon=ICON_NAME).replace(
        '\nName=TeleGraph\n', '\nName=' + _desktop_string(name) + '\n', 1) + MARKER + '=true\n'
    if entry is not None:
        # An older same-app user entry may also have custom keys or desktop actions.
        main = entry['Desktop Entry']
        main.update({'Name': _desktop_string(name), 'Icon': ICON_NAME, 'StartupWMClass': 'Tg-ascii'})
        main['Exec'] = LEGACY_COMMANDS.get(main['Exec'], main['Exec'])
        for key in tuple(main):
            if key.startswith('Name[') and main[key] in ('TG-ASCII', 'Tg-As'):
                main[key] = 'TeleGraph'
        buffer = StringIO()
        entry.write(buffer, space_around_delimiters=False)
        content = buffer.getvalue()
    # Debian already supplies the canonical entry. Leave its path and
    # identity in place on the first launch as well as on later launches.
    use_system = not old and executable == INSTALLED_EXECUTABLE and SYSTEM_DESKTOP.is_file()
    if not use_system and (content != old or legacy is not None):
        _write_new(launcher, content.encode('utf-8'))
        changed = True
    if legacy is not None:
        # Its settings now live in telegraph.desktop; the old ID would be a second launcher.
        legacy.unlink(missing_ok=True)
        changed = True
    if changed:
        # GNOME rescans icon themes on desktop changes. Announce the icon
        # without modifying any launcher fields or leaving a second entry.
        os.utime(themed.parent)
        os.utime(theme)
        launcher.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=launcher.parent, prefix='telegraph-icon-', suffix='.desktop') as notice:
            notice.write(b'[Desktop Entry]\nHidden=true\n')
            notice.flush()


_pin_checked = False
_PLAIN_ID = re.compile(r'[\w.+@-]+')


def system_environment():
    """Use host libraries in external programs without changing this process."""
    env = dict(os.environ)
    # PyInstaller points LD_LIBRARY_PATH at the bundle; system tools need the original value.
    if 'LD_LIBRARY_PATH_ORIG' in env:
        env['LD_LIBRARY_PATH'] = env['LD_LIBRARY_PATH_ORIG']
    else:
        env.pop('LD_LIBRARY_PATH', None)
    return env


def carry_gnome_pin(run=subprocess.run):
    """5.1.1: a GNOME favourite pinned as tg-ascii.desktop now names telegraph.desktop.

    Only that one item changes and the order of the dock is kept. Any other
    desktop, a missing gsettings or an unusual list leaves everything as it is."""
    env = system_environment()
    try:
        current = run(['gsettings', 'get', 'org.gnome.shell', 'favorite-apps'],
                      capture_output=True, text=True, timeout=2, env=env)
        if current.returncode:
            return False
        text = current.stdout.strip()
        favourites = ast.literal_eval(text[4:] if text.startswith('@as ') else text)
        if (not isinstance(favourites, list) or LEGACY_DESKTOP_ID not in favourites
                or not all(isinstance(item, str) and _PLAIN_ID.fullmatch(item) for item in favourites)):
            return False
        updated = []
        for item in favourites:
            item = DESKTOP_ID if item == LEGACY_DESKTOP_ID else item
            if item not in updated:
                updated.append(item)
        value = '[' + ', '.join(f"'{item}'" for item in updated) + ']'
        return run(['gsettings', 'set', 'org.gnome.shell', 'favorite-apps', value],
                   capture_output=True, text=True, timeout=2, env=env).returncode == 0
    except (OSError, ValueError, SyntaxError, subprocess.SubprocessError):
        return False
