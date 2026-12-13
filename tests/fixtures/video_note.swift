// Local AVFoundation integration test. Generates its own moving test card and sine tone, no devices.
@preconcurrency import AVFoundation
import Foundation

@main
struct RenderTest {
    static func main() async throws {
        let folder = URL(fileURLWithPath: CommandLine.arguments[1], isDirectory: true)
        let movie = folder.appendingPathComponent("clip.mov")
        let writer = try AVAssetWriter(outputURL: movie, fileType: .mov)
        let video = AVAssetWriterInput(mediaType: .video, outputSettings: [
            AVVideoCodecKey: AVVideoCodecType.h264, AVVideoWidthKey: 640, AVVideoHeightKey: 480])
        let source = AVAssetWriterInputPixelBufferAdaptor(assetWriterInput: video, sourcePixelBufferAttributes: [
            kCVPixelBufferPixelFormatTypeKey as String: kCVPixelFormatType_32BGRA,
            kCVPixelBufferWidthKey as String: 640, kCVPixelBufferHeightKey as String: 480])
        video.transform = CGAffineTransform(a: 0, b: 1, c: -1, d: 0, tx: 480, ty: 0)
        writer.add(video)
        precondition(writer.startWriting())
        writer.startSession(atSourceTime: .zero)
        for i in 0..<72 {
            while !video.isReadyForMoreMediaData { try await Task.sleep(for: .milliseconds(5)) }
            var buffer: CVPixelBuffer?
            CVPixelBufferPoolCreatePixelBuffer(kCFAllocatorDefault, source.pixelBufferPool!, &buffer)
            let frame = buffer!
            CVPixelBufferLockBaseAddress(frame, [])
            let base = CVPixelBufferGetBaseAddress(frame)!.assumingMemoryBound(to: UInt32.self)
            let stride = CVPixelBufferGetBytesPerRow(frame) / 4
            for y in 0..<480 {
                for x in 0..<640 {
                    let t = y * 140 / 480
                    let rgb = UInt32((50 + t) << 16 | (95 + x / 8) << 8 | (224 - t / 3))
                    let dx = x - 160 - 5 * i
                    let dy = y - 240
                    base[y * stride + x] = dx * dx + dy * dy < 4900 ? 0xffffe39a : 0xff000000 | rgb
                }
            }
            CVPixelBufferUnlockBaseAddress(frame, [])
            precondition(source.append(frame, withPresentationTime: CMTime(value: Int64(i), timescale: 24)))
        }
        video.markAsFinished()
        await writer.finishWriting()
        precondition(writer.status == .completed)
        let sound = folder.appendingPathComponent("sound.caf")
        let format = AVAudioFormat(standardFormatWithSampleRate: 44100, channels: 1)!
        let samples = AVAudioPCMBuffer(pcmFormat: format, frameCapacity: 44100 * 3)!
        samples.frameLength = samples.frameCapacity
        for frame in 0..<Int(samples.frameLength) {
            samples.floatChannelData![0][frame] = 0.02 * sin(Float(frame) * 0.05)
        }
        try AVAudioFile(forWriting: sound, settings: format.settings).write(from: samples)
        let captioned = AVMutableComposition()
        let range = CMTimeRange(start: .zero, duration: CMTime(seconds: 3, preferredTimescale: 600))
        try await captioned.insertTimeRange(range, of: AVURLAsset(url: movie), at: .zero)
        let soundtrack = AVURLAsset(url: sound)
        let track = try await soundtrack.loadTracks(withMediaType: .audio).first!
        try captioned.addMutableTrack(withMediaType: .audio, preferredTrackID: kCMPersistentTrackID_Invalid)!
            .insertTimeRange(range, of: track, at: .zero)
        withExtendedLifetime(soundtrack) {}
        let combined = folder.appendingPathComponent("combined.mov")
        let export = AVAssetExportSession(asset: captioned, presetName: AVAssetExportPresetHighestQuality)!
        export.outputFileType = .mov
        export.outputURL = combined
        await export.export()
        precondition(export.status == .completed)
        let clip = TGNoteClip(url: combined, duration: 3)
        let edit = TGNoteClip.trim([clip, clip], start: 0.5, end: 5)
        precondition(edit.count == 2 && edit[0].offset == 0.5 && edit[1].duration == 2)
        // A pause previews both sides of the splice from the composition, before any MP4 export.
        let preview = try await TGNoteClip.compose(edit, muted: false)
        let item = AVPlayerItem(asset: preview.film)
        item.videoComposition = preview.layout
        let span = try await item.asset.load(.duration)
        let audio = try await item.asset.loadTracks(withMediaType: .audio)
        precondition(abs(span.seconds - 4.5) < 0.05 && audio.count == 1)
        let strip = AVAssetImageGenerator(asset: preview.film)
        strip.videoComposition = preview.layout
        strip.maximumSize = CGSize(width: 100, height: 100)
        for seconds in [0.1, 2.7] {
            let frame = try await strip.image(at: CMTime(seconds: seconds, preferredTimescale: 600))
            precondition((98...100).contains(frame.image.width) && (98...100).contains(frame.image.height))
        }
        for mute in [false, true] {
            let path = folder.appendingPathComponent(mute ? "silent.mp4" : "note.mp4")
            try await TGNoteClip.render(edit, muted: mute, to: path)
            let media = AVURLAsset(url: path)
            let duration = try await media.load(.duration).seconds
            let sounds = try await media.loadTracks(withMediaType: .audio)
            let videoTrack = try await media.loadTracks(withMediaType: .video).first!
            let size = try await videoTrack.load(.naturalSize)
            let type = try await videoTrack.load(.formatDescriptions).first!.mediaSubType
            precondition(abs(duration - 4.5) < 0.05 && sounds.isEmpty == mute)
            precondition(size == CGSize(width: 384, height: 384) && type == .h264)
            print("384x384 H264", duration, "audio", sounds.count)
        }
    }
}
