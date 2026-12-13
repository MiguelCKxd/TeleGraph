@preconcurrency import AVFoundation
import Combine
import SwiftUI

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
    var seekPosition: Double?
    var problem: String?
    var camera: TGNoteCamera?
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
        camera = TGNoteCamera()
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
            player.isMuted = muted
            seekPosition = nil
            preview = player
            phase = .reviewing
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

    func play() {
        guard let preview else { return }
        seekPosition = nil
        if playing { preview.pause(); playing = false; return }
        let position = preview.currentTime().seconds
        if !position.isFinite || position < start || position >= end - 0.05 { seek(start) }
        preview.currentItem?.forwardPlaybackEndTime = CMTime(seconds: end, preferredTimescale: 600)
        preview.play()
        playing = true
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
        camera?.close(); camera = nil
        preview?.pause(); preview = nil; playing = false
        if let folder { try? FileManager.default.removeItem(at: folder) }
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
    @State private var hold: Task<Void, Never>?
    @State private var held = false
    @GestureState private var pressing = false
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
        .gesture(DragGesture(minimumDistance: 0, coordinateSpace: .global)
            .updating($pressing) { _, state, _ in state = true }
            .onChanged { value in
                if hold == nil {
                    held = false
                    hold = Task {
                        do { try await Task.sleep(for: .milliseconds(240)) } catch { return }
                        held = true
                        if camera { recording.begin(store, lock: false) } else { voice() }
                    }
                }
                if held && camera { recording.drag(value.translation) }
            }
            .onEnded { _ in
                hold?.cancel(); hold = nil
                if !held { switchMode() } else if camera { recording.released() }
            })
        .onChange(of: pressing) { _, down in
            if !down, let hold {
                hold.cancel()
                self.hold = nil
                if !recording.locked { recording.cancel() }
            }
        }
        .onDisappear { hold?.cancel(); hold = nil }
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

@available(iOS 17.0, *)
private struct TGNoteFinder: UIViewRepresentable {
    let session: AVCaptureSession
    final class Finder: UIView {
        override class var layerClass: AnyClass { AVCaptureVideoPreviewLayer.self }
    }
    func makeUIView(context: Context) -> Finder {
        let view = Finder()
        if let layer = view.layer as? AVCaptureVideoPreviewLayer {
            layer.session = session
            layer.videoGravity = .resizeAspectFill
        }
        return view
    }
    func updateUIView(_ uiView: Finder, context: Context) {}
}

@available(iOS 17.0, *)
struct TGNoteOverlay: View {
    let store: TGStore
    let note: TGNoteSession

    private func icon(_ key: String, _ symbol: String, fill: Color = .white.opacity(0.17),
                      _ action: @escaping () -> Void) -> some View {
        Button(action: action) {
            Image(systemName: symbol).font(.system(size: 19, weight: .semibold)).foregroundStyle(.white)
                .frame(width: 48, height: 48).background(fill, in: Circle())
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
                        note.playing = false
                    }
                if !note.playing { Image(systemName: "play.fill").font(.largeTitle).shadow(radius: 3) }
            } else if note.phase == .capturing, let camera = note.camera {
                TGNoteFinder(session: camera.session).clipShape(Circle())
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
        .accessibilityLabel(store.t(note.playing ? "Pause" : "Play"))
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
            .frame(width: 36, height: 56).contentShape(Rectangle())
            .position(x: width * point / max(0.01, note.duration), y: 28)
            .gesture(DragGesture(minimumDistance: 0, coordinateSpace: .named("note-strip")).onChanged { drag in
                trim(first, to: drag.location.x / max(1, width) * note.duration, scrubbing: true)
            }.onEnded { _ in
                note.seek(first ? note.start : note.end - 0.04)
            })
            .accessibilityLabel(store.t(first ? "Trim start" : "Trim end"))
            .accessibilityValue(String(format: "%.2f", point))
            .accessibilityAdjustableAction { trim(first, to: point + ($0 == .increment ? 0.1 : -0.1)) }
    }

    private func trim(_ first: Bool, to seconds: Double, scrubbing: Bool = false) {
        let minimum = min(0.5, note.duration)
        if first { note.start = max(0, min(seconds, note.end - minimum)) }
        else { note.end = min(note.duration, max(seconds, note.start + minimum)) }
        note.seek(first ? note.start : note.end - 0.04, scrubbing: scrubbing)
    }

    private var strip: some View {
        GeometryReader { geo in
            let width = geo.size.width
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
                handle(true, width: width)
                handle(false, width: width)
            }.frame(height: 56).coordinateSpace(name: "note-strip")
        }.frame(height: 56).padding(.horizontal, 12).environment(\.layoutDirection, .leftToRight)
    }

    @ViewBuilder private var controls: some View {
        if note.phase == .reviewing {
            strip
            HStack {
                icon("Delete", "trash", fill: .red.opacity(0.75)) { note.cancel() }
                Spacer()
                icon(note.muted ? "Unmute" : "Mute", note.muted ? "speaker.slash.fill" : "speaker.wave.2.fill") {
                    note.muted.toggle(); note.preview?.isMuted = note.muted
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
                    }.frame(width: 48, height: 72).background(.white.opacity(0.18), in: Capsule())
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
                    .frame(maxWidth: .infinity, minHeight: 46).background(.black.opacity(0.32), in: Capsule())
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
        .background(note.front && note.flash && note.phase == .capturing ? Color.white.opacity(0.92) : Color.black.opacity(0.42))
        .background(.ultraThinMaterial).contentShape(Rectangle())
        .accessibilityAction(.escape) { if note.phase != .sending { note.cancel() } }
    }
}
