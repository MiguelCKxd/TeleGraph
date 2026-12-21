"""Generate real pattern SVGs, decode and paint them through the Apple client."""
import gzip
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

APP = Path(__file__).resolve().parents[1] / 'native/ios/App'


@unittest.skipUnless(sys.platform == 'darwin' and shutil.which('swiftc'), 'Requires CoreGraphics')
class PatternPainting(unittest.TestCase):
    def test_device_colors_and_telegram_fallback(self):
        from tg_ascii_mobile.wallpapers import wallpaper_options, web_pattern

        model = (APP / 'TGWallpapers.swift').read_text()
        views = (APP / 'TGWallpaperViews.swift').read_text()
        drawing = views[views.index('    nonisolated func draw(_ context: CGContext'):].split('// MARK:', 1)[0]
        source = (model[:model.index('/// What a chat')] +
                  model[model.index('private func tgColor'):model.index('private func tgWallpaperFile')] +
                  model[model.index('public struct TGPatternShape'):model.index('// MARK: the model')] +
                  'extension TGPattern {\n' + drawing)
        with tempfile.TemporaryDirectory() as working:
            folder = Path(working)
            shape = folder / 'shape.tgv'
            shape.write_bytes(gzip.compress(b'<svg viewBox="0 0 64 64"><path d="M8 8H56V56H8Z"/></svg>'))
            for n in range(5):
                settings = wallpaper_options(dict(colors=['#ffffff'], rotation=0, intensity=100,
                                                  pattern_colors=['#ff0000', '#0000ff', '#00ff00', '#8800ff'][:n]))
                web_pattern(shape, folder / f'{n}.svg', settings)
            (folder / 'run.swift').write_text(source + r"""
@main struct Run {
    static func main() throws {
        for n in 0...4 {
            let svg = try Data(contentsOf:URL(fileURLWithPath:"\(n).svg"))
            let drawing = TGPattern.parse(svg)!
            precondition(drawing.colors == [0xffffff] && drawing.patternColors.count == n)
            precondition(drawing.shapes.count == 1 && drawing.opacity == 1)
            let space = CGColorSpace(name: CGColorSpace.sRGB)!
            let context = CGContext(data:nil, width:64, height:64, bitsPerComponent:8, bytesPerRow:256,
                                    space:space, bitmapInfo:CGImageAlphaInfo.noneSkipLast.rawValue)!
            drawing.draw(context,size:CGSize(width:64,height:64))
            let bytes = context.data!.assumingMemoryBound(to: UInt8.self)
            func pixel(_ x: Int,_ y: Int) -> [UInt8] {
                (0..<3).map { bytes[(x + y * 64) * 4 + $0] }
            }
            precondition(pixel(2,2) == [255,255,255])
            if n == 0 { precondition(pixel(32,32) == [0,0,0]) }
            if n == 1 { precondition(pixel(32,32) == [255,0,0]) }
            if n >= 2 { precondition(pixel(32,13) != pixel(32,51)) }
        }
    }
}
""")
            subprocess.run(['swiftc','-parse-as-library','-swift-version','6','run.swift','-o','run'],
                           cwd=folder, check=True, timeout=90)
            subprocess.run(['./run'], cwd=folder, check=True, timeout=15)
