"""Run the same queue the native colour delegate uses, without requiring UIKit."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path


class ColourOnMac(unittest.TestCase):
    @unittest.skipUnless(shutil.which('swiftc'), 'Swift compiler required')
    def test_continuous_only_click_and_last_drag_value(self):
        source = (Path(__file__).resolve().parents[1] / 'native/ios/App/TGSettingsViews.swift').read_text()
        start = source.index('@MainActor\nfinal class TGColourUpdates')
        code = source[start:source.index('/// The system', start)]
        self.assertIn('continuous: continuously)', source)
        self.assertNotIn('guard !continuously else', source)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)
            (path / 'Main.swift').write_text('import Foundation\n' + code + """
@main struct Check {
    @MainActor static func main() async throws {
        var colours = [String]()
        var inFlight = false
        let q = TGColourUpdates { value in
            precondition(!inFlight)
            inFlight = true
            colours.append(value)
            try? await Task.sleep(nanoseconds: 20_000_000)
            inFlight = false
            return true
        }
        // Mac: no final event, no dismissal.
        q.select("#1177aa", continuous: true)
        for _ in 0..<120 where colours.isEmpty { try await Task.sleep(nanoseconds: 10_000_000) }
        precondition(colours == ["#1177aa"])
        for i in 0...200 { q.select(String(i), continuous: true) }
        q.select("#00ff00", continuous: true)
        q.flush()
        q.flush()
        q.select("#00ff00", continuous: false)
        for _ in 0..<120 where colours.count < 2 { try await Task.sleep(nanoseconds: 10_000_000) }
        q.select("#1177aa", continuous: false)
        for _ in 0..<120 where colours.count < 3 { try await Task.sleep(nanoseconds: 10_000_000) }
        precondition(colours == ["#1177aa", "#00ff00", "#1177aa"])
    }
}
""")
            subprocess.run(['swiftc', '-parse-as-library', 'Main.swift', '-o', 'check'],
                           cwd=path, check=True, timeout=90)
            subprocess.run([str(path / 'check')], cwd=path, check=True, timeout=8)

    def test_reset_compares_with_current_value_in_each_section(self):
        app = Path(__file__).resolve().parents[1] / 'native/ios/App'
        settings = (app / 'TGSettings.swift').read_text().split('func colour(_ row:', 1)[1].split('func act(', 1)[0]
        self.assertIn('guard current()', settings)
        self.assertIn('case "e:": value = look["effects"]?[name]', settings)
        self.assertIn('case "p:": value = presentation[name]', settings)
        self.assertIn('default: value = text(name)', settings)

    def test_refresh_is_mounted_even_without_a_global_image(self):
        app = Path(__file__).resolve().parents[1] / 'native/ios/App'
        views = (app / 'TGWallpaperViews.swift').read_text()
        host = views.split('struct TGChatBackdropView:', 1)[1].split('struct TGWallpaperPicture:', 1)[0]
        self.assertLess(host.index('Color.clear.overlay'), host.index('switch wallpapers.backdrop(peer)'))
        self.assertIn('wallpapers.refresh(peer)', host)
        self.assertIn('TGPictureCache.key(url, side: 0)', views)
        self.assertIn('loadedAsset == asset ? picture : nil', views)
        model = (app / 'TGWallpapers.swift').read_text().split('func update(_ appearance:', 1)[1].split('func follow()', 1)[0]
        self.assertIn('lookOwner == store.account, lookOwner != nil', model)
        self.assertIn('appearance?["chats"]?.object == nil { return }', model)
        self.assertIn('if lookOwner != store.account', model)
