"""Publisher-only: wrap a Linux release folder into a .deb for Ubuntu/Debian.

    python3 tools/package_deb.py releases/TeleGraph-<edition>-linux-<arch>.zip

Writes TeleGraph-<edition>-linux-amd64.deb or TeleGraph-<edition>-linux-arm64.deb.
APT identifies both packages as telegraph for upgrades.
Installs to /opt/telegraph, with /usr/bin/telegraph, a menu entry and the icon.
Each user's data stays in ~/.tg-ascii (removing the package keeps it).

5.1.1: up to 5.1 the package was called tg-ascii (/opt/tg-ascii, /usr/bin/tg-ascii).
telegraph conflicts with, replaces and provides tg-ascii, so installing it over
an older version removes the old package in the same step; dpkg never touches
the users' data folders.
"""
import mmap
import os
import struct
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import stat
import zipfile

ROOT = Path(__file__).resolve().parents[1]
ARCHITECTURES = {'aarch64': 'arm64', 'arm64': 'arm64', 'x86_64': 'amd64', 'amd64': 'amd64'}
DEPENDS = ('libc6, libportaudio2, libsndfile1, libnotify-bin, xdg-utils, '
           'gir1.2-ayatanaappindicator3-0.1 | gir1.2-appindicator3-0.1, libgtk-3-0t64 | libgtk-3-0')
sys.path.insert(0, str(ROOT))
from tg_ascii import EXECUTABLE_NAME
from tg_ascii.linux_runtime import DESKTOP_ENTRY, DESKTOP_ID, ICON_NAME, INSTALLED_EXECUTABLE

PACKAGE = 'telegraph'
LEGACY_PACKAGE = 'tg-ascii'
DESKTOP = DESKTOP_ENTRY.format(command=str(INSTALLED_EXECUTABLE), icon=ICON_NAME)


def elf_requirements(data, arch):
    """DT_NEEDED and non-weak GLIBC requirements from little-endian ELF64."""
    def unpack(fmt, pos):
        return struct.unpack_from('<' + fmt, data, pos)

    if data[4:6] != b'\x02\x01' or unpack('H', 18)[0] != {'arm64': 183, 'amd64': 62}[arch]:
        raise ValueError(f'ELF architecture does not match {arch}')
    offset, = unpack('Q', 40)
    step, count = unpack('HH', 58)
    if step != 64 or not count:
        raise ValueError('Missing ELF section table')
    sections = [unpack('IIQQQQI', offset+i*step) for i in range(count)]
    needed, floor = [], ()
    for _, kind, _, _, start, size, link in sections:
        if kind not in (6, 0x6ffffffe):  # SHT_DYNAMIC and SHT_GNU_verneed
            continue
        base, length = sections[link][4:6]
        def name(index):
            end = data.find(b'\0', base+index, base+length)
            if end < 0:
                raise ValueError('Invalid ELF string table')
            return data[base+index:end]
        if kind == 6:
            for pos in range(start, start+size, 16):
                tag, index = unpack('qQ', pos)
                if tag == 1:
                    needed.append(name(index).decode('ascii'))
            continue
        pos = start
        while pos < start+size:
            _, number, _, aux, advance = unpack('HHIII', pos)
            item = pos+aux
            for _ in range(number):
                _, flags, _, index, following = unpack('IHHII', item)
                version = re.fullmatch(rb'GLIBC_(\d+(?:\.\d+)+)', name(index))
                if version and not flags & 2:  # VER_FLG_WEAK
                    floor = max(floor, tuple(map(int, version[1].split(b'.'))))
                item += following
            if not advance:
                break
            pos += advance
    return needed, floor


def linux_abi(app, arch):
    """Inspect the staged files, never run them or infer versions from the build host."""
    modules, roots, complete = {}, [], ()
    for path in app.rglob('*'):
        if path.is_symlink() or not path.is_file():
            continue
        with path.open('rb') as binary:
            if binary.read(4) != b'\x7fELF':
                continue
            with mmap.mmap(binary.fileno(), 0, access=mmap.ACCESS_READ) as data:
                needed, floor = elf_requirements(data, arch)
        complete = max(complete, floor)
        # PyInstaller loads Python dynamically, and Tk is part of the GUI.
        if path.name == EXECUTABLE_NAME or path.name.startswith(('libpython', '_tkinter.')):
            roots.append(path.name)
        if path.parent in (app, app / '_internal') or path.name not in modules:
            modules[path.name] = needed, floor
    startup, seen = (), set()
    while roots:
        name = roots.pop()
        if name in seen or name not in modules:
            continue
        seen.add(name)
        needed, floor = modules[name]
        startup = max(startup, floor)
        roots.extend(needed)
    return tuple('.'.join(map(str, level)) for level in (startup, complete))


def linux_readme(app, machine):
    startup, complete = linux_abi(app, ARCHITECTURES[machine])
    return (f'TeleGraph para Linux {machine}\n\n'
            'Extrae todo el ZIP en una carpeta nueva conservando permisos y enlaces.\n'
            'Abre ./TeleGraph en una sesión gráfica. Comprueba la versión con\n'
            './TeleGraph --version o usa ./TeleGraph --demo sin cuenta.\n'
            'Si instalaste el DEB, inicia con telegraph y actualiza con otro DEB.\n'
            f'glibc para el arranque de Python y Tk ≥ {startup}. El conjunto de bibliotecas\n'
            f'incluidas requiere glibc ≥ {complete}. Compruébala con getconf GNU_LIBC_VERSION.\n\n')


def package(archive, output=None):
    archive = Path(archive)
    match = re.match(r'(?:TeleGraph|TG-ASCII)-(.+)-linux-([a-z0-9_]+)\.zip$', archive.name)
    if not match:
        raise SystemExit(f'Unexpected archive name: {archive.name}')
    edition, machine = match.groups()
    architecture = ARCHITECTURES.get(machine)
    if architecture is None:
        raise SystemExit(f'Unknown architecture: {machine}')
    version = re.sub(r'[^0-9A-Za-z.+~-]', '', edition)
    output = Path(output) if output else archive.parent
    with tempfile.TemporaryDirectory() as temporary:
        tree = Path(temporary) / 'root'
        with zipfile.ZipFile(archive) as bundle:
            links = []
            for info in bundle.infolist():
                mode = info.external_attr >> 16
                if stat.S_ISLNK(mode):
                    links.append(info)  # 3.0.0.2: libraries shared through relative links
                else:
                    bundle.extract(info, temporary)
            # zipfile does not restore Unix modes: put them back from the archive.
            for info in bundle.infolist():
                mode = info.external_attr >> 16
                if mode and not stat.S_ISLNK(mode):
                    os.chmod(Path(temporary) / info.filename, mode & 0o777)
            for info in links:
                target = bundle.read(info).decode('utf-8')
                if target.startswith('/') or '..' in Path(target).parts:
                    raise SystemExit(f'Unsafe link in archive: {info.filename}')
                (Path(temporary) / info.filename).symlink_to(target)
        app = Path(temporary) / archive.stem
        target = tree / INSTALLED_EXECUTABLE.parent.relative_to('/')
        target.parent.mkdir(parents=True)
        shutil.move(str(app), target)
        (target / EXECUTABLE_NAME).chmod(0o755)
        (tree / 'usr' / 'bin').mkdir(parents=True)
        os.symlink(str(INSTALLED_EXECUTABLE), tree / 'usr' / 'bin' / PACKAGE)
        applications = tree / 'usr' / 'share' / 'applications'
        applications.mkdir(parents=True)
        (applications / DESKTOP_ID).write_text(DESKTOP, encoding='utf-8')
        icons = tree / 'usr' / 'share' / 'icons' / 'hicolor' / '512x512' / 'apps'
        icons.mkdir(parents=True)
        shutil.copyfile(ROOT / 'tg_ascii' / 'assets' / 'logo-title-short-dark.png', icons / (PACKAGE + '.png'))
        (icons / (ICON_NAME + '.png')).symlink_to(PACKAGE + '.png')
        control = tree / 'DEBIAN'
        control.mkdir()
        # dpkg-deb needs standard modes whatever the builder's umask is.
        for path in [tree, *tree.rglob('*')]:
            if path.is_symlink():
                continue
            if path.is_dir():
                path.chmod(0o755)
            else:
                path.chmod(0o755 if path.stat().st_mode & 0o111 else 0o644)
        size = sum(path.stat().st_size for path in tree.rglob('*') if path.is_file() and not path.is_symlink()) // 1024
        startup, complete = linux_abi(target, architecture)
        depends = DEPENDS.replace('libc6,', f'libc6 (>= {startup}),', 1) if startup else DEPENDS
        details = f' All bundled libraries together require glibc >= {complete}.\n' if complete else ''
        (control / 'control').write_text(
            f'Package: {PACKAGE}\nVersion: {version}\nArchitecture: {architecture}\n'
            f'Maintainer: TeleGraph <noreply@telegraph.invalid>\nInstalled-Size: {size}\n'
            f'Depends: {depends}\n'
            f'Provides: {LEGACY_PACKAGE}\nConflicts: {LEGACY_PACKAGE}\nReplaces: {LEGACY_PACKAGE}\n'
            'Section: net\nPriority: optional\n'
            'Description: Unofficial Telegram desktop client with an ASCII look\n'
            ' Chats, folders, media, stickers, notifications, offline use and more.\n' + details, encoding='utf-8')
        destination = output / f'TeleGraph-{version}-linux-{architecture}.deb'
        subprocess.run(['dpkg-deb', '--root-owner-group', '--build', str(tree), str(destination)], check=True)
        return destination


if __name__ == '__main__':
    print(package(*sys.argv[1:3]))
