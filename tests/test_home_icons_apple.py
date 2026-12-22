"""Private home screen icons, invoked from Shortcuts or from the local iOS web host."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


IOS = Path(__file__).resolve().parents[1] / 'native' / 'ios' / 'App'


class AppleHomeIcons(unittest.TestCase):
    def test_account_routing_and_lock(self):
        action = (IOS / 'TGHomeIcons.swift').read_text()
        root = (IOS / 'TGRootView.swift').read_text()
        for requirement in (
            '.requiresLocalDeviceAuthentication', '.foreground(.immediate)', 'client.windowAccount == nil',
            '!locked', '!accounts.isEmpty', 'stage == .chooseAccount || stage == .ready', 'currentRevision', 'self.select(target)',
            'self.choose(target, ask:', 'TGHomeIconLibrary.shared.take()'
        ):
            self.assertIn(requirement, action)
        self.assertIn('if homePhase == .active { store.followHomeIcon() }', root)
        self.assertNotIn('chatOpen(', action)
        self.assertNotIn('openPeer(', action)

    def test_entry_points(self):
        editor = (IOS / 'TGHomeIconViews.swift').read_text()
        self.assertIn('case "a:home_icons": show(.homeIcons)', (IOS / 'TGSettingsLook.swift').read_text())
        self.assertIn('if settings.current()', (IOS / 'TGSettingsViews.swift').read_text())
        for part in ('showHomeIconsInWindow:accounts:language:', 'closeHomeIcons', 'TGHomeIconCanvas',
                     '.fileImporter(', 'PhotosPicker(', 'text("Clipboard")', 'TGHomeIconCamera',
                     'TGPhotoRender.decode', 'ImageRenderer(', 'contentType: .png', 'side: 1024',
                     'shortcuts://create-shortcut', 'icon.code.uuidString', '.localOnly: true'):
            self.assertIn(part, editor)
        self.assertNotIn('URLSession', editor)

    @unittest.skipUnless(sys.platform == 'darwin' and shutil.which('swiftc'), 'requires the Apple Swift SDK')
    def test_store_edits_and_revocation(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            main = path / 'Test.swift'
            main.write_text(r'''
import Foundation

@main struct QA {
    @MainActor static func main() throws {
        let root = URL(fileURLWithPath: CommandLine.arguments[1], isDirectory: true)
        let repo = TGHomeIconLibrary(directory: root)
        let image = Data([10, 11, 12])
        var first = TGHomeIcon()
        first.account = "qa-account-a"
        first.title = "Work"
        let a = try repo.save(first, png: image, expected: repo.revision)
        var second = TGHomeIcon()
        second.account = "qa-account-b"
        let b = try repo.save(second, png: Data([7]), expected: repo.revision)
        let last = try repo.save(TGHomeIcon(), png: image, expected: repo.revision)
        let restored = TGHomeIconLibrary(directory: root)
        let records = try restored.all()
        precondition(records == [last, b, a])
        precondition(a.code != b.code && a.code != a.id)
        try restored.activate(a.code)
        precondition(restored.take() == "qa-account-a" && restored.take() == nil)
        try restored.activate(last.code)
        precondition(restored.take() == "__last__")
        var edit = a
        edit.shape = .rounded
        edit.turns = 3
        edit.zoom = 2
        edit.x = -0.5
        edit.background = .gradient
        edit.radius = 0.3
        let changed = try restored.save(edit, png: nil, expected: restored.revision)
        let untouched = try restored.image(changed)
        precondition(changed == edit && untouched == image && changed.corner == 0.3)
        let original = CGSize(width: 720, height: 480)
        let doubled = changed.imageSize(original, side: 160)
        precondition(doubled.width == 480 && doubled.height == 320)
        let limited = changed.position(CGSize(width: -55, height: 55), image: original)
        precondition(limited.width > -1.5 && limited.height < 2)
        edit.reset()
        precondition(edit.shape == .automatic && edit.zoom == 1 && edit.turns == 0 && edit.x == 0)
        let updated = try restored.save(edit, png: Data([4,5]), expected: restored.revision)
        precondition(updated.source != changed.source && updated.id == a.id)
        precondition((try? restored.image(changed)) == nil)
        let oldRevision = restored.revision
        try restored.activate(b.code)
        restored.forget("qa-account-b")
        precondition(restored.take() == nil)
        precondition((try? restored.activate(b.code)) == nil)
        precondition((try? restored.save(b, png: image, expected: oldRevision)) == nil)
        try restored.activate(last.code)
        try restored.remove(last)
        precondition(restored.take() == nil)
        precondition((try? restored.activate(last.code)) == nil)
        precondition((try? restored.image(last)) == nil)
        let files = try FileManager.default.contentsOfDirectory(atPath: root.path)
        precondition(files.filter { $0.hasSuffix(".png") }.count == 2)
        restored.forget("")
        precondition((try? restored.activate(a.code)) == nil)
        precondition((try? restored.image(updated)) == nil)
        precondition((try? restored.all()) == [])
        precondition(!FileManager.default.fileExists(atPath: root.path))
    }
}
''')
            binary = path / 'HomeIconTest'
            subprocess.run(['swiftc', '-parse-as-library', '-swift-version', '6',
                            str(IOS / 'TGHomeIconLibrary.swift'), str(main), '-o', str(binary)], check=True)
            subprocess.run([str(binary), str(path / 'icons')], check=True)
