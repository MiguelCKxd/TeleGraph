@preconcurrency import AVFoundation
import Foundation

/// A non-destructive edit list. The frame strip edits this list, never the originals.
/// Repeated pauses, lens changes and trims therefore cost only one generation at send time.
struct TGNoteClip: Sendable, Equatable {
    let url: URL
    var offset = 0.0
    var duration: Double

    static func trim(_ clips: [Self], start: Double, end: Double) -> [Self] {
        var time = 0.0
        return clips.compactMap { clip in
            defer { time += clip.duration }
            let left = max(0, start - time)
            let right = min(clip.duration, end - time)
            guard right - left > 0.001 else { return nil }
            return Self(url: clip.url, offset: clip.offset + left, duration: right - left)
        }
    }

    static func square(_ size: CGSize, transform: CGAffineTransform) -> CGAffineTransform {
        let bounds = CGRect(origin: .zero, size: size).applying(transform)
        let factor = 384 / max(1, min(bounds.width, bounds.height))
        return transform.concatenating(CGAffineTransform(translationX: -bounds.midX, y: -bounds.midY))
            .concatenating(CGAffineTransform(scaleX: factor, y: factor))
            .concatenating(CGAffineTransform(translationX: 192, y: 192))
    }

    /// The player, thumbnail strip and final export use the same timeline and square transforms.
    /// Ownership leaves the builder only after the composition and instructions are complete.
    static func compose(_ clips: [Self], muted: Bool) async throws -> sending (film: AVComposition, layout: AVVideoComposition) {
        let film = AVMutableComposition()
        guard let video = film.addMutableTrack(withMediaType: .video, preferredTrackID: kCMPersistentTrackID_Invalid)
        else { throw CocoaError(.fileWriteUnknown) }
        let audio = muted ? nil : film.addMutableTrack(withMediaType: .audio, preferredTrackID: kCMPersistentTrackID_Invalid)
        var instructions: [AVMutableVideoCompositionInstruction] = []
        var cursor = CMTime.zero
        for clip in clips {
            try Task.checkCancellation()
            let source = AVURLAsset(url: clip.url)
            guard let track = try await source.loadTracks(withMediaType: .video).first else { throw CocoaError(.fileReadCorruptFile) }
            let available = try await track.load(.timeRange)
            let start = available.start + CMTime(seconds: clip.offset, preferredTimescale: 60000)
            let length = min(CMTime(seconds: clip.duration, preferredTimescale: 60000),
                             available.end - start, CMTime(seconds: 60, preferredTimescale: 60000) - cursor)
            if length <= .zero { continue }
            let range = CMTimeRange(start: start, duration: length)
            try video.insertTimeRange(range, of: track, at: cursor)
            if let audio, let sound = try await source.loadTracks(withMediaType: .audio).first {
                let overlap = range.intersection(try await sound.load(.timeRange))
                if overlap.isValid && !overlap.isEmpty {
                    try audio.insertTimeRange(overlap, of: sound, at: cursor + (overlap.start - start))
                }
            }
            let layer = AVMutableVideoCompositionLayerInstruction(assetTrack: video)
            let matrix = try await square(track.load(.naturalSize), transform: track.load(.preferredTransform))
            layer.setTransform(matrix, at: cursor)
            let step = AVMutableVideoCompositionInstruction()
            step.timeRange = CMTimeRange(start: cursor, duration: length)
            step.layerInstructions = [layer]
            instructions.append(step)
            cursor = cursor + length
        }
        let layout = AVMutableVideoComposition()
        layout.renderSize = CGSize(width: 384, height: 384)
        layout.frameDuration = CMTime(value: 1, timescale: 30)
        layout.instructions = instructions
        guard cursor > .zero else { throw CocoaError(.fileReadCorruptFile) }
        return (film, layout)
    }

    static func render(_ clips: [Self], muted: Bool, to url: URL) async throws {
        let (film, layout) = try await compose(clips, muted: muted)
        guard let export = AVAssetExportSession(asset: film, presetName: AVAssetExportPresetHighestQuality)
        else { throw CocoaError(.fileWriteUnknown) }
        export.videoComposition = layout
        export.shouldOptimizeForNetworkUse = true
        export.outputFileType = .mp4
        export.outputURL = url
        try Task.checkCancellation()
        // AVFoundation permits cancellation while exporting. All configuration above
        // is complete before publishing this handle to the task cancellation handler.
        struct Handle: @unchecked Sendable {
            let session: AVAssetExportSession
            func cancel() { session.cancelExport() }
        }
        let handle = Handle(session: export)
        try await withTaskCancellationHandler {
            await handle.session.export()
            try Task.checkCancellation()
            guard handle.session.status == .completed else { throw handle.session.error ?? CocoaError(.fileWriteUnknown) }
        } onCancel: { handle.cancel() }
    }
}

#if os(iOS)
/// The capture session and the file delegate are serialized on a dedicated queue. The
/// preview layer only attaches the session. A new segment starts on each change of lens.
@available(iOS 17.0, *)
final class TGNoteCamera: NSObject, AVCaptureFileOutputRecordingDelegate, @unchecked Sendable {
    let session = AVCaptureSession()
    private let queue = DispatchQueue(label: "org.tgas.video-note.camera", qos: .userInitiated)
    private let output = AVCaptureMovieFileOutput()
    private var device: AVCaptureDevice?
    private var closed = false
    private var stopping = false
    typealias Event = @MainActor @Sendable (Bool) -> Void
    private var completion: Event?

    func record(url: URL, front: Bool, flash: Bool, remaining: Double,
                started: @escaping Event, finished: @escaping Event) {
        queue.async { [self] in
            guard !closed else { return }
            do {
                let lens = try configure(front: front)
                if !session.isRunning { session.startRunning() }
                guard session.isRunning, let connection = output.connection(with: .video) else { throw CocoaError(.fileWriteUnknown) }
                if connection.isVideoRotationAngleSupported(90) { connection.videoRotationAngle = 90 }
                if connection.isVideoMirroringSupported {
                    connection.automaticallyAdjustsVideoMirroring = false
                    connection.isVideoMirrored = front
                }
                if output.availableVideoCodecTypes.contains(.h264) {
                    output.setOutputSettings([AVVideoCodecKey: AVVideoCodecType.h264], for: connection)
                }
                output.maxRecordedDuration = CMTime(seconds: remaining, preferredTimescale: 600)
                stopping = false
                completion = finished
                output.startRecording(to: url, recordingDelegate: self)
                applyTorch(flash)
                let torch = lens.hasTorch
                Task { @MainActor in started(torch) }
            } catch {
                shutDown()
                Task { @MainActor in finished(false) }
            }
        }
    }

    private func configure(front: Bool) throws -> AVCaptureDevice {
        guard let lens = AVCaptureDevice.default(.builtInWideAngleCamera, for: .video, position: front ? .front : .back),
              let microphone = AVCaptureDevice.default(for: .audio) else { throw CocoaError(.fileReadNoSuchFile) }
        session.beginConfiguration()
        defer { session.commitConfiguration() }
        if session.canSetSessionPreset(.vga640x480) { session.sessionPreset = .vga640x480 }
        for input in session.inputs { session.removeInput(input) }
        for source in [lens, microphone] {
            let input = try AVCaptureDeviceInput(device: source)
            guard session.canAddInput(input) else { throw CocoaError(.fileWriteUnknown) }
            session.addInput(input)
        }
        if session.outputs.isEmpty {
            guard session.canAddOutput(output) else { throw CocoaError(.fileWriteUnknown) }
            session.addOutput(output)
        }
        device = lens
        return lens
    }

    func torch(_ enabled: Bool) { queue.async { self.applyTorch(enabled) } }

    private func applyTorch(_ enabled: Bool) {
        guard let device, device.hasTorch, (try? device.lockForConfiguration()) != nil else { return }
        defer { device.unlockForConfiguration() }
        if enabled && device.isTorchAvailable { try? device.setTorchModeOn(level: 0.8) }
        else { device.torchMode = .off }
    }

    private func shutDown() {
        applyTorch(false)
        if session.isRunning { session.stopRunning() }
    }

    func stop() {
        queue.async { [self] in
            stopping = true
            if output.isRecording { output.stopRecording() }
        }
    }

    func close() {
        queue.async { [self] in
            closed = true
            completion = nil
            if output.isRecording { output.stopRecording() }
            shutDown()
        }
    }

    func fileOutput(_ output: AVCaptureFileOutput, didStartRecordingTo fileURL: URL, from connections: [AVCaptureConnection]) {
        queue.async { [self] in
            if (stopping || closed) && self.output.isRecording { self.output.stopRecording() }
        }
    }

    func fileOutput(_ output: AVCaptureFileOutput, didFinishRecordingTo fileURL: URL,
                    from connections: [AVCaptureConnection], error: Error?) {
        let success = error == nil || (error as NSError?)?.userInfo[AVErrorRecordingSuccessfullyFinishedKey] as? Bool == true
        queue.async { [self] in
            shutDown()
            if let done = completion {
                completion = nil
                Task { @MainActor in done(success) }
            } else {
                try? FileManager.default.removeItem(at: fileURL)
            }
        }
    }
}
#endif
