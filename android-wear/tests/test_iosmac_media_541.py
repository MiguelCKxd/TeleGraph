"""Small Swift fixtures for a Mac scene moving between displays or being reactivated."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

APP = Path(__file__).resolve().parents[1] / 'native/ios/App'


def read(name):
    return (APP / (name + '.swift')).read_text()


def section(src, begin, end):
    at = src.index(begin)
    return src[at:src.index(end, at)]


def program():
    media, listing, emoji, sticker, walls = map(read, (
        'TGMedia', 'TGChatListView', 'TGInlineEmoji', 'TGStickerMotion', 'TGWallpaperViews'))
    cache = section(listing, '@MainActor enum TGPictureCache', '/// 4.2: a list picture')
    cache = cache.replace('URLSession.shared.data(from: url)', 'awaitFixture(url)')
    details = section(media, '@MainActor\nfinal class TGImageRequests', '    nonisolated static func fetch(')
    details = details.replace('NotificationCenter.default.addObserver', '_ = NotificationCenter.default.addObserver')
    tile = section(walls, 'struct TGGalleryTile:', '/// Keep all three choices')
    props = section(tile, '    @State private var picture:', '    private var fill:').replace('@State ', '')
    known = '\n'.join(line for line in tile.splitlines() if line.startswith(('        let request =', '        let known =')))
    load = tile.split('.task(id:', 1)[1].split(') {', 1)[1].split('\n            }\n    }')[0]
    adjust = read('TGWide').split('    private func divider(total:', 1)[1].split(
        '.accessibilityAdjustableAction { step in', 1)[1].split('\n        }')[0]
    frame = section(emoji, 'TGEmojiRenderer(frames: ', '))').split('frames: ')[1]
    loop = section(sticker, '    static func load(_ url: URL, size: Int)', '        guard still.object')
    return r"""
import Foundation
""" + section(read("TGWide"), "struct TGDividerDrag {", "\n}\n") + "}\n" + r"""
import CoreGraphics
enum UIApplication { static let didReceiveMemoryWarningNotification = Notification.Name("fixture") }
struct Bitmap: Sendable { let bytesPerRow = 40, height = 10 }
final class UIImage: Sendable {
    let px: Int
    var cgImage: Bitmap? { .init() }
    var size: CGSize { .init(width: px, height: px) }
    let scale: CGFloat = 1
    init(_ px: Int) { self.px = px }
    init?(data: Data) { px = 2048 }
    func byPreparingForDisplay() async -> UIImage? { self }
    func byPreparingThumbnail(ofSize size: CGSize) async -> UIImage? { UIImage(Int(size.width)) }
}
actor Fetch {
    var count = 0, port = 65001
    var blocked: CheckedContinuation<Void, Never>?
    func move() { port += 1 }
    func accept(_ url: URL) -> Bool { url.port == port }
    func read(_ url: URL, _ pixels: Int) async -> UIImage? {
        count += 1
        if url.path == "/late", pixels == 512 {
            await withCheckedContinuation { blocked = $0 }
        }
        return UIImage(pixels)
    }
    func resume() { blocked?.resume(); blocked = nil }
}
let fixture = Fetch()
func awaitFixture(_ url: URL) async throws -> (Data, URLResponse) {
    guard await fixture.accept(url) else { throw URLError(.cannotConnectToHost) }
    return (Data(), HTTPURLResponse(url: url, statusCode: 200, httpVersion: nil, headerFields: nil)!)
}
""" + cache + "\nextension TGPictureCache { static func evict() { pictures.removeAllObjects() } }\n" + details + '''
    nonisolated static func fetch(_ url: URL, pixels: Int) async -> UIImage? {
        await fixture.read(url, pixels)
    }
}
typealias TGGalleryWallpaper = String
@MainActor final class Wallpapers {
    let account: String? = "A"
    var store: Wallpapers { self }
    var base = "https://example.invalid:65001"
    func wallpaperURL(_ file: String, preview: Bool) -> URL {
        URL(string: base + "/chat-wallpaper?account=A&name=" + file + "&preview=1")!
    }
    func preview(_ record: String) async -> URL? { wallpaperURL(record, preview: true) }
}
@MainActor final class Tile {
    let wallpapers = Wallpapers(), record = "grid"
    var scale: CGFloat = 1
''' + props + '''
    func show() async -> Int {
        await load()
        return picture?.px ?? 0
    }
    func load() async {
''' + known + load + '''
    }
}
struct Split {
    enum Step { case increment, decrement }
    let total: CGFloat = 900, grip: CGFloat = 14
    var windows: Split { self }
    func saveSide(width: Double) { print("divider", Int(width)) }
    func adjust(_ step: Step, width: CGFloat) {
''' + adjust + '''
    }
}
@MainActor enum Motion {
    typealias Loop = NSNumber
    static let cache = NSCache<NSString, Loop>()
''' + loop + '''
        return nil
    }
}
struct Key { let play: Bool }
func rendered(_ key: Key, _ request: String, _ frameSource: String?) -> [String: Int] {
    let frames = ["slot":1]
    _ = (request, frameSource)
    return ''' + frame + '''
}
@main struct Run {
    @MainActor static func main() async {
        let first = URL(string: "https://example.invalid:65001/test?window_account=A&t=a")!
        let second = URL(string: "https://example.invalid:65001/test?window_account=B&t=b")!
        let a = await TGPictureCache.load(first, side: 54, scale: 1)
        let b = await TGPictureCache.load(first, side: 54, scale: 2)
        let c = await TGPictureCache.load(second, side: 54, scale: 1)
        print("avatar", a?.px ?? 0, b?.px ?? 0, a !== c)
        let small = await TGThumbnails.sharp(first, pixels: 512)
        let large = await TGThumbnails.sharp(first, pixels: 896)
        let reuse = await TGThumbnails.sharp(first, pixels: 512)
        print("photo", small?.px ?? 0, large?.px ?? 0, reuse === large, await fixture.count)
        let late = URL(string: "https://example.invalid/late")!
        let low = Task { await TGThumbnails.sharp(late, pixels: 512) }
        while await fixture.blocked == nil { await Task.yield() }
        let high = Task { await TGThumbnails.sharp(late, pixels: 896) }
        for _ in 0..<100 where await fixture.count < 4 { try? await Task.sleep(for: .milliseconds(1)) }
        await fixture.resume()
        _ = await low.value
        let actual = await high.value
        print("race", actual?.px ?? 0, TGThumbnails.sharpCached(late)?.px ?? 0)
        let gallery = Tile()
        print("cold", await gallery.show())
        await fixture.move()
        let other = Tile()
        other.wallpapers.base = "https://example.invalid:65002"
        // A new scale requires a real read even if the cached thumbnail survived.
        other.scale = 2
        print("resumed", await other.show())
        let oldPort = URL(string: "https://example.invalid:65002/test?window_account=A&t=c")!
        print("restart", await TGPictureCache.load(oldPort, side: 54, scale: 2) === b)
        TGPictureCache.evict()
        let reopened = Tile()
        reopened.wallpapers.base = other.wallpapers.base
        print("reopened", await reopened.show())
        Split().adjust(.increment, width: 0)
        Split().adjust(.decrement, width: 80)
        print("frames", rendered(Key(play:false), "A", "A").count, rendered(Key(play:true), "B", "A").count,
              rendered(Key(play:true), "A", "A").count)
        Motion.cache.setObject(1, forKey: (first.absoluteString + "@64") as NSString)
        let task = Task {
            withUnsafeCurrentTask { $0?.cancel() }
            return await Motion.load(first, size:64)
        }
        print("cancelled", await task.value == nil)
    }
}
'''


@unittest.skipUnless(sys.platform == "darwin" and shutil.which("swiftc"), "Requires macOS Swift 6")
class MacMedia(unittest.TestCase):
    def test_scale_and_reactivation(self):
        with tempfile.TemporaryDirectory() as work:
            runner = Path(work) / 'run.swift'
            runner.write_text(program())
            exe = runner.with_suffix('')
            subprocess.run(['swiftc', '-parse-as-library', '-swift-version', '6', runner, '-o', exe],
                           check=True, timeout=60)
            lines = subprocess.check_output([exe], text=True, timeout=10).splitlines()
        for result in ('avatar 54 108 true', 'photo 512 896 true 2', 'race 896 896',
                       'cold 180', 'resumed 360', 'restart true', 'reopened 180', 'divider 80', 'divider 1',
                       'frames 0 0 1', 'cancelled true'):
            with self.subTest(result):
                self.assertIn(result, lines)

    def test_scene_scale_and_album_wiring(self):
        self.assertIn('1 / max(1, displayScale)', read('TGWide'))
        self.assertIn('shown?.account == account', read('TGAccountEdit'))
        for view in ('TGTerminal', 'TGAccountEdit', 'TGChatListView'):
            self.assertIn('.task(id: TGPictureCache.Request(url: url, side: side, scale: scale))', read(view))
        self.assertIn('Image(uiImage: detailed ?? image)', read('TGMedia'))
        self.assertIn('.task(id: detail)', read('TGMedia'))
        self.assertIn('wallpapers.objectWillChange.send()', read('TGStore'))


if __name__ == '__main__':
    unittest.main()
