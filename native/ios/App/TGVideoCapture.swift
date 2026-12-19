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
import os.log

/// The preview is connected before the first segment. Serialize camera work across
/// consecutive notes too, so a cancelled session releases its devices before the next start.
@available(iOS 17.0, *)
final class TGNoteCamera: NSObject, AVCaptureFileOutputRecordingDelegate, @unchecked Sendable {
    let session = AVCaptureSession()
    private static let queue = DispatchQueue(label: "org.tgas.video-note.camera", qos: .userInitiated)
    private let output = AVCaptureMovieFileOutput()
    private var device: AVCaptureDevice?
    /// 5.1: which way is up for the lens, so a note recorded on an iPad in landscape (or a phone upside down) comes
    /// out upright: the recording was always turned 90°, right only for a device held in portrait.
    private var rotation: AVCaptureDevice.RotationCoordinator?
    private var closed = false
    private var stopping = false
    typealias Event = @MainActor @Sendable (Bool) -> Void
    private var start: Event?
    private var completion: Event?
    private var cleanup: (@MainActor @Sendable () -> Void)?

    override init() {
        super.init()
        NotificationCenter.default.addObserver(self, selector: #selector(runtimeError(_:)),
                                               name: AVCaptureSession.runtimeErrorNotification, object: session)
    }

    @objc private func runtimeError(_ notification: Notification) {
        if let error = notification.userInfo?[AVCaptureSessionErrorKey] as? NSError {
            Self.log(error, stage: "session")
        }
    }

    private static func log(_ error: NSError, stage: String) {
        let cause = error.userInfo[NSUnderlyingErrorKey] as? NSError
        let finished = error.userInfo[AVErrorRecordingSuccessfullyFinishedKey] as? NSNumber
        os_log("TGNoteCamera %{public}@ %{public}@/%{public}ld underlying=%{public}@/%{public}ld finished=%{public}d %{private}@",
               type: .error, stage, error.domain, error.code, cause?.domain ?? "-", cause?.code ?? 0,
               finished?.int32Value ?? -1, error.localizedDescription)
    }

    func record(url: URL, front: Bool, flash: Bool, remaining: Double,
                started: @escaping Event, finished: @escaping Event) {
        Self.queue.async { [self] in
            guard !closed, completion == nil else { return }
            do {
                guard !FileManager.default.fileExists(atPath: url.path) else { throw CocoaError(.fileWriteFileExists) }
                try configure(front: front)
                output.maxRecordedDuration = CMTime(seconds: remaining, preferredTimescale: 600)
                session.startRunning()
                guard session.isRunning, !session.isInterrupted else { throw CocoaError(.fileWriteUnknown) }
                applyTorch(flash)
                stopping = false
                start = started
                completion = finished
                output.startRecording(to: url, recordingDelegate: self)
            } catch {
                Self.log(error as NSError, stage: "prepare")
                shutDown()
                Task { @MainActor in finished(false) }
            }
        }
    }

    private func configure(front: Bool) throws {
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
            // Recording is the first operation, not a later action from a running preview.
            if #available(iOS 26.0, *), output.isDeferredStartSupported {
                output.isDeferredStartEnabled = false
            }
        }
        guard let connection = output.connection(with: .video), output.connection(with: .audio) != nil
        else { throw CocoaError(.fileWriteUnknown) }
        if rotation?.device !== lens { rotation = AVCaptureDevice.RotationCoordinator(device: lens, previewLayer: nil) }
        // Each segment keeps the angle it started with; a round note is square, so any angle fills it.
        let angle = rotation?.videoRotationAngleForHorizonLevelCapture ?? 90
        if connection.isVideoRotationAngleSupported(angle) { connection.videoRotationAngle = angle }
        else if connection.isVideoRotationAngleSupported(90) { connection.videoRotationAngle = 90 }
        if connection.isVideoMirroringSupported {
            connection.automaticallyAdjustsVideoMirroring = false
            connection.isVideoMirrored = front
        }
        if output.availableVideoCodecTypes.contains(.h264) {
            output.setOutputSettings([AVVideoCodecKey: AVVideoCodecType.h264], for: connection)
        }
        device = lens
    }

    func torch(_ enabled: Bool) { Self.queue.async { if !self.closed { self.applyTorch(enabled) } } }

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
        Self.queue.async { [self] in
            stopping = true
            if output.isRecording { output.stopRecording() }
        }
    }

    func close(cleanup: @escaping @MainActor @Sendable () -> Void) {
        Self.queue.async { [self] in
            guard !closed else { return }
            closed = true
            start = nil
            if output.isRecording { output.stopRecording() }
            shutDown()
            if completion != nil {
                // The caller releases its camera on cancel. Keep the delegate until didFinish
                // clears cleanup, even when the writer never received its first sample.
                self.cleanup = { [self] in withExtendedLifetime(self, cleanup) }
            } else {
                Task { @MainActor in cleanup() }
            }
        }
    }

    func fileOutput(_ output: AVCaptureFileOutput, didStartRecordingTo fileURL: URL, from connections: [AVCaptureConnection]) {
        Self.queue.async { [self] in
            if stopping || closed {
                if self.output.isRecording { self.output.stopRecording() }
            } else if let started = start {
                start = nil
                let torch = device?.hasTorch == true
                Task { @MainActor in started(torch) }
            }
        }
    }

    func fileOutput(_ output: AVCaptureFileOutput, didFinishRecordingTo fileURL: URL,
                    from connections: [AVCaptureConnection], error: Error?) {
        if let error { Self.log(error as NSError, stage: "finish") }
        let success = error == nil || (error as NSError?)?.userInfo[AVErrorRecordingSuccessfullyFinishedKey] as? Bool == true
        Self.queue.async { [self] in
            start = nil
            let done = completion
            completion = nil
            if let cleanup {
                self.cleanup = nil
                Task { @MainActor in cleanup() }
            } else {
                shutDown()
                Task { @MainActor in done?(success) }
            }
        }
    }
}
#endif
