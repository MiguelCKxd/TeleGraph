"""Synthetic camera data only. No account, camera, microphone, RTMP endpoint or server."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "native/ios/App"


def source(name):
    return (APP / (name + ".swift")).read_text(encoding="utf-8")


class StoryCameraApple(unittest.TestCase):
    def test_portrait_is_resolved_for_each_lens_before_preview_and_capture(self):
        source_text = source("TGStoryCamera")
        connection = source_text[source_text.index("private func addCamera("):source_text.index("private func light(")]
        for marker in ["RotationCoordinator(device: device, previewLayer: nil)",
                       "videoRotationAngleRelative(toDeviceOrientation: .portrait)",
                       "videoRotationAngleForHorizonLevelCapture", "isVideoRotationAngleSupported(rotation)",
                       "connection.videoRotationAngle = rotation", "connection.isVideoMirrored = device.position == .front"]:
            self.assertIn(marker, connection)
        self.assertNotIn("videoRotationAngle = 90", connection)
        self.assertIn("other = try addCamera(front: !front", source_text)
        self.assertIn("let renderer = output === primary ? mainRenderer : insetRenderer", source_text)
        self.assertIn("renderer.enqueue(sample)", source_text)
        self.assertIn("current.radius(size), style: .circular", source_text)
        self.assertIn("placement.moved($0.translation, in: size)", source_text)
        self.assertIn("camera.setInset(placement)", source_text)
        self.assertIn("TGStoryRaster.dual(image, CIImage(cvPixelBuffer: second)", source_text)

    @unittest.skipUnless(sys.platform == "darwin" and shutil.which("swiftc"), "Apple frameworks")
    def test_dual_portrait_both_roles_rounding_photo_and_movie(self):
        raw = source("TGStoryCamera")
        code = ("@preconcurrency import AVFoundation\nimport CoreImage\nimport Foundation\nimport ImageIO\n" +
                raw[raw.index("@available(iOS 17.0, *)"):raw.index("/// Single serial queue")])
        code += r"""
@main struct Dual {
    static func main() async throws {
        let context = CIContext(options: [.cacheIntermediates: false])
        let size = CGSize(width: 720, height: 1280)
        let canvas = CGRect(origin: .zero, size: size)
        let placement = TGStoryInset(shape: .rounded)
        let box = placement.box(size)
        let mask = TGStoryRaster.insetMask(placement)!
        // A red or green upper left quadrant in world space. A front
        // camera mirrors the quadrant to the right, and only the front.
        func preview(front: Bool, angle: CGFloat) -> CIImage {
            let marker = CIImage(color: front ? .red : .green)
                .cropped(to: CGRect(x: 0, y: 640, width: 360, height: 640))
            let world = marker.composited(over: CIImage(color: front ? .blue : .white).cropped(to: canvas))
            // Generate a simulated sensor output and then apply the pixel
            // rotation/mirror performed by AVCaptureVideoDataOutput.
            let sensor = world.oriented(angle == 90 ? .left : angle == 270 ? .right : .up)
            precondition(sensor.extent.size == TGStoryLayout.preferredFormat(rotation: angle))
            let frame = sensor.oriented(angle == 90 ? .right : angle == 270 ? .left : .up)
            let preview = front ? frame.oriented(.upMirrored) : frame
            precondition(preview.extent == canvas)
            return preview
        }
        func verify(_ image: CIImage, mainFront: Bool) {
            precondition(image.extent == canvas)
            func pixel(_ box: CGRect, _ x: CGFloat, _ y: CGFloat) -> [Bool] {
                var bytes = [UInt8](repeating: 0, count: 4)
                let area = CGRect(x: floor(box.minX + box.width * x), y: floor(size.height - box.minY - box.height * y),
                                  width: 1, height: 1)
                context.render(image, toBitmap: &bytes, rowBytes: 4, bounds: area, format: .RGBA8,
                               colorSpace: CGColorSpace(name: CGColorSpace.sRGB))
                return bytes.map { $0 > 128 }
            }
            let red = [true, false, false, true], green = [false, true, false, true]
            let blue = [false, false, true, true], white = [true, true, true, true]
            precondition(pixel(canvas, 0.4, 0.22) == (mainFront ? blue : green))
            precondition(pixel(canvas, 0.7, 0.22) == (mainFront ? red : white))
            precondition(pixel(box, 0.2, 0.25) == (mainFront ? green : blue))
            precondition(pixel(box, 0.8, 0.25) == (mainFront ? white : red))
            precondition(pixel(box, 0.8, 0.75) == (mainFront ? white : blue))
            // The very corner shows the main camera through the rounded mask.
            precondition(pixel(box, 0.012, 0.008) == (mainFront ? blue : green))
        }
        for mainFront in [false, true] {
            let back = preview(front: false, angle: 90)
            for angle: CGFloat in [0, 90, 270] {
                let front = preview(front: true, angle: angle)
                let frame = TGStoryRaster.dual(mainFront ? front : back, mainFront ? back : front,
                                               placement: placement, mask: mask)
                verify(frame, mainFront: mainFront)
                let photo = try TGStoryRaster.save(frame, using: context)
                defer { TGStoryRaster.remove(photo) }
                verify(CIImage(contentsOf: photo)!, mainFront: mainFront)
                guard angle == 0 else { continue }
                let url = try TGStoryRaster.file("mp4")
                defer { TGStoryRaster.remove(url) }
                let writer = try TGStoryWriter(url: url, microphone: false)
                for i in 0..<8 {
                    precondition(writer.frame(frame, at: CMTime(value: Int64(i), timescale: 30), using: context))
                    try await Task.sleep(nanoseconds: 20_000_000)
                }
                let result: URL? = await withCheckedContinuation { wait in writer.finish { wait.resume(returning: $0) } }
                precondition(result == url)
                let generator = AVAssetImageGenerator(asset: AVURLAsset(url: url))
                generator.appliesPreferredTrackTransform = true
                let sample = try await generator.image(at: .zero)
                verify(CIImage(cgImage: sample.image), mainFront: mainFront)
            }
        }
        let suite = "TGStoryCameraQA-" + UUID().uuidString
        let defaults = UserDefaults(suiteName: suite)!
        defer { defaults.removePersistentDomain(forName: suite) }
        precondition(TGStoryInset.saved(in: defaults).shape == .rectangle)
        let outside = CGSize(width: 4400, height: 4400)
        let picture = CIImage(color: .red).cropped(to: canvas)
        let secondary = CIImage(color: .blue).cropped(to: canvas)
        for shape in TGStoryInset.Shape.allCases {
            let start = TGStoryInset(shape: shape)
            let moved = start.moved(outside, in: size)
            let box = moved.box(size)
            precondition(!box.intersects(start.box(size)))
            precondition(canvas.contains(box) && box.maxX < size.width && box.maxY < size.height)
            let opposite = moved.moved(CGSize(width: -4400, height: -4400), in: size).box(size)
            precondition(opposite.minX > 0 && opposite.minY >= 0.099 * size.height)
            precondition((shape == .square || shape == .circle) == (box.width == box.height))
            moved.save(in: defaults)
            precondition(TGStoryInset.saved(in: defaults) == moved)
            let preview = moved.box(CGSize(width: 360, height: 640))
            precondition(box == preview.applying(CGAffineTransform(scaleX: 2, y: 2)))
            let mask = TGStoryRaster.insetMask(moved)
            precondition((mask == nil) == (shape == .square || shape == .rectangle))
            func checkPlacement(_ image: CIImage) {
                func blue(_ x: CGFloat, _ y: CGFloat) -> Bool {
                    var px = [UInt8](repeating: 0, count: 4)
                    let area = CGRect(x: floor(box.minX + box.width * x), y: floor(size.height - box.minY - box.height * y),
                                      width: 1, height: 1)
                    context.render(image, toBitmap: &px, rowBytes: 4, bounds: area, format: .RGBA8,
                                   colorSpace: CGColorSpace(name: CGColorSpace.sRGB))
                    return px[2] > px[0] && px[3] > 200
                }
                precondition(blue(0.5, 0.5) && !blue(-0.2, 0.5))
                precondition(blue(0.018, 0.018) == (shape == .rectangle || shape == .square))
                precondition(blue(0.09, 0.09) == (shape != .circle))
            }
            let frame = TGStoryRaster.dual(picture, secondary, placement: moved, mask: mask)
            checkPlacement(frame)
            let jpg = try TGStoryRaster.save(frame, using: context)
            defer { TGStoryRaster.remove(jpg) }
            checkPlacement(CIImage(contentsOf: jpg)!)
            let file = try TGStoryRaster.file("mp4")
            defer { TGStoryRaster.remove(file) }
            let movie = try TGStoryWriter(url: file, microphone: false)
            for i in 0..<4 {
                precondition(movie.frame(frame, at: CMTime(value: Int64(i), timescale: 30), using: context))
                try await Task.sleep(nanoseconds: 20_000_000)
            }
            let url: URL? = await withCheckedContinuation { wait in movie.finish { wait.resume(returning: $0) } }
            precondition(url == file)
            let generator = AVAssetImageGenerator(asset: AVURLAsset(url: file))
            checkPlacement(CIImage(cgImage: try await generator.image(at: .zero).image))
        }
    }
}
"""
        with tempfile.TemporaryDirectory() as work:
            exe = Path(work) / "dual"
            subprocess.run(["swiftc", "-swift-version", "6", "-parse-as-library", "-", "-o", str(exe)],
                           input=code, text=True, check=True, timeout=90)
            subprocess.run([str(exe)], check=True, timeout=45)

    def test_isolation_pause_and_key_confidentiality(self):
        camera = source("TGStoryCamera")
        for marker in ["AVCaptureMultiCamSession.isMultiCamSupported", "isMultiCamSupported",
                       "alwaysDiscardsLateVideoFrames = true", "generation == ticket", "session?.stopRunning()",
                       "owner == store.account", "revision == store.revision", ".fileImporter(", ".photosPicker(",
                       "TGStoryLive(store: store)", "case .unavailable:", "AVCaptureDevice.requestAccess(for: .audio)"]:
            self.assertIn(marker, camera)
        self.assertNotIn(".publishStory(", camera)
        live = source("TGStoryLive")
        self.assertIn('fields["video"] = .bool(true)', live)
        self.assertIn('fields["audience"] = .string(post.audience)', live)
        self.assertIn("TGStoryAudience(post: post)", live)
        self.assertIn("store.client.bound(to: post.account)", live)
        self.assertIn("phase == .active && post.current", live)
        self.assertIn('try await send("stop", token: token)', live)
        self.assertIn('try await send("delete_comment"', live)
        self.assertIn("calls.group?.token == token", live)
        self.assertIn("options: [.localOnly: true, .expirationDate:", live)
        self.assertIn('hidden ? "••••••••" : value', live)
        self.assertIn("guard post.current, peer == post.peer, external", live)
        for text in ["UserDefaults", "AppStorage", "print(", "os_log(", "URLSession."]:
            self.assertNotIn(text, live)
        project = (ROOT / "tools/configure_glass.py").read_text(encoding="utf-8")
        for filename in ["TGStoryCamera.swift", "TGStoryLive.swift", "TGStoryCreator.swift"]:
            self.assertIn(filename, project)

    @unittest.skipUnless(sys.platform == "darwin" and shutil.which("swiftc"), "Apple frameworks")
    def test_real_collage_and_writer_with_fake_images(self):
        raw = source("TGStoryCamera")
        code = ("@preconcurrency import AVFoundation\nimport CoreImage\nimport Foundation\nimport ImageIO\n" +
                raw[raw.index("@available(iOS 17.0, *)"):raw.index("/// Single serial queue")])
        code += r"""
@main struct Check {
    static func main() async throws {
        let size = CGSize(width: 1080, height: 1920)
        let context = CIContext(options: [.cacheIntermediates: false])
        let source = CIImage(color: CIColor(red: 0.1, green: 0.4, blue: 0.8)).cropped(to: CGRect(x: 0, y: 0, width: 320, height: 180))
        let file = try TGStoryRaster.save(source, using: context)
        defer { TGStoryRaster.remove(file) }
        for layout in TGStoryLayout.allCases {
            var occupied: CGFloat = 0
            for index in 0..<layout.count {
                let box = layout.box(index, in: size)
                precondition(CGRect(origin: .zero, size: size).contains(box))
                occupied += box.width * box.height
            }
            precondition(occupied == size.width * size.height)
        }
        let result = try TGStoryRaster.collage(Array(repeating: file, count: 6), layout: .six)
        defer { TGStoryRaster.remove(result) }
        precondition(CIImage(contentsOf: result)?.extent.size == size)
        let movie = try TGStoryRaster.file("mp4")
        defer { TGStoryRaster.remove(movie) }
        let writer = try TGStoryWriter(url: movie, microphone: false)
        let frame = TGStoryRaster.fill(source, rect: CGRect(x: 0, y: 0, width: 720, height: 1280),
                                       canvas: CGSize(width: 720, height: 1280))
        for index in 0..<12 {
            precondition(writer.frame(frame, at: CMTime(value: Int64(index), timescale: 30), using: context))
            try await Task.sleep(nanoseconds: 20_000_000)
        }
        let done: URL? = await withCheckedContinuation { wait in writer.finish { wait.resume(returning: $0) } }
        precondition(done == movie)
        let asset = AVURLAsset(url: movie)
        let duration = try await asset.load(.duration)
        precondition(duration.seconds > 0)
        let video = try await asset.loadTracks(withMediaType: .video)
        let audio = try await asset.loadTracks(withMediaType: .audio)
        precondition(video.count == 1 && audio.isEmpty)
        let natural = try await video[0].load(.naturalSize)
        precondition(natural == CGSize(width: 720, height: 1280))
        let cancelled = try TGStoryRaster.file("mp4")
        try TGStoryWriter(url: cancelled, microphone: false).cancel()
        precondition(!FileManager.default.fileExists(atPath: cancelled.path))
    }
}
"""
        with tempfile.TemporaryDirectory() as work:
            exe = Path(work) / "camera"
            subprocess.run(["swiftc", "-swift-version", "6", "-parse-as-library", "-", "-o", str(exe)],
                           input=code, text=True, check=True, timeout=90)
            subprocess.run([str(exe)], check=True, timeout=45)
