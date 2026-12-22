import AVFoundation
import Combine
import MediaPlayer
import Network
import SwiftUI

/// 5.1: who holds the app's sound. A muted loop (a round note playing by itself in the chat, a GIF) used to take the
/// audio session and stop the user's music or podcast for good; it now mixes with it (`.ambient`). Something audible
/// claims `.playback` (so the ring switch does not silence it), and when the last one lets go the session is
/// deactivated with `.notifyOthersOnDeactivation`, so what the user was listening to comes back.
@MainActor
enum TGAudioRoute {
    private static var claims = 0
    /// The chat's player (voice and round messages) is playing: muted loops leave the session alone.
    private static var chatPlaying = false
    private static var settling: Task<Void, Never>?

    private static var recording: Bool {
        let category = AVAudioSession.sharedInstance().category
        return category == .playAndRecord || category == .record
    }

    /// Before a muted loop plays: it mixes with other apps' sound instead of interrupting it.
    static func silent() {
        guard claims == 0, !chatPlaying, !recording else { return }
        let session = AVAudioSession.sharedInstance()
        guard session.category != .ambient || !session.categoryOptions.contains(.mixWithOthers) else { return }
        try? session.setCategory(.ambient, mode: .default, options: [.mixWithOthers])
    }

    /// Before something audible plays (a video in the viewer, a recording being listened to).
    static func claim(_ mode: AVAudioSession.Mode) {
        claims += 1
        settling?.cancel()
        speak(mode)
    }

    /// The audible player that claimed the session has stopped.
    static func release() {
        guard claims > 0 else { return }
        claims -= 1
        settle()
    }

    /// The chat's player started or stopped. It plays through `.playback`; once it stops (and stays stopped a moment,
    /// as between two messages) the others get their sound back.
    static func chat(playing: Bool, round: Bool) {
        chatPlaying = playing
        if playing {
            settling?.cancel()
            speak(round ? .moviePlayback : .spokenAudio)
        } else {
            settle(afterNanoseconds: 600_000_000)
        }
    }

    private static func speak(_ mode: AVAudioSession.Mode) {
        guard !recording else { return }
        let session = AVAudioSession.sharedInstance()
        if session.category != .playback || session.mode != mode { try? session.setCategory(.playback, mode: mode) }
        try? session.setActive(true)
    }

    private static func settle(afterNanoseconds delay: UInt64 = 0) {
        settling?.cancel()
        settling = Task {
            if delay > 0 { do { try await Task.sleep(nanoseconds: delay) } catch { return } }
            guard claims == 0, !chatPlaying, !recording else { return }
            let session = AVAudioSession.sharedInstance()
            guard session.category == .playback else { return }
            try? session.setActive(false, options: .notifyOthersOnDeactivation)
            try? session.setCategory(.ambient, mode: .default, options: [.mixWithOthers])
        }
    }
}

@available(iOS 17.0, *)
struct TGNoteSurface: UIViewRepresentable {
    let player: AVPlayer
    /// A round note fills its circle; the viewer fits a video in the screen.
    var gravity: AVLayerVideoGravity = .resizeAspectFill

    final class Surface: UIView {
        override class var layerClass: AnyClass { AVPlayerLayer.self }
    }

    func makeUIView(context: Context) -> Surface {
        let view = Surface()
        (view.layer as? AVPlayerLayer)?.videoGravity = gravity
        return view
    }

    func updateUIView(_ view: Surface, context: Context) {
        guard let layer = view.layer as? AVPlayerLayer else { return }
        if layer.player !== player { layer.player = player }
        if layer.videoGravity != gravity { layer.videoGravity = gravity }
    }

    static func dismantleUIView(_ view: Surface, coordinator: ()) {
        (view.layer as? AVPlayerLayer)?.player = nil
    }
}

/// 5.1: Low Power Mode, which silent loops and animated stickers follow (nothing did: they kept spending the battery),
/// and Low Data Mode, which round notes' silent loops follow (each one streams its video).
@available(iOS 17.0, *)
@MainActor @Observable
final class TGPowerSaving {
    static let shared = TGPowerSaving()
    private(set) var on = ProcessInfo.processInfo.isLowPowerModeEnabled
    private(set) var lowData = false
    @ObservationIgnored private let path = NWPathMonitor()

    private init() {
        path.pathUpdateHandler = { update in
            let constrained = update.isConstrained
            Task { @MainActor in
                if TGPowerSaving.shared.lowData != constrained { TGPowerSaving.shared.lowData = constrained }
            }
        }
        path.start(queue: DispatchQueue(label: "tg.lowdata", qos: .utility))
        NotificationCenter.default.addObserver(forName: .NSProcessInfoPowerStateDidChange, object: nil, queue: .main) { _ in
            MainActor.assumeIsolated {
                let now = ProcessInfo.processInfo.isLowPowerModeEnabled
                if TGPowerSaving.shared.on != now { TGPowerSaving.shared.on = now }
            }
        }
    }
}

/// 5.1: the chat's voice or round message on the lock screen, in Control Center and under the headphones' buttons
/// (play, pause, and moving to a moment), as Telegram's. There was nothing: AirPods' buttons did nothing.
@available(iOS 17.0, *)
@MainActor
enum TGNowPlaying {
    private static weak var audio: TGChatAudio?
    private static var registered = false
    private static var shown: (elapsed: Double, at: Date, rate: Double)?

    static func show(_ audio: TGChatAudio, title: String, chat: String?) {
        self.audio = audio
        register()
        guard audio.track != nil, !audio.failed else { return clear() }
        let rate = audio.playing ? Double(audio.rate) : 0
        // Published again only when what the system works out by itself stops being right (a seek, a pause, a new
        // length): the elapsed time otherwise runs on its own.
        if let shown, shown.rate == rate, MPNowPlayingInfoCenter.default().nowPlayingInfo != nil {
            let expected = shown.elapsed + Date().timeIntervalSince(shown.at) * shown.rate
            if abs(expected - audio.elapsed) < 1.5 { return }
        }
        var info: [String: Any] = [
            MPMediaItemPropertyTitle: title,
            MPNowPlayingInfoPropertyElapsedPlaybackTime: audio.elapsed,
            MPNowPlayingInfoPropertyPlaybackRate: rate,
            MPNowPlayingInfoPropertyDefaultPlaybackRate: Double(audio.rate),
            MPNowPlayingInfoPropertyMediaType: audio.round ? MPNowPlayingInfoMediaType.video.rawValue
                : MPNowPlayingInfoMediaType.audio.rawValue,
        ]
        if let chat, !chat.isEmpty { info[MPMediaItemPropertyArtist] = chat }
        if audio.duration > 0 { info[MPMediaItemPropertyPlaybackDuration] = audio.duration }
        MPNowPlayingInfoCenter.default().nowPlayingInfo = info
        MPNowPlayingInfoCenter.default().playbackState = audio.playing ? .playing : .paused
        shown = (audio.elapsed, Date(), rate)
    }

    static func clear() {
        shown = nil
        MPNowPlayingInfoCenter.default().nowPlayingInfo = nil
        MPNowPlayingInfoCenter.default().playbackState = .stopped
    }

    private static func register() {
        guard !registered else { return }
        registered = true
        let center = MPRemoteCommandCenter.shared()
        func on(_ command: MPRemoteCommand, _ run: @escaping @MainActor (TGChatAudio, MPRemoteCommandEvent) -> Void) {
            command.isEnabled = true
            command.addTarget { event in
                Task { @MainActor in if let audio, audio.track != nil { run(audio, event) } }
                return .success
            }
        }
        on(center.playCommand) { audio, _ in if !audio.playing { audio.pauseOrResume() } }
        on(center.pauseCommand) { audio, _ in if audio.playing { audio.pauseOrResume() } }
        on(center.togglePlayPauseCommand) { audio, _ in audio.pauseOrResume() }
        on(center.changePlaybackPositionCommand) { audio, event in
            guard let event = event as? MPChangePlaybackPositionCommandEvent else { return }
            audio.seek(max(0, min(event.positionTime, audio.duration > 0 ? audio.duration : event.positionTime)))
        }
    }
}

@available(iOS 17.0, *)
struct TGNotePlaybackBar: View {
    let store: TGStore
    let audio: TGChatAudio
    @Environment(\.tgTheme) private var theme
    /// 5.1: a call, Siri or an alarm paused it: it goes on when they end, if the system says it may.
    @State private var interrupted = false

    @State private var adding = false
    private var title: String { audio.song ?? store.t(audio.round ? "Video message" : "Voice message") }

    private func addSong() {
        guard !adding, !store.locked, audio.canAddSong, let track = audio.track, let owner = store.account else { return }
        let revision = store.revision
        adding = true
        Task {
            defer { adding = false }
            do {
                _ = try await store.client.bound(to: owner).profileMusicSave(account: .string(owner),
                    id: .string(String(track.message)), peer: .number(Double(track.peer)))
                if !store.locked && store.account == owner && store.revision == revision { store.toast = store.t("Saved.") }
            } catch {
                if !store.locked && store.account == owner && store.revision == revision { store.toast = store.failureText(error) }
            }
        }
    }

    private func publish() {
        let chat = store.conversation.peer.flatMap { store.chats.chat($0) }
        TGNowPlaying.show(audio, title: title, chat: chat.map { $0.isSelf ? store.t("Saved Messages") : $0.name })
    }

    /// 5.1: voice messages get the bar too (with its speed), as in Telegram; it goes once the message has finished.
    private var shown: Bool {
        audio.track != nil && (audio.failed || audio.playing || audio.waiting || audio.duration <= 0 || audio.elapsed < audio.duration)
    }

    /// «1.5×» in the reader's own numbers (it was «1.5X»).
    private var speed: String {
        Double(audio.rate).formatted(.number.precision(.fractionLength(0...1))) + "×"
    }

    var body: some View {
        VStack(spacing: 0) {
            if shown { bar.transition(.move(edge: .top).combined(with: .opacity)) }
        }
        .clipped()
        // 5.1: the bar slides in and out instead of pushing the chat down in one frame.
        .animation(theme.reduceMotion ? nil : .easeOut(duration: 0.2), value: shown)
        .onChange(of: audio.playing, initial: true) { _, playing in
            TGAudioRoute.chat(playing: playing, round: audio.round)
            if playing { interrupted = false }
            publish()
        }
        .onChange(of: audio.elapsed) { publish() }
        .onChange(of: audio.duration) { publish() }
        .onChange(of: audio.rate) { publish() }
        .onChange(of: audio.track) { if audio.track == nil { TGNowPlaying.clear() } else { publish() } }
        .onDisappear { TGNowPlaying.clear() }
        // 5.1: the system stopped the sound (a call, Siri, headphones taken off): the bubble said «Pause» over
        // silence and took two taps to play again.
        .onReceive(NotificationCenter.default.publisher(for: AVAudioSession.interruptionNotification).receive(on: RunLoop.main)) { note in
            guard let raw = note.userInfo?[AVAudioSessionInterruptionTypeKey] as? UInt,
                  let type = AVAudioSession.InterruptionType(rawValue: raw) else { return }
            if type == .began {
                if audio.playing { audio.pauseOrResume(); interrupted = true }
            } else if interrupted {
                interrupted = false
                let options = (note.userInfo?[AVAudioSessionInterruptionOptionKey] as? UInt).map(AVAudioSession.InterruptionOptions.init)
                if options?.contains(.shouldResume) == true, !audio.playing { audio.pauseOrResume() }
            }
        }
        .onReceive(NotificationCenter.default.publisher(for: AVAudioSession.routeChangeNotification).receive(on: RunLoop.main)) { note in
            guard let raw = note.userInfo?[AVAudioSessionRouteChangeReasonKey] as? UInt,
                  AVAudioSession.RouteChangeReason(rawValue: raw) == .oldDeviceUnavailable, audio.playing else { return }
            audio.pauseOrResume()
        }
    }

    private var bar: some View {
        HStack(spacing: 10) {
            Button { audio.pauseOrResume() } label: {
                Image(systemName: audio.playing ? "pause.fill" : "play.fill").frame(width: 40, height: 44)
            }.accessibilityLabel(store.t(audio.playing ? "Pause" : "Play"))
            Text(audio.failed ? store.t("Media unavailable.") : title)
                .font(theme.font(.subheadline, bold: true)).foregroundStyle(theme.textStyle).lineLimit(1)
            Spacer(minLength: 0)
            if audio.canAddSong {
                Button(action: addSong) {
                    Image(systemName: "person.crop.circle.badge.plus").frame(width: 44, height: 44)
                }.accessibilityLabel(store.t("Add to profile")).disabled(adding)
            } else if audio.song == nil {
                Button { audio.nextSpeed() } label: {
                    Text(speed).font(.subheadline.bold()).monospacedDigit()
                        .padding(.horizontal, 9).padding(.vertical, 4).background(theme.strong.opacity(0.13), in: Capsule())
                }.accessibilityLabel(store.t("Playback speed")).accessibilityValue(speed)
            }
            Button { audio.stop() } label: {
                Image(systemName: "xmark").frame(width: 44, height: 44)
            }.accessibilityLabel(store.t("Cerrar"))
        }.padding(.horizontal, 8).buttonStyle(.plain).foregroundStyle(theme.controlStrongStyle)
            .background(theme.barFill)
            .overlay(alignment: .bottom) {
                ProgressView(value: min(1, audio.elapsed / max(0.01, audio.duration))).tint(theme.strong)
            }
    }
}

/// Only an audible note can claim the inline surface. The preference disappears with a
/// recycled row, even if a jump replaces the whole page without another scroll callback.
private struct TGInlineNoteKey: PreferenceKey {
    static let defaultValue: UUID? = nil
    static func reduce(value: inout UUID?, nextValue: () -> UUID?) {
        value = nextValue() ?? value
    }
}

@available(iOS 17.0, *)
private struct TGNoteVisibility: ViewModifier {
    @Binding var visible: Bool

    func body(content: Content) -> some View {
        if #available(iOS 18.0, *) {
            content.onScrollVisibilityChange(threshold: 0.2) { visible = $0 }
        } else {
            // LazyVStack also prepares rows outside the viewport on iOS 17.
            content.onGeometryChange(for: Bool.self) { proxy in
                guard let viewport = proxy.bounds(of: .scrollView), proxy.size.height > 0 else { return false }
                let rect = CGRect(origin: .zero, size: proxy.size)
                return rect.intersection(viewport).height >= rect.height * 0.2
            } action: { visible = $0 }
        }
    }
}

/// A corner is independent of the current size of the chat (keyboard, rotation, split view).
struct TGNoteDock {
    var right: Bool
    var bottom = false

    func centre(in area: CGRect, translation: CGSize) -> CGPoint {
        CGPoint(x: min(area.maxX, max(area.minX, (right ? area.maxX : area.minX) + translation.width)),
                y: min(area.maxY, max(area.minY, (bottom ? area.maxY : area.minY) + translation.height)))
    }

    mutating func snap(in area: CGRect, translation: CGSize) {
        let target = centre(in: area, translation: translation)
        if area.width > 0 { right = target.x >= area.midX }
        if area.height > 0 { bottom = target.y >= area.midY }
    }
}

@available(iOS 17.0, *)
private extension TGChatAudio {
    func floatingNote(inline: UUID?) -> AVPlayer? {
        // Paused notes keep the last frame and their dock. A completed note leaves the screen.
        guard round, !failed, let generation, generation != inline,
              playing || duration <= 0 || elapsed < duration else { return nil }
        return player
    }
}

@available(iOS 17.0, *)
struct TGFloatingNoteLayer: ViewModifier {
    let store: TGStore
    @Environment(TGChatAudio.self) private var audio: TGChatAudio?

    func body(content: Content) -> some View {
        content.overlayPreferenceValue(TGInlineNoteKey.self) { inline in
            if let audio, let player = audio.floatingNote(inline: inline), let track = audio.track {
                TGFloatingNote(store: store, audio: audio, player: player, track: track)
                    .id(audio.generation)
            }
        }
    }
}

@available(iOS 17.0, *)
private struct TGFloatingNote: View {
    let store: TGStore
    let audio: TGChatAudio
    let player: AVPlayer
    let track: TGChatAudio.Track
    @Environment(\.tgTheme) private var theme
    @State private var corner = TGNoteDock(right: true)
    /// 5.1: kept in @State and set back to zero inside the corner's own animation. A @GestureState went back to
    /// zero in an empty transaction when the finger lifted, so the note snapped to its old corner first.
    @State private var drag = CGSize.zero
    /// Only tells a cancelled drag (no onEnded) apart, so the note still goes back to its corner.
    @GestureState private var dragging = false

    private func jump() {
        Task { await store.conversation.jump(track.message) }
    }

    private func move(in area: CGRect) -> some Gesture {
        // A Button with a simultaneous drag may also fire on release if the
        // finger is still inside the moving button. Recognise exactly one action.
        DragGesture(minimumDistance: theme.presentation.gestures.drag(6), coordinateSpace: .global)
            .updating($dragging) { _, state, _ in state = true }
            .onChanged { value in drag = value.translation }
            .onEnded { value in
                withAnimation(theme.reduceMotion ? nil : .easeOut(duration: 0.18)) {
                    corner.snap(in: area, translation: value.translation)
                    drag = .zero
                }
            }
            .exclusively(before: TapGesture().onEnded {
                if audio.playing { jump() } else { audio.pauseOrResume() }
            })
    }

    var body: some View {
        // The scroll view already excludes the chat header, playback strip and composer.
        GeometryReader { proxy in
            let side = min(126, proxy.size.width - 20, proxy.size.height - 20)
            if side >= 64 {
                let area = CGRect(origin: .zero, size: proxy.size)
                    .insetBy(dx: side / 2 + 10, dy: side / 2 + 10)
                ZStack(alignment: .topTrailing) {
                    ZStack {
                        Circle().fill(.black)
                        TGNoteSurface(player: player).clipShape(Circle()).allowsHitTesting(false)
                        if audio.waiting { ProgressView().tint(.white) }
                        else if !audio.playing {
                            Image(systemName: "play.fill").font(.title).foregroundStyle(.white).shadow(radius: 3)
                        }
                        Circle().strokeBorder(.white.opacity(0.45), lineWidth: 2)
                        Circle().trim(from: 0, to: min(1, audio.elapsed / max(0.01, audio.duration)))
                            .stroke(.white, style: StrokeStyle(lineWidth: 3, lineCap: .round))
                            .rotationEffect(.degrees(-90)).padding(1.5)
                    }
                    .contentShape(Circle())
                    .gesture(move(in: area))
                    .accessibilityElement(children: .ignore)
                    .accessibilityAddTraits(.isButton)
                    .accessibilityLabel(store.t("Video message"))
                    .accessibilityHint(store.t(audio.playing ? "Go to message" : "Play"))
                    .accessibilityAction { if audio.playing { jump() } else { audio.pauseOrResume() } }
                    .accessibilityAction(named: store.t(audio.playing ? "Pause" : "Go to message")) {
                        if audio.playing { audio.pauseOrResume() } else { jump() }
                    }
                    Button { audio.stop() } label: {
                        Image(systemName: "xmark.circle.fill").font(.title2)
                            .foregroundStyle(.white, .black.opacity(0.75)).frame(width: 44, height: 44)
                            .contentShape(Rectangle())
                    }.accessibilityLabel(store.t("Cerrar"))
                }
                .buttonStyle(.plain)
                .frame(width: side, height: side)
                .shadow(color: .black.opacity(0.28), radius: 5, y: 2)
                .position(corner.centre(in: area, translation: drag))
            }
        }
        .onChange(of: dragging) { _, now in
            guard !now else { return }
            DispatchQueue.main.async {
                guard drag != .zero else { return }
                withAnimation(theme.reduceMotion ? nil : .easeOut(duration: 0.18)) { drag = .zero }
            }
        }
    }
}

@available(iOS 17.0, *)
struct TGNoteBubble: View {
    let store: TGStore
    let peer: Int64
    let message: TGMessage
    @Environment(TGChatAudio.self) private var audio: TGChatAudio?
    @Environment(\.scenePhase) private var phase
    @Environment(\.tgTheme) private var theme
    @Environment(\.tgMenuPreview) private var menuPreview
    @State private var visible = false
    @State private var loop: AVPlayer?
    @State private var stream = UUID().uuidString
    @State private var seeking: Double?
    /// 5.1: the ring is being dragged (after a short hold, so a swipe that starts on it still scrolls the chat).
    @State private var scrubbing = false

    private var track: TGChatAudio.Track { .init(peer: peer, message: message.id) }
    private var active: Bool { audio?.track == track }
    private var duration: Double { active ? audio?.duration ?? 0 : Double(message.duration ?? 0) }
    private var player: AVPlayer? { active ? (visible || menuPreview ? audio?.player : nil) : loop }
    private var url: URL {
        store.client.resource("/media", ["peer": String(peer), "id": String(message.id), "thumb": "0",
                                         "stream": stream, "window_account": store.account ?? ""])
    }

    private func stopLoop() {
        guard let loop else { return }
        loop.pause()
        loop.replaceCurrentItem(with: nil)
        self.loop = nil
    }

    private func tap() {
        guard let audio else { return }
        if active && !audio.failed { audio.pauseOrResume() }
        else {
            // Through `.playback` from the first frame, so the ring switch does not silence it.
            TGAudioRoute.chat(playing: true, round: true)
            audio.toggle(track, url: url, duration: message.duration, round: true)
        }
    }

    private var ring: some View {
        GeometryReader { geo in
            let time = seeking ?? audio?.elapsed ?? 0
            let part = min(1, time / max(0.01, duration))
            Circle().trim(from: 0, to: part)
                .stroke(.white, style: StrokeStyle(lineWidth: 4, lineCap: .round))
                .rotationEffect(.degrees(-90)).shadow(radius: 1)
                .overlay {
                    Circle().fill(.white).frame(width: 11, height: 11)
                        .offset(y: -geo.size.height / 2).rotationEffect(.degrees(360 * part))
                }
                .contentShape(Circle().stroke(lineWidth: 36))
                // 5.1: held a moment, then dragged. A drag from the first point took every swipe that began on the
                // ring, and the chat could not be scrolled from a playing note.
                .gesture(LongPressGesture(minimumDuration: theme.presentation.gestures.hold(0.18))
                    .sequenced(before: DragGesture(minimumDistance: 0))
                    .onChanged { value in
                        guard case .second(true, let drag) = value else { return }
                        if !scrubbing { scrubbing = true; TGHaptics.tap() }
                        guard let drag else { return }
                        let angle = atan2(drag.location.x - geo.size.width / 2, geo.size.height / 2 - drag.location.y)
                        seeking = (angle < 0 ? angle + 2 * .pi : angle) / (2 * .pi) * duration
                    }
                    .onEnded { _ in
                        if let seeking { audio?.seek(seeking) }
                        self.seeking = nil
                        scrubbing = false
                    })
        }.padding(5)
    }

    var body: some View {
        // 5.1: no silent loops with Reduce Motion or Low Power Mode on (the still picture with ▶ stays).
        let automatic = !menuPreview && visible && !active && phase == .active && store.inlineMedia && !store.locked && audio != nil
            && !theme.reduceMotion && !TGPowerSaving.shared.on && !TGPowerSaving.shared.lowData
        let seconds = Int(max(0, duration - (active ? seeking ?? audio?.elapsed ?? 0 : 0)))
        ZStack {
            Circle().fill(.black.opacity(0.35))
            if store.inlineMedia {
                // From the previews already read: a note scrolled back into view keeps its picture.
                // 5.1: the same address the chat's other previews use (bound to the account), so it is read once.
                TGCachedPicture(url: TGMediaPreview.thumbnail(store, peer: peer, message: message)) {
                    if let image = $0 { Image(uiImage: image).resizable().scaledToFill() }
                }.clipShape(Circle())
            }
            if let player {
                TGNoteSurface(player: player).clipShape(Circle())
                    .onReceive(NotificationCenter.default.publisher(for: .AVPlayerItemDidPlayToEndTime, object: player.currentItem)
                        .receive(on: RunLoop.main)) { event in
                        guard automatic, let loop, let item = event.object as? AVPlayerItem, loop.currentItem === item else { return }
                        loop.seek(to: .zero)
                        loop.play()
                    }
            }
            if active, audio?.waiting == true { ProgressView().tint(.white) }
            else if player == nil || (active && audio?.playing != true) {
                Image(systemName: "play.fill").font(.title).foregroundStyle(.white).shadow(radius: 3)
            }
        }
        .aspectRatio(1, contentMode: .fit).contentShape(Circle()).onTapGesture(perform: tap)
        .overlay(alignment: .bottom) {
            HStack(spacing: 4) {
                if !active { Image(systemName: "speaker.slash.fill") }
                Text(String(format: "%d:%02d", seconds / 60, seconds % 60)).monospacedDigit()
            }.font(.caption.bold()).foregroundStyle(.white).padding(.horizontal, 8).padding(.vertical, 3)
                .background(.black.opacity(0.52), in: Capsule()).padding(.bottom, 12).allowsHitTesting(false)
        }
        .overlay { if active { ring } }
        .frame(maxWidth: active ? 320 : 198)
        .animation(theme.reduceMotion ? nil : .easeInOut(duration: 0.22), value: active)
        .accessibilityElement(children: .ignore).accessibilityAddTraits(.isButton)
        .accessibilityLabel(store.t("Video message")).accessibilityValue(String(format: "%d:%02d", seconds / 60, seconds % 60))
        .accessibilityAction { tap() }
        .accessibilityAdjustableAction {
            if active, let audio { audio.seek(min(duration, max(0, audio.elapsed + ($0 == .increment ? 5 : -5)))) }
        }
        .modifier(TGNoteVisibility(visible: $visible))
        .preference(key: TGInlineNoteKey.self, value: active && visible && !menuPreview ? audio?.generation : nil)
        .task(id: automatic) {
            stopLoop()
            guard automatic else { return }
            // Do not open a stream for a row that was merely crossed during a flick.
            do { try await Task.sleep(for: .milliseconds(130)) } catch { return }
            let item = AVPlayerItem(url: url)
            item.preferredForwardBufferDuration = 2
            let small = AVPlayer(playerItem: item)
            small.isMuted = true
            // 5.1: a silent loop must not stop the music the user is listening to.
            small.preventsDisplaySleepDuringVideoPlayback = false
            TGAudioRoute.silent()
            loop = small
            small.play()
        }
        .onDisappear(perform: stopLoop)
    }
}
