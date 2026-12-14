import AVFoundation
import Combine
import SwiftUI

@available(iOS 17.0, *)
struct TGNoteSurface: UIViewRepresentable {
    let player: AVPlayer

    final class Surface: UIView {
        override class var layerClass: AnyClass { AVPlayerLayer.self }
    }

    func makeUIView(context: Context) -> Surface {
        let view = Surface()
        (view.layer as? AVPlayerLayer)?.videoGravity = .resizeAspectFill
        return view
    }

    func updateUIView(_ view: Surface, context: Context) {
        if let layer = view.layer as? AVPlayerLayer, layer.player !== player { layer.player = player }
    }

    static func dismantleUIView(_ view: Surface, coordinator: ()) {
        (view.layer as? AVPlayerLayer)?.player = nil
    }
}

@available(iOS 17.0, *)
struct TGNotePlaybackBar: View {
    let store: TGStore
    let audio: TGChatAudio
    @Environment(\.tgTheme) private var theme

    var body: some View {
        if audio.round {
            HStack(spacing: 10) {
                Button { audio.pauseOrResume() } label: {
                    Image(systemName: audio.playing ? "pause.fill" : "play.fill").frame(width: 40, height: 44)
                }.accessibilityLabel(store.t(audio.playing ? "Pause" : "Play"))
                Text(store.t(audio.failed ? "Media unavailable." : "Video message"))
                    .font(theme.font(.subheadline, bold: true)).foregroundStyle(theme.text).lineLimit(1)
                Spacer(minLength: 0)
                Button { audio.nextSpeed() } label: {
                    Text(String(format: "%gX", audio.rate)).font(.subheadline.bold()).monospacedDigit()
                        .padding(.horizontal, 9).padding(.vertical, 4).background(theme.strong.opacity(0.13), in: Capsule())
                }.accessibilityLabel(store.t("Playback speed")).accessibilityValue(String(format: "%gX", audio.rate))
                Button { audio.stop() } label: {
                    Image(systemName: "xmark").frame(width: 44, height: 44)
                }.accessibilityLabel(store.t("Cerrar"))
            }.padding(.horizontal, 8).buttonStyle(.plain).foregroundStyle(theme.controlStrong)
                .background(theme.fill(theme.bar))
                .overlay(alignment: .bottom) {
                    ProgressView(value: min(1, audio.elapsed / max(0.01, audio.duration))).tint(theme.strong)
                }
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
    @GestureState private var drag = CGSize.zero

    private func jump() {
        Task { await store.conversation.jump(track.message) }
    }

    private func move(in area: CGRect) -> some Gesture {
        // A Button with a simultaneous drag may also fire on release if the
        // finger is still inside the moving button. Recognise exactly one action.
        DragGesture(minimumDistance: 6, coordinateSpace: .global)
            .updating($drag) { value, state, _ in state = value.translation }
            .onEnded { value in
                withAnimation(theme.reduceMotion ? nil : .easeOut(duration: 0.18)) {
                    corner.snap(in: area, translation: value.translation)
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
            let sound = AVAudioSession.sharedInstance()
            try? sound.setCategory(.playback, mode: .moviePlayback)
            try? sound.setActive(true)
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
                .gesture(DragGesture(minimumDistance: 1)
                    .onChanged { value in
                        let angle = atan2(value.location.x - geo.size.width / 2, geo.size.height / 2 - value.location.y)
                        seeking = (angle < 0 ? angle + 2 * .pi : angle) / (2 * .pi) * duration
                    }
                    .onEnded { _ in
                        if let seeking { audio?.seek(seeking) }
                        self.seeking = nil
                    })
        }.padding(5)
    }

    var body: some View {
        let automatic = !menuPreview && visible && !active && phase == .active && store.inlineMedia && !store.locked && audio != nil
        let seconds = Int(max(0, duration - (active ? seeking ?? audio?.elapsed ?? 0 : 0)))
        ZStack {
            Circle().fill(.black.opacity(0.35))
            if store.inlineMedia {
                // From the previews already read: a note scrolled back into view keeps its picture.
                TGCachedPicture(url: store.client.resource("/media", ["peer": String(peer), "id": String(message.id), "thumb": "1"])) {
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
            loop = small
            small.play()
        }
        .onDisappear(perform: stopLoop)
    }
}
