"""Run the actual keyboard transition arithmetic without a device or an account."""
import shutil
import subprocess
import tempfile
from pathlib import Path
from unittest import TestCase, skipUnless


@skipUnless(shutil.which("swiftc"), "No Swift compiler")
class KeyboardTransfer(TestCase):
    def test_phone_tablet_short_windows_and_software_keyboard(self):
        src = (Path(__file__).resolve().parents[1] / 'native/ios/App/TGStickers.swift').read_text()
        dock = src.split('struct TGStickerDock: ViewModifier {', 1)[1]
        methods = dock[dock.index('static func preferredHeight('):dock.index('private func close()')]
        program = 'import Foundation\nenum Dock {\n' + methods + r"""
}
precondition(Dock.preferredHeight(lift: 258, compact: true, accessible: false, window: 390) == nil)
precondition(Dock.preferredHeight(lift: 0, compact: false, accessible: true, window: 900) == nil)
precondition(Dock.preferredHeight(lift: 0, compact: false, accessible: false, window: 420) == nil)
precondition(Dock.preferredHeight(lift: 500, compact: false, accessible: false, window: 1300) == 360)
let height = Dock.preferredHeight(lift: 303, compact: false, accessible: false, window: 843)!
precondition(height == 303)
for lift in stride(from: height, through: 0, by: -1) {
    let visible = Dock.visibleHeight(height, window: 843, field: 62, lift: lift, searching: false)
    precondition(visible + lift == height)
}
precondition(Dock.visibleHeight(height, window: 843, field: 62, lift: 303, searching: true) == 303)
precondition(Dock.visibleHeight(height, window: 600, field: 120, lift: 257, searching: true) == 78)
precondition(Dock.visibleHeight(height, window: 440, field: 190, lift: 250, searching: true) == 0)
"""
        with tempfile.TemporaryDirectory() as work:
            exe = Path(work) / 'dock'
            subprocess.run(['swiftc', '-swift-version', '6', '-', '-o', exe], input=program, text=True, check=True)
            subprocess.run([exe], check=True)
