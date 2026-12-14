@preconcurrency import AVFoundation
import Combine
import SwiftUI

/// Freeze the starting interval for a gesture. An interior drag moves a cut without changing its length.
struct TGNoteTrimDrag {
    enum Part { case start, end, range }
    let start: Double
    let end: Double
    let duration: Double
    let part: Part

    init(start: Double, end: Double, duration: Double, position: Double, width: Double) {
        self.start = start
        self.end = end
        self.duration = duration
        let left = position - width * start / max(0.001, duration)
        let right = width * end / max(0.001, duration) - position
        if left > 14 && right > 14 && end - start < duration { part = .range }
        else { part = left < right ? .start : .end }
    }

    func moved(by delta: Double) -> ClosedRange<Double> {
        let minimum = min(0.5, duration)
        switch part {
        case .start: return max(0, min(start + delta, end - minimum))...end
        case .end: return start...min(duration, max(end + delta, start + minimum))
        case .range:
            let shift = min(duration - end, max(-start, delta))
            return (start + shift)...min(duration, end + shift)
        }
    }
}

@available(iOS 17.0, *)
@MainActor @Observable
final class TGNoteSession {
    enum Phase { case idle, preparing, capturing, finishing, reviewing, sending }
    enum Finish { case pause, send, flip }
    private(set) var phase: Phase = .idle
    var locked = false
    var front = true
    var flash = false
    var torch = false
    var muted = false
    var start = 0.0
    var end = 0.0
    var left = 0.0
    var up = 0.0
    var began: Date?
    var frames: [UIImage] = []
    var preview: AVPlayer?
    var playing = false
    private(set) var listening = false
    var seekPosition: Double?
    var problem: String?
    var camera: TGNoteCamera?
    fileprivate var finder: TGNoteFinder?
    private var clips: [TGNoteClip] = [] {
        didSet { duration = clips.reduce(0) { $0 + $1.duration } }
    }
    private(set) var duration = 0.0
    private var owner: String?
    private var peer: Int64?
    private var reply: Int64?
    private var topic: Int64?
    private var thread: Int64?
    private var folder: URL?
    private var work: Task<Void, Never>?
    private var thumbs: Task<Void, Never>?
    private var finish: Finish = .pause
    var active: Bool { phase != .idle }
    var selection: [TGNoteClip] { TGNoteClip.trim(clips, start: start, end: end) }

    func elapsed(_ date: Date) -> Double {
        min(60, duration + (began.map { max(0, date.timeIntervalSince($0)) } ?? 0))
    }

    private func current(_ store: TGStore, _ path: URL) -> Bool {
        guard path == folder, !Task.isCancelled else { return false }
        let chat = store.conversation
        guard !store.locked, store.account == owner, chat.peer == peer, chat.threadRoot == thread,
              chat.topic?.id == topic else { cancel(); return false }
        return true
    }

    func begin(_ store: TGStore, lock: Bool) {
        let chat = store.conversation
        guard !active, chat.peer != nil, let account = store.account, account == chat.account else { return }
        let path = FileManager.default.temporaryDirectory.appendingPathComponent("note-" + UUID().uuidString, isDirectory: true)
        do { try FileManager.default.createDirectory(at: path, withIntermediateDirectories: false,
                                                     attributes: [.protectionKey: FileProtectionType.complete]) }
        catch { store.toast = store.t("Error"); return }
        folder = path
        peer = chat.peer; owner = account; reply = chat.replyTo; topic = chat.topic?.id; thread = chat.threadRoot
        locked = lock
        phase = .preparing
        work = Task {
            let video = await AVCaptureDevice.requestAccess(for: .video)
            guard current(store, path) else { return }
            let audio = video ? await AVCaptureDevice.requestAccess(for: .audio) : false
            guard current(store, path) else { return }
            guard audio else {
                store.toast = store.t("Allow camera and microphone access")
                cancel()
                return
            }
            let camera = TGNoteCamera()
            self.camera = camera
            finder = TGNoteFinder(session: camera.session)
            record(store)
        }
    }

    private func record(_ store: TGStore) {
        guard let path = folder, let camera else { return }
        phase = .preparing
        finish = .pause
        problem = nil
        let url = path.appendingPathComponent(UUID().uuidString + ".mov")
        camera.record(url: url, front: front, flash: flash, remaining: max(0.1, 60 - duration)) { [weak self] torch in
            guard let self, self.current(store, path), self.phase == .preparing else { return }
            self.torch = torch
            self.began = Date()
            self.phase = .capturing
            TGHaptics.tap()
        } finished: { [weak self] success in
            guard let self, self.current(store, path) else { return }
            self.began = nil
            self.phase = .finishing
            self.locked = true
            self.work = Task { await self.append(store, path: path, url: url, success: success) }
        }
    }

    private func append(_ store: TGStore, path: URL, url: URL, success: Bool) async {
        let asset = AVURLAsset(url: url)
        let track = try? await asset.loadTracks(withMediaType: .video).first
        let seconds = (try? await track?.load(.timeRange))?.duration.seconds ?? 0
        guard current(store, path) else { return }
        if success && seconds.isFinite && seconds > 0.05 {
            clips.append(TGNoteClip(url: url, duration: min(60 - duration, seconds)))
        } else if clips.isEmpty {
            store.toast = store.t(success ? "Nothing was recorded." : "Could not start recording.")
            cancel()
            return
        } else {
            problem = store.t("Could not start recording.")
            finish = .pause
        }
        start = 0; end = duration
        if finish == .flip && duration < 59.9 {
            front.toggle()
            flash = false
            record(store)
        } else if finish == .send {
            await submit(store, path: path)
        } else {
            await review(store, path: path)
        }
    }

    func stop(_ action: Finish) {
        guard phase == .capturing else { return }
        finish = action
        phase = .finishing
        camera?.stop()
    }

    func drag(_ translation: CGSize) {
        guard active && !locked else { return }
        left = max(0, -translation.width); up = max(0, -translation.height)
        if left > 82 && left > up {
            TGHaptics.tap()
            cancel()
        } else if up > 64 {
            locked = true
            left = 0; up = 0
            TGHaptics.tap()
        }
    }

    func released() {
        guard !locked else { return }
        if phase == .capturing { stop(.send) }
        else if phase == .preparing { cancel() }
    }

    private func review(_ store: TGStore, path: URL) async {
        do {
            // A pause is a non-destructive preview. Only Send should encode and write an MP4.
            let (film, layout) = try await TGNoteClip.compose(clips, muted: false)
            guard current(store, path) else { return }
            let item = AVPlayerItem(asset: film)
            item.videoComposition = layout
            let player = AVPlayer(playerItem: item)
            // The first loop is private. Muting the outgoing file is a separate, explicit action.
            listening = false
            player.isMuted = true
            seekPosition = nil
            preview = player
            phase = .reviewing
            replay()
            thumbs = Task {
                let image = AVAssetImageGenerator(asset: film)
                image.videoComposition = layout
                image.maximumSize = CGSize(width: 100, height: 100)
                image.requestedTimeToleranceAfter = .zero
                image.requestedTimeToleranceBefore = CMTime(seconds: 0.15, preferredTimescale: 600)
                for index in 0..<10 {
                    guard !Task.isCancelled else { return }
                    let time = CMTime(seconds: duration * (Double(index) + 0.5) / 10, preferredTimescale: 600)
                    if let frame = try? await image.image(at: time), !Task.isCancelled {
                        frames.append(UIImage(cgImage: frame.image))
                    }
                }
            }
        } catch {
            if current(store, path) { phase = .reviewing; problem = store.failureText(error) ?? store.t("Error") }
        }
    }

    func replay() {
        guard phase == .reviewing, let preview else { return }
        preview.seek(to: CMTime(seconds: start, preferredTimescale: 600), toleranceBefore: .zero, toleranceAfter: .zero)
        startPlaying()
    }

    private func startPlaying() {
        guard let preview else { return }
        seekPosition = nil
        preview.currentItem?.forwardPlaybackEndTime = CMTime(seconds: end, preferredTimescale: 600)
        preview.play()
        playing = true
    }

    func toggleMute() {
        muted.toggle()
        listening = !muted
        preview?.isMuted = muted
    }

    func play() {
        guard phase == .reviewing, let preview else { return }
        if !listening && !muted {
            listening = true
            preview.isMuted = false
            replay()
            return
        }
        if playing { preview.pause(); playing = false; return }
        let position = preview.currentTime().seconds
        if !position.isFinite || position < start || position >= end - 0.05 { replay() }
        else { startPlaying() }
    }

    func seek(_ value: Double, scrubbing: Bool = false) {
        preview?.pause()
        playing = false
        seekPosition = max(0, min(value, duration - 0.04))
        preview?.currentItem?.forwardPlaybackEndTime = .invalid
        let tolerance = scrubbing ? CMTime(value: 2, timescale: 30) : .zero
        preview?.seek(to: CMTime(seconds: max(0, min(value, duration - 0.04)), preferredTimescale: 600),
                      toleranceBefore: tolerance, toleranceAfter: tolerance)
    }

    func resume(_ store: TGStore) {
        guard phase == .reviewing, end - start < 59.9 else { return }
        thumbs?.cancel()
        preview?.pause(); preview = nil; playing = false
        frames = []
        clips = selection
        start = 0; end = duration
        record(store)
    }

    func send(_ store: TGStore) {
        if phase == .capturing { stop(.send); return }
        guard phase == .reviewing, let path = folder else { return }
        phase = .sending
        work = Task { await submit(store, path: path) }
    }

    private func submit(_ store: TGStore, path: URL) async {
        guard let peer, let owner, current(store, path) else { return }
        phase = .sending
        preview?.pause(); playing = false
        var staged: String?
        do {
            let file = path.appendingPathComponent(UUID().uuidString + ".mp4")
            defer { try? FileManager.default.removeItem(at: file) }
            try await TGNoteClip.render(selection, muted: muted, to: file)
            guard current(store, path) else { return }
            let result = try await store.client.upload(file, name: "video.mp4")
            guard let key = result["result"]?["key"]?.string else { throw CocoaError(.fileWriteUnknown) }
            staged = key
            guard current(store, path) else {
                _ = try? await store.client.discardFiles(keys: [.string(key)])
                return
            }
            let number: (Int64) -> JSONValue = { .number(Double($0)) }
            _ = try await store.client.sendVideoNote(peer: number(peer), key: .string(key), duration: .number(end - start),
                    replyTo: reply.map(number), threadRoot: thread.map(number), account: .string(owner), topicId: topic.map(number))
            guard current(store, path) else { return }
            if reply != nil, store.conversation.replyTo == reply { store.conversation.reply(nil) }
            TGHaptics.success()
            cancel()
        } catch {
            // A transport failure can mean the queue accepted the item. discard_files protects queued files.
            if let staged { _ = try? await store.client.discardFiles(keys: [.string(staged)]) }
            guard current(store, path) else { return }
            problem = store.failureText(error) ?? store.t("Error")
            if preview == nil { await review(store, path: path) }
            else { phase = .reviewing }
        }
    }

    func cancel() {
        guard active else { return }
        work?.cancel(); work = nil
        thumbs?.cancel(); thumbs = nil
        if let camera {
            camera.close { [folder, finder] in
                // Keep the preview connected and the directory alive until the writer has closed.
                withExtendedLifetime(finder) {
                    if let folder { try? FileManager.default.removeItem(at: folder) }
                }
            }
        } else if let folder { try? FileManager.default.removeItem(at: folder) }
        camera = nil; finder = nil
        preview?.pause(); preview = nil; playing = false
        folder = nil; owner = nil; peer = nil
        phase = .idle; began = nil; problem = nil
        front = true; flash = false; muted = false; locked = false
        up = 0; left = 0; start = 0; end = 0
        frames = []; clips = []
    }
}

@available(iOS 17.0, *)
struct TGNoteControl: View {
    let store: TGStore
    let modern: Bool
    let secret: Bool
    let voice: () -> Void
    @Environment(\.tgTheme) private var theme
    @Environment(TGNoteSession.self) private var recording
    @AppStorage("chat_video_note") private var video = false
    @State private var held = false
    private var camera: Bool { video && !secret }

    private func switchMode() {
        if secret { voice(); return }
        video.toggle()
        TGHaptics.tap()
    }

    var body: some View {
        Group {
            if modern {
                Image(systemName: camera ? "video.fill" : "mic.fill")
                    .font(.system(size: 18, weight: .semibold)).foregroundStyle(theme.background)
                    .frame(width: 44, height: 44).background(theme.strong, in: Circle())
            } else {
                Text(camera ? "📹" : "🎙").font(theme.ems(1.15))
                    .frame(minWidth: 44, minHeight: 44)
            }
        }
        .contentShape(Rectangle())
        // 5.0: a UIKit press, not a SwiftUI drag: the camera's overlay appears over this button while the finger is
        // still down, and SwiftUI cancelled its gesture then (the note stopped before a second). A UIKit recogniser
        // keeps the touch it began with whatever is drawn over it; only the system (a call, an alert) cancels it.
        .overlay {
            TGHoldRecognizer(delay: 0.24) { phase, translation in
                switch phase {
                case .tap: switchMode()
                case .began:
                    held = true
                    if camera { recording.begin(store, lock: false) } else { voice() }
                case .moved: if held && camera { recording.drag(translation) }
                case .ended:
                    if held && camera { recording.released() }
                    held = false
                case .cancelled:
                    if held && camera && !recording.locked { recording.cancel() }
                    held = false
                }
            }
        }
        .accessibilityAddTraits(.isButton)
        .accessibilityLabel(store.t(camera ? "Video message" : "Voice message"))
        .accessibilityHint(store.t("Hold to record"))
        .accessibilityAction { switchMode() }
        .accessibilityAction(named: store.t("Voice message")) { voice() }
        .accessibilityActions {
            if !secret { Button(store.t("Video message")) { recording.begin(store, lock: true) } }
        }
    }
}

/// 5.0: a tap, or a press held `delay` seconds and then dragged, as UIKit tracks it: the touch stays with the
/// view it began on even when another view is put over it (the video note's camera).
@available(iOS 17.0, *)
private struct TGHoldRecognizer: UIViewRepresentable {
    enum Phase { case tap, began, moved, ended, cancelled }
    let delay: Double
    let action: (Phase, CGSize) -> Void

    func makeCoordinator() -> Coordinator { Coordinator() }

    func makeUIView(context: Context) -> UIView {
        let view = UIView()
        view.backgroundColor = .clear
        let press = UILongPressGestureRecognizer(target: context.coordinator, action: #selector(Coordinator.press(_:)))
        press.minimumPressDuration = delay
        press.allowableMovement = 10
        let tap = UITapGestureRecognizer(target: context.coordinator, action: #selector(Coordinator.tap(_:)))
        tap.require(toFail: press)
        view.addGestureRecognizer(press)
        view.addGestureRecognizer(tap)
        return view
    }

    func updateUIView(_ uiView: UIView, context: Context) { context.coordinator.action = action }

    @MainActor final class Coordinator: NSObject {
        var action: ((Phase, CGSize) -> Void)?
        private var origin = CGPoint.zero

        @objc func tap(_ recognizer: UITapGestureRecognizer) {
            if recognizer.state == .ended { action?(.tap, .zero) }
        }

        @objc func press(_ recognizer: UILongPressGestureRecognizer) {
            let point = recognizer.location(in: nil)
            let moved = CGSize(width: point.x - origin.x, height: point.y - origin.y)
            switch recognizer.state {
            case .began: origin = point; action?(.began, .zero)
            case .changed: action?(.moved, moved)
            case .ended: action?(.ended, moved)
            case .cancelled, .failed: action?(.cancelled, moved)
            default: break
            }
        }
    }
}

@available(iOS 17.0, *)
private struct TGNoteFinder: UIViewRepresentable {
    private let view: Finder
    final class Finder: UIView {
        override class var layerClass: AnyClass { AVCaptureVideoPreviewLayer.self }
    }
    init(session: AVCaptureSession) {
        view = Finder()
        if let layer = view.layer as? AVCaptureVideoPreviewLayer {
            layer.session = session
            layer.videoGravity = .resizeAspectFill
        }
    }
    func makeUIView(context: Context) -> Finder { view }
    func updateUIView(_ uiView: Finder, context: Context) {}
}

@available(iOS 17.0, *)
struct TGNoteOverlay: View {
    let store: TGStore
    let note: TGNoteSession
    @State private var trimDrag: TGNoteTrimDrag?
    @State private var resumeLoop = false

    private var screenLight: Bool { note.front && note.flash && note.phase == .capturing }
    private var glass: Color { screenLight ? .black.opacity(0.62) : .white.opacity(0.17) }

    private func icon(_ key: String, _ symbol: String, fill: Color? = nil,
                      _ action: @escaping () -> Void) -> some View {
        Button(action: action) {
            Image(systemName: symbol).font(.system(size: 19, weight: .semibold)).foregroundStyle(.white)
                .frame(width: 48, height: 48).background(fill ?? glass, in: Circle())
        }.accessibilityLabel(store.t(key)).buttonStyle(.plain)
    }

    private var preview: some View {
        ZStack {
            Circle().fill(Color.black.opacity(0.82))
            if let player = note.preview {
                TGNoteSurface(player: player).clipShape(Circle())
                    .onReceive(NotificationCenter.default.publisher(for: .AVPlayerItemDidPlayToEndTime, object: player.currentItem)
                        .receive(on: RunLoop.main)) { event in
                        guard let item = event.object as? AVPlayerItem, note.preview?.currentItem === item else { return }
                        if note.playing { note.replay() }
                    }
                if !note.playing { Image(systemName: "play.fill").font(.largeTitle).shadow(radius: 3) }
                if !note.listening {
                    VStack {
                        Spacer()
                        Image(systemName: "speaker.slash.fill").font(.caption.bold()).padding(7)
                            .background(.black.opacity(0.6), in: Circle()).padding(.bottom, 16)
                    }
                }
            } else if note.phase == .capturing, let finder = note.finder {
                finder.clipShape(Circle())
            } else if note.phase != .reviewing { ProgressView().tint(.white) }
            TimelineView(.animation(minimumInterval: 1.0 / 30, paused: note.phase != .capturing && !note.playing)) { tick in
                let paused = !note.playing && note.preview != nil ? note.seekPosition : nil
                let time = paused ?? note.preview?.currentTime().seconds ?? note.elapsed(tick.date)
                let progress = note.preview == nil ? time / 60 : (time - note.start) / max(note.end - note.start, 0.01)
                Circle().trim(from: 0, to: time.isFinite ? min(1, max(0, progress)) : 0)
                    .stroke(.cyan, style: StrokeStyle(lineWidth: 5, lineCap: .round))
                    .rotationEffect(.degrees(-90)).padding(-5)
            }
        }
        .aspectRatio(1, contentMode: .fit).frame(maxWidth: 420, maxHeight: 420)
        .contentShape(Circle()).onTapGesture { note.play() }
        .accessibilityLabel(store.t(!note.listening && !note.muted ? "Unmute" : note.playing ? "Pause" : "Play"))
    }

    private var timer: some View {
        TimelineView(.animation(minimumInterval: 1.0 / 60, paused: note.phase != .capturing)) { tick in
            let time = note.phase == .reviewing ? note.end - note.start : note.elapsed(tick.date)
            let units = Int(max(0, time) * 100)
            HStack(spacing: 5) {
                if note.phase == .capturing { Circle().fill(.red).frame(width: 10, height: 10) }
                Text(String(format: "%d:%02d,%02d", units / 6000, units / 100 % 60, units % 100))
                    .monospacedDigit().font(.subheadline.bold()).lineLimit(1)
            }
        }.fixedSize()
    }

    private func handle(_ first: Bool, width: CGFloat) -> some View {
        let point = first ? note.start : note.end
        return Capsule().fill(.white).frame(width: 3, height: 21)
            .frame(width: 15, height: 51).background(.blue, in: RoundedRectangle(cornerRadius: 5))
            .position(x: width * point / max(0.01, note.duration) + (first ? -7 : 7), y: 28)
            .accessibilityLabel(store.t(first ? "Trim start" : "Trim end"))
            .accessibilityValue(String(format: "%.2f", point))
            .accessibilityAdjustableAction {
                let drag = TGNoteTrimDrag(start: note.start, end: note.end, duration: note.duration,
                                          position: first ? 0 : width, width: width)
                adjust(drag, by: $0 == .increment ? 0.1 : -0.1, finish: true)
            }
    }

    private func adjust(_ drag: TGNoteTrimDrag, by delta: Double, finish: Bool) {
        let bounds = drag.moved(by: delta)
        note.start = bounds.lowerBound
        note.end = bounds.upperBound
        if finish && (resumeLoop || note.playing) { note.replay() }
        else { note.seek(drag.part == .end ? note.end - 0.04 : note.start, scrubbing: !finish) }
    }

    private func trimGesture(width: CGFloat) -> some Gesture {
        DragGesture(minimumDistance: 1)
            .onChanged { value in
                if trimDrag == nil {
                    resumeLoop = note.playing
                    trimDrag = TGNoteTrimDrag(start: note.start, end: note.end, duration: note.duration,
                                              position: value.startLocation.x - 16, width: width)
                }
                if let trimDrag { adjust(trimDrag, by: value.translation.width / width * note.duration, finish: false) }
            }
            .onEnded { value in
                if let trimDrag { adjust(trimDrag, by: value.translation.width / width * note.duration, finish: true) }
                trimDrag = nil
                resumeLoop = false
            }
    }

    private var strip: some View {
        GeometryReader { geo in
            let width = max(1, geo.size.width - 32)
            let scale = width / max(0.01, note.duration)
            ZStack(alignment: .leading) {
                HStack(spacing: 0) {
                    ForEach(note.frames.indices, id: \.self) { index in
                        Image(uiImage: note.frames[index]).resizable().scaledToFill().frame(width: width / 10, height: 48).clipped()
                    }
                }
                .frame(width: width, height: 48, alignment: .leading).background(.black.opacity(0.35))
                .clipShape(RoundedRectangle(cornerRadius: 6))
                Rectangle().fill(.black.opacity(0.55)).frame(width: note.start * scale, height: 48)
                Rectangle().fill(.black.opacity(0.55)).frame(width: max(0, width - note.end * scale), height: 48).offset(x: note.end * scale)
                Rectangle().stroke(.blue, lineWidth: 3).frame(width: max(0, (note.end - note.start) * scale), height: 48)
                    .offset(x: note.start * scale)
                TimelineView(.animation(minimumInterval: 1.0 / 30, paused: !note.playing)) { _ in
                    let time = note.seekPosition ?? note.preview?.currentTime().seconds ?? note.start
                    let value = time.isFinite ? min(note.end, max(note.start, time)) : note.start
                    Capsule().fill(.white).frame(width: 2, height: 46).shadow(radius: 1)
                        .offset(x: value * scale - 1)
                }
                handle(true, width: width)
                handle(false, width: width)
            }.frame(width: width, height: 56).padding(.horizontal, 16)
                .contentShape(Rectangle()).gesture(trimGesture(width: width))
                .onDisappear { trimDrag = nil; resumeLoop = false }
        }.frame(height: 56).environment(\.layoutDirection, .leftToRight)
    }

    @ViewBuilder private var controls: some View {
        if note.phase == .reviewing {
            strip
            HStack {
                icon("Delete", "trash", fill: .red.opacity(0.75)) { note.cancel() }
                Spacer()
                icon(note.muted ? "Unmute" : "Mute", note.muted ? "speaker.slash.fill" : "speaker.wave.2.fill") {
                    note.toggleMute()
                }
                Spacer()
                timer
                Spacer()
                icon("Continue recording", "video.fill") { note.resume(store) }.disabled(note.end - note.start >= 59.9)
                Spacer()
                icon("Enviar", "arrow.up", fill: .blue) { note.send(store) }
            }
        } else if note.phase == .capturing || note.phase == .preparing {
            HStack {
                Spacer()
                if note.locked {
                    icon("Pause", "pause.fill") { note.stop(.pause) }.disabled(note.phase != .capturing)
                } else {
                    VStack(spacing: 6) {
                        Image(systemName: "lock.fill")
                        Image(systemName: "chevron.up")
                    }.frame(width: 48, height: 72).background(glass, in: Capsule())
                        .offset(y: -min(60, note.up)).accessibilityLabel(store.t("Lock recording"))
                }
            }
            HStack(spacing: 6) {
                icon("Switch camera", "camera.rotate.fill") { note.stop(.flip) }.disabled(note.phase != .capturing)
                icon("Flash", note.flash ? "bolt.fill" : "bolt.slash.fill") {
                    note.flash.toggle()
                    note.camera?.torch(note.flash && !note.front)
                }.disabled(!note.front && !note.torch)
                HStack(spacing: 7) {
                    timer
                    if note.locked {
                        Button(store.t("Cancelar")) { note.cancel() }.foregroundStyle(.red)
                    } else {
                        Text("‹ " + store.t("Cancelar")).offset(x: -min(note.left, 45)).opacity(1 - note.left / 100)
                            .accessibilityLabel(store.t("Slide to cancel"))
                    }
                }.lineLimit(1).minimumScaleFactor(0.6).padding(.horizontal, 9)
                    .frame(maxWidth: .infinity, minHeight: 46).background(.black.opacity(screenLight ? 0.62 : 0.32), in: Capsule())
                if note.locked {
                    icon("Enviar", "arrow.up", fill: .blue) { note.send(store) }.disabled(note.phase != .capturing)
                } else {
                    icon("Lock recording", "video.fill", fill: .blue) { note.locked = true }
                }
            }
        } else {
            HStack { ProgressView().tint(.white); Text(store.t(note.phase == .sending ? "Enviando..." : "Saving…")) }
                .frame(height: 48)
        }
    }

    var body: some View {
        VStack(spacing: 12) {
            Spacer(minLength: 0)
            preview.layoutPriority(-1).padding(10)
            Spacer(minLength: 0)
            if let problem = note.problem { Text(problem).font(.footnote).foregroundStyle(.white) }
            controls
        }
        .padding(.horizontal, 16).padding(.vertical, 12).frame(maxWidth: 560).frame(maxWidth: .infinity, maxHeight: .infinity)
        .foregroundStyle(.white)
        .background(screenLight ? Color.white.opacity(0.92) : Color.black.opacity(0.42))
        .background(.ultraThinMaterial).contentShape(Rectangle())
        .accessibilityAction(.escape) { if note.phase != .sending { note.cancel() } }
    }
}
