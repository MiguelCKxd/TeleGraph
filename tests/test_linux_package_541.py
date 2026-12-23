"""Distribution contract without dpkg, executable code or a real binary."""
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import zipfile

from tools import package_deb as deb


def stub(machine=183, needs='GLIBC_2.35'):
    # Minimal ELF64 with a string table and a version-needs section.
    strings = b'\0libc.so.6\0' + needs.encode() + b'\0'
    offset = 64 + 3*64
    data = bytearray(offset)
    data[:6] = b'\x7fELF\x02\x01'
    struct.pack_into('<H', data, 18, machine)
    struct.pack_into('<Q', data, 40, 64)
    struct.pack_into('<HH', data, 58, 64, 3)
    struct.pack_into('<IIQQQQI', data, 128, 0, 3, 0, 0, offset, len(strings), 0)
    struct.pack_into('<IIQQQQI', data, 192, 0, 0x6ffffffe, 0, 0, offset+len(strings), 32, 1)
    return data + strings + struct.pack('<HHIIIIHHII', 1, 1, 1, 16, 0, 0, 0, 2, 11, 0)


@unittest.skipIf(sys.platform == 'win32', 'Linux package uses symlinks')
class PackagingTests(unittest.TestCase):
    def control(self, machine):
        seen = []
        def intercept(cmd, check):
            seen.append((Path(cmd[-2]) / 'DEBIAN/control').read_text(encoding='utf-8'))
        with tempfile.TemporaryDirectory() as folder:
            archive = Path(folder) / 'TeleGraph-5.4.1-linux-aarch64.zip'
            with zipfile.ZipFile(archive, 'w') as bundle:
                bundle.writestr(archive.stem+'/TeleGraph', stub(machine,'GLIBC_2.9'))
                bundle.writestr(archive.stem+'/_internal/libpython3.13.so.1.0', stub())
                bundle.writestr(archive.stem+'/_internal/libasound.so.2', stub(183,'GLIBC_2.43'))
            with patch.object(deb.subprocess, 'run', side_effect=intercept):
                deb.package(archive)
        return seen[0]

    def test_control_distinguishes_startup_from_optional_audio(self):
        control = self.control(183)
        self.assertIn('Depends: libc6 (>= 2.35),', control)
        self.assertIn('2.43', control)

    def test_arm_filename_cannot_relabel_an_x64_binary(self):
        with self.assertRaisesRegex(ValueError, 'ELF'):
            self.control(62)

    def test_linux_guide_names_installed_commands(self):
        root = Path(deb.ROOT)
        guide = (root / 'README.md').read_text(encoding='utf-8').split('## Instalar y actualizar en Linux')[1].split('##')[0]
        self.assertIn('`telegraph --version`', guide)
        self.assertIn('`./TeleGraph --demo`', guide)
