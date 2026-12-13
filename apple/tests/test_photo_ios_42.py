"""4.2 photo tools. Compile the actual crop/curve maths and run Apple's filters on a synthetic gradient."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


IOS = Path(__file__).resolve().parents[1] / "native/ios/App"
RENDER = (IOS / "TGPhotoRender.swift").read_text()
MATH = RENDER[RENDER.index("struct TGPhotoCrop:"):RENDER.index("enum TGPhotoPen:")]


def swift(program):
    with tempfile.TemporaryDirectory() as work:
        exe = Path(work) / "photo"
        subprocess.run(["swiftc", "-swift-version", "6", "-", "-o", exe], input=program, text=True, check=True)
        subprocess.run([exe], check=True)


class PhotoEditor(unittest.TestCase):
    @unittest.skipUnless(shutil.which("swiftc"), "Requires Swift")
    def test_crop_and_curves(self):
        swift("import Foundation\n#if canImport(CoreGraphics)\nimport CoreGraphics\n#endif\n" + MATH + r"""
for size in [CGSize(width: 720, height: 1280), CGSize(width: 900, height: 500)] {
    let source = TGPhotoCrop.full
    let ratios: [CGFloat] = [1, 16.0/9, 1.5, 4.0/3, 9.0/16, 2.0/3]
    for ratio in ratios {
        let crop = TGPhotoCrop.fit(ratio, in: source, image: size)
        precondition(abs(size.width * crop.width / (size.height * crop.height) - ratio) < 1e-8)
        precondition(abs(crop.midX - 0.5) < 1e-8 && abs(crop.midY - 0.5) < 1e-8)
        precondition(crop.width <= 1 && crop.height <= 1)
    }
    let tilt = TGPhotoCrop.coverage(.pi / 4, size: size)
    precondition(tilt > 1 && TGPhotoCrop.coverage(0, size: size) == 1)
    let corners = TGPhotoCrop(horizontal: 25, vertical: -15).corners(size)
    precondition(corners[0].y == 0.75 * size.height && corners[2].x == 0.85 * size.width)
}
var photo = TGPhotoAdjustments()
for knob in TGPhotoKnob.allCases {
    photo[knob] = 200
    precondition(photo[knob] == 100)
    photo[knob] = 0
}
precondition(photo == TGPhotoAdjustments())
for i in 0...32 { precondition(photo.ramp(0)[i] == Float(i) / 32) }
photo.curves[1][2] = 0.75
precondition(photo.ramp(0)[16] == 0.75 && photo.ramp(1)[16] == 0.5)
photo.curves[0][2] = 0.25
precondition(photo.ramp(0)[16] == 0.25 && photo.ramp(2)[16] == 0.25)
photo.tints = [0xff0000, 0x0000ff]
photo.strengths = [100, 100]
precondition(photo.ramp(0)[0] == 1 && photo.ramp(1)[32] == 0 && photo.ramp(2)[32] == 1)
""")

    @unittest.skipUnless(shutil.which("swiftc"), "Requires Swift")
    def test_preview_invalidation_including_undo_and_crop(self):
        document = RENDER[RENDER.index("struct TGPhotoDocument:"):RENDER.index("actor TGPhotoRender")]
        swift("import Foundation\n#if canImport(CoreGraphics)\nimport CoreGraphics\n#endif\n" + MATH
              + "struct TGPhotoMarks: Sendable { var empty = true }\n" + document + r"""
var photo = TGPhotoDocument()
let base = photo.previewKey(cropping: nil)
var crop = TGPhotoCrop()
crop.rect = CGRect(x: 0.1, y: 0.1, width: 0.8, height: 0.8)
precondition(photo.previewKey(cropping: crop) == base)
photo.marks.empty = false
precondition(photo.previewKey(cropping: nil) == base)
let overlay = photo.previewKey(cropping: crop)
precondition(overlay != base)
crop.rect = TGPhotoCrop.full
precondition(photo.previewKey(cropping: crop) == overlay)
crop.angle = 12
precondition(photo.previewKey(cropping: crop) != overlay)
let before = photo
photo.crop(crop)
let committed = photo.previewKey(cropping: nil)
precondition(committed != base)
photo.clearMarks()
precondition(photo.previewKey(cropping: nil) != committed)
photo = before
precondition(photo.previewKey(cropping: nil) == base)
photo.adjustments[.exposure] = 15
precondition(photo.previewKey(cropping: nil) != base)
""")

    @unittest.skipUnless(sys.platform == "darwin" and shutil.which("swiftc"), "Requires Core Image")
    def test_core_image_pipeline(self):
        filters = RENDER[RENDER.index("    private func origin("):].rstrip()
        swift("import Foundation\nimport CoreImage\n" + MATH + "final class Render {\n"
              + filters.replace("private func ", "func ") + r"""
let render = Render()
let area = CGRect(x: 0, y: 0, width: 120, height: 80)
let colorspace = CGColorSpace(name: CGColorSpace.sRGB)!
let context = CIContext(options: [.useSoftwareRenderer: true, .workingColorSpace: colorspace])
let gradient = CIFilter(name: "CILinearGradient", parameters: [
    "inputPoint0": CIVector(x: 0, y: 0), "inputPoint1": CIVector(x: 114, y: 70),
    "inputColor0": CIColor(red: 0, green: 0.35, blue: 0.3),
    "inputColor1": CIColor(red: 0.95, green: 0.2, blue: 0.9)])!.outputImage!.cropped(to: area)
let checker = CIFilter(name: "CICheckerboardGenerator", parameters: ["inputWidth": 5])!.outputImage!
let source = gradient.applyingFilter("CIMultiplyCompositing", parameters: ["inputBackgroundImage": checker]).cropped(to: area)
func bytes(_ image: CIImage) -> [UInt8] {
    var data = [UInt8](repeating: 0, count: 120 * 80 * 4)
    data.withUnsafeMutableBytes {
        context.render(image, toBitmap: $0.baseAddress!, rowBytes: 120 * 4, bounds: area, format: .RGBA8, colorSpace: colorspace)
    }
    return data
}
let pixels = bytes(source)
precondition(Set(pixels).count > 50)
precondition(bytes(render.adjust(source, TGPhotoAdjustments())) == pixels)
for knob in TGPhotoKnob.allCases {
    var look = TGPhotoAdjustments()
    look[knob] = 70
    precondition(bytes(render.adjust(source, look)) != pixels, knob.rawValue)
}
let square = TGPhotoCrop(rect: CGRect(x: 0, y: 0.5, width: 0.75, height: 0.5), turns: 1, mirror: true)
let partial = render.geometry(source, square)
precondition(partial.extent == CGRect(x: 0, y: 0, width: 60, height: 60))
let perspective = TGPhotoCrop(angle: 11, horizontal: 18, vertical: -12)
let adjusted = render.geometry(source, perspective)
precondition(adjusted.extent == area && bytes(adjusted) != pixels)
var effects = TGPhotoAdjustments()
effects.focus = .radial
let radial = bytes(render.adjust(source, effects))
effects.focus = .linear
let linear = bytes(render.adjust(source, effects))
precondition(pixels != radial && pixels != linear && linear != radial)
effects.focus = .off
effects.curves[2][1] = 0.6
precondition(bytes(render.adjust(source, effects)) != pixels)
let table = render.colorCube(effects)
let r = effects.ramp(0), g = effects.ramp(1), b = effects.ramp(2)
table.withUnsafeBytes { raw in
    let values = raw.bindMemory(to: Float.self)
    var i = 0
    for blue in b {
        for green in g {
            for red in r {
                precondition(values[i] == red && values[i+1] == green && values[i+2] == blue && values[i+3] == 1)
                i += 4
            }
        }
    }
    precondition(i == values.count)
}
effects[.brightness] = 80
precondition(table == render.colorCube(effects))
effects.strengths[0] = 50
let tinted = render.colorCube(effects)
precondition(tinted != table)
effects.tints[0] = 0xff2255
precondition(tinted != render.colorCube(effects))
effects.strengths[0] = 0
effects.curves[2][1] = 0.2
precondition(table != render.colorCube(effects))
""")

    def test_staged_photo_and_viewer_paths(self):
        editor = (IOS / "TGPhotoEditor.swift").read_text()
        picker = (IOS / "TGPhotoTools.swift").read_text()
        viewer = (IOS / "TGViewer.swift").read_text()
        self.assertIn("preview: chosen.count == 1", (IOS / "TGAttach.swift").read_text())
        self.assertIn("conversation.setPhotoCaption(caption)", editor)
        self.assertIn("conversation.setPhotoQuality(quality)", editor)
        self.assertIn("conversation.submit()", editor)
        self.assertIn("conversation.attachments == original", editor)
        self.assertIn("conversation.replaceMedia(item, file: file)", viewer)
        self.assertIn("guard store.conversation.peer == request.peer, !store.locked", viewer)
        self.assertIn(".foregroundStyle(sendInk)", editor)
        self.assertIn("TGStickerPicker(store: store", picker)
        self.assertIn("TGEmojiArt.source", picker)
        self.assertNotIn("conversation.sendSticker", picker)


if __name__ == "__main__":
    unittest.main()
