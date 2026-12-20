@preconcurrency import AVFoundation
import Foundation

/// A background export owns its output until completion, including cancellation.
@objc(TGMediaExport) final class TGMediaExport: NSObject, @unchecked Sendable {
    private let lock = NSLock()
    private var code = 0
    private var operation: Task<Void, Never>?
    @objc var stateCode: Int { lock.withLock { code } }

    @objc(start:target:limit:)
    static func start(_ source: String, target: String, limit: Int) -> TGMediaExport {
        let job = TGMediaExport()
        job.operation = Task.detached(priority: .utility) {
            do {
                let changed = try await transcode(URL(fileURLWithPath: source), URL(fileURLWithPath: target), limit)
                job.lock.withLock { job.code = changed ? 1 : 2 }
            } catch {
                job.lock.withLock { job.code = -1 }
            }
        }
        return job
    }

    @objc func cancel() { operation?.cancel() }

    private static func transcode(_ source: URL, _ target: URL, _ limit: Int) async throws -> Bool {
        let asset = AVURLAsset(url: source)
        guard let track = try await asset.loadTracks(withMediaType: .video).first else {
            throw CocoaError(.fileReadCorruptFile)
        }
        let size = try await track.load(.naturalSize)
        let preset: String, longest: CGFloat
        switch limit {
        case 480: (preset, longest) = (AVAssetExportPreset640x480, 640)
        case 720: (preset, longest) = (AVAssetExportPreset1280x720, 1280)
        case 1080: (preset, longest) = (AVAssetExportPreset1920x1080, 1920)
        default: throw CocoaError(.fileWriteUnknown)
        }
        try Task.checkCancellation()
        if max(size.width, size.height) <= longest && min(size.width, size.height) <= CGFloat(limit) { return false }
        guard let session = AVAssetExportSession(asset: asset, presetName: preset),
              session.supportedFileTypes.contains(.mp4) else { throw CocoaError(.fileWriteUnknown) }
        session.shouldOptimizeForNetworkUse = true
        if #available(iOS 18, macOS 15, *) {
            try await session.export(to: target, as: .mp4)
        } else {
            session.outputURL = target
            session.outputFileType = .mp4
            struct Handle: @unchecked Sendable { let value: AVAssetExportSession }
            let handle = Handle(value: session)
            try await withTaskCancellationHandler {
                try Task.checkCancellation()
                await handle.value.export()
                guard handle.value.status == .completed else { throw handle.value.error ?? CocoaError(.fileWriteUnknown) }
            } onCancel: { handle.value.cancelExport() }
        }
        try Task.checkCancellation()
        return true
    }
}
