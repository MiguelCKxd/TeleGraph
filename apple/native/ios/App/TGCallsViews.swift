// 4.0 phase 3s: «Llamadas» drawn in both designs. The call on now covers the screens as app.js's call layer: in
// «Clásico» a framed panel with its «[ Button ]» row, in «Moderno» a full-screen call with round buttons. A group
// call lists its participants and can be minimised: a pill in «Clásico», a bubble to drag to either side in «Moderno».
// The history is a screen of its own («Todas» and «Perdidas»), and the sheets (a voice chat, a participant, the
// volume, inviting and a conference) rise over any screen. The model is TGCalls.swift; as native/android/App/TGCallsViews.kt.
import SwiftUI

/// 5.1: the height of the window the app is in. Sheets and panels took a share of the whole screen's, which is
/// wrong in an iPad's Split View, Slide Over or Stage Manager window (they grew past the window).
@MainActor func tgWindowHeight() -> CGFloat {
    let windows = UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }.flatMap(\.windows)
    return (windows.first(where: \.isKeyWindow) ?? windows.first)?.bounds.height ?? UIScreen.main.bounds.height
}

// MARK: - the call layer

/// The call on now (or a group's), over the screens; nothing when there is none.
@available(iOS 17.0, *)
struct TGCallLayer: View {
    @ObservedObject var store: TGStore
    @ObservedObject var calls: TGCalls
    let modern: Bool
    @Environment(\.tgTheme) private var theme

    init(store: TGStore, modern: Bool) {
        self.store = store
        calls = store.calls
        self.modern = modern
    }

    var body: some View {
        ZStack {
            if let call = calls.call {
                TGPrivateCallView(store: store, calls: calls, call: call, modern: modern)
                    // 5.1: VoiceOver stays inside the call (it wandered through the chats hidden behind it).
                    .accessibilityAddTraits(.isModal)
                    .transition(.opacity.combined(with: .scale(scale: 0.97)))
            } else if let group = calls.group {
                if calls.minimised {
                    TGCallBubble(store: store, calls: calls, group: group, modern: modern)
                } else {
                    TGGroupCallView(store: store, calls: calls, group: group, modern: modern)
                        .accessibilityAddTraits(.isModal)
                        .transition(.opacity.combined(with: .scale(scale: 0.97)))
                }
            }
        }
        .animation(theme.spring, value: calls.call?.token)
        .animation(theme.spring, value: calls.group?.token)
        .animation(theme.spring, value: calls.minimised)
        // 5.1: a call coming up over the app takes the keyboard down (it stayed over the call's buttons and kept typing
        // into the hidden composer), and VoiceOver is told the screen changed.
        .onChange(of: shown) { _, now in
            guard now != nil else { return }
            UIApplication.shared.sendAction(#selector(UIResponder.resignFirstResponder), to: nil, from: nil, for: nil)
            AccessibilityNotification.ScreenChanged(nil).post()
        }
    }

    /// The call filling the screen now, if any.
    private var shown: String? { calls.call?.token ?? (calls.minimised ? nil : calls.group?.token) }
}

/// The call's pictures: the other person's (or the participant shown) filling it, your camera small in a corner.
@available(iOS 17.0, *)
private struct TGCallPictures: View {
    let remote: UIImage?
    let local: UIImage?
    let modern: Bool
    @Environment(\.tgTheme) private var theme

    var body: some View {
        if remote != nil || local != nil {
            ZStack(alignment: .bottomTrailing) {
                if let remote {
                    Image(uiImage: remote).resizable().scaledToFit()
                        .frame(maxWidth: .infinity, maxHeight: modern ? 420 : 260)
                        .clipShape(modern ? AnyShape(RoundedRectangle(cornerRadius: 18, style: .continuous)) : AnyShape(theme.buttonShape))
                } else {
                    Color.clear.frame(height: 120)
                }
                if let local {
                    Image(uiImage: local).resizable().scaledToFit().frame(width: modern ? 110 : 90)
                        .clipShape(modern ? AnyShape(RoundedRectangle(cornerRadius: 12, style: .continuous)) : AnyShape(theme.buttonShape))
                        .overlay {
                            if !modern { theme.buttonShape.stroke(theme.line, lineWidth: 1) }
                        }
                        .padding(8)
                }
            }
            .accessibilityHidden(true)
        }
    }
}

/// A private call (drawNativeCall): who, its state, the key's emojis, the pictures and its buttons.
@available(iOS 17.0, *)
private struct TGPrivateCallView: View {
    @ObservedObject var store: TGStore
    @ObservedObject var calls: TGCalls
    let call: TGCall
    let modern: Bool
    @Environment(\.tgTheme) private var theme

    private var name: String { calls.name(call) }

    var body: some View {
        if modern { modernBody } else { classicBody }
    }

    private func act(_ action: String, video: Bool? = nil, value: Bool? = nil) {
        Task { await calls.act(action, video: video, value: value) }
    }

    // «Clásico»: the panel of app.js's call sheet.
    private var classicBody: some View {
        ZStack(alignment: .bottom) {
            Color.black.opacity(0.45).ignoresSafeArea()
            VStack(alignment: .leading, spacing: theme.emLength(0.45)) {
                TGSheetTitle(name)
                Text(calls.status(call, group: false)).font(theme.ems(0.9)).foregroundStyle(theme.muted)
                    .padding(.horizontal, theme.emLength(0.4))
                if !call.emojis.isEmpty {
                    Text(call.emojis).font(.system(size: 30)).padding(.horizontal, theme.emLength(0.4))
                        .accessibilityLabel(call.emojis)
                }
                if call.active { TGCallPictures(remote: calls.remote, local: calls.local, modern: false) }
                TGFlow(spacing: theme.emLength(0.4)) {
                    if call.state == "incoming" {
                        TGButton(store.t("Accept"), primary: true) { act("accept") }
                        if call.video { TGButton(store.t("Answer with video")) { act("accept", video: true) } }
                        TGButton(store.t("Decline"), danger: true) { act("end") }
                    } else {
                        if call.active, call.canPip, call.video || call.remoteVideo || call.screen {
                            TGButton(store.t("Picture in Picture")) { Task { await calls.pip(group: false) } }
                        }
                        if call.active {
                            TGButton(store.t(call.muted ? "Unmute microphone" : "Mute microphone")) { act("mute", value: !call.muted) }
                        }
                        if call.active, !call.screen {
                            TGButton(store.t(call.video ? "Stop camera" : "Start camera")) { act("camera", value: !call.video) }
                        }
                        if call.active, call.canShareScreen {
                            TGButton(store.t(call.screen ? "Stop sharing screen" : "Share screen")) { act("screen", value: !call.screen) }
                        }
                        TGButton(store.t("Hang up"), danger: true) { act("end") }
                    }
                }
                .padding(.top, theme.emLength(0.3))
            }
            .padding(theme.emLength(0.6))
            .frame(maxWidth: .infinity, alignment: .leading)
            .background(theme.fill(theme.panel))
            .tgTopLine(theme.text)
            .accessibilityElement(children: .contain)
            .accessibilityLabel(store.t("Call"))
        }
    }

    // «Moderno»: a full-screen call with round buttons.
    private var modernBody: some View {
        ZStack {
            LinearGradient(colors: [theme.strong.opacity(0.35), Color.black.opacity(0.92)], startPoint: .top, endPoint: .bottom)
                .background(.black)
                .ignoresSafeArea()
            VStack(spacing: 14) {
                Spacer(minLength: 24)
                if call.active, calls.remote != nil || calls.local != nil {
                    TGCallPictures(remote: calls.remote, local: calls.local, modern: true).padding(.horizontal, 16)
                } else {
                    TGChatAvatar(store: store, chat: avatar, size: 112)
                }
                Text(name).font(.title.weight(.semibold)).foregroundStyle(.white).multilineTextAlignment(.center)
                Text(calls.status(call, group: false)).font(.body).foregroundStyle(.white.opacity(0.75))
                if !call.emojis.isEmpty { Text(call.emojis).font(.system(size: 34)).accessibilityLabel(call.emojis) }
                Spacer(minLength: 24)
                if call.state == "incoming" {
                    HStack(spacing: 44) {
                        TGRoundCallButton(symbol: "phone.down.fill", label: store.t("Decline"), tint: .red) { act("end") }
                        if call.video {
                            TGRoundCallButton(symbol: "video.fill", label: store.t("Answer with video"), tint: .green) { act("accept", video: true) }
                        }
                        TGRoundCallButton(symbol: "phone.fill", label: store.t("Accept"), tint: .green) { act("accept") }
                    }
                } else {
                    // The controls on one row and «Hang up» under them: five buttons in a row do not fit a phone.
                    if call.active {
                        HStack(alignment: .top, spacing: 10) {
                            TGRoundCallButton(symbol: call.muted ? "mic.slash.fill" : "mic.fill",
                                              label: store.t(call.muted ? "Unmute microphone" : "Mute microphone"),
                                              on: call.muted) { act("mute", value: !call.muted) }
                            if !call.screen {
                                TGRoundCallButton(symbol: call.video ? "video.fill" : "video.slash.fill",
                                                  label: store.t(call.video ? "Stop camera" : "Start camera"),
                                                  on: call.video) { act("camera", value: !call.video) }
                            }
                            if call.canShareScreen {
                                TGRoundCallButton(symbol: "rectangle.on.rectangle",
                                                  label: store.t(call.screen ? "Stop sharing screen" : "Share screen"),
                                                  on: call.screen) { act("screen", value: !call.screen) }
                            }
                            if call.canPip, call.video || call.remoteVideo || call.screen {
                                TGRoundCallButton(symbol: "pip.enter", label: store.t("Picture in Picture")) {
                                    Task { await calls.pip(group: false) }
                                }
                            }
                        }
                    }
                    TGRoundCallButton(symbol: "phone.down.fill", label: store.t("Hang up"), tint: .red) { act("end") }
                }
                Spacer().frame(height: 28)
            }
            .padding(.horizontal, 20)
        }
    }

    private var avatar: TGChat {
        store.chats.chat(call.peer) ?? TGChat(id: call.peer, name: name)
    }
}

/// A round call button of «Moderno», its name underneath.
@available(iOS 17.0, *)
private struct TGRoundCallButton: View {
    let symbol: String
    let label: String
    var tint: Color?
    var on = false
    let action: () -> Void

    var body: some View {
        Button(action: action) {
            VStack(spacing: 6) {
                Image(systemName: symbol).font(.system(size: 22, weight: .semibold))
                    .foregroundStyle(tint != nil ? .white : on ? .black : .white)
                    .frame(width: 62, height: 62)
                    .background(tint ?? (on ? .white : .white.opacity(0.18)), in: Circle())
                Text(label).font(.caption2).foregroundStyle(.white.opacity(0.85)).lineLimit(2)
                    .minimumScaleFactor(0.75).multilineTextAlignment(.center).frame(width: 76)
            }
        }
        .buttonStyle(.plain)
        .accessibilityLabel(label)
    }
}

/// A group's voice chat (drawGroupCall): its title, state, participants, the cameras and its buttons.
@available(iOS 17.0, *)
private struct TGGroupCallView: View {
    @ObservedObject var store: TGStore
    @ObservedObject var calls: TGCalls
    let group: TGCall
    let modern: Bool
    @Environment(\.tgTheme) private var theme

    private var details: TGGroupCallDetails? { calls.details }
    private var mine: TGCallPerson? { details?.people.first { $0.isSelf } }
    private var title: String {
        if let text = details?.title, !text.isEmpty { return text }
        if !group.name.isEmpty { return group.name }
        return store.t(group.conference ? "Conference call" : "Group call")
    }
    private var status: String {
        calls.status(group, group: true) + (details.map { " · " + store.t("Participants") + ": \($0.joined)" } ?? "")
    }
    private var anyVideo: Bool {
        group.video || group.remoteVideo || group.screen || (details?.people.contains { $0.video || $0.screen } ?? false)
    }

    var body: some View {
        if modern { modernBody } else { classicBody }
    }

    private func act(_ action: String, value: Bool) {
        Task { await calls.groupAct(action, value: .bool(value)) }
    }

    private var classicBody: some View {
        ZStack(alignment: .bottom) {
            Color.black.opacity(0.45).ignoresSafeArea()
            VStack(alignment: .leading, spacing: theme.emLength(0.4)) {
                TGSheetTitle(title)
                Text(status).font(theme.ems(0.9)).foregroundStyle(theme.muted).padding(.horizontal, theme.emLength(0.4))
                if details?.recording == true {
                    Text("● " + store.t("Record call")).font(theme.ems(0.9)).foregroundStyle(theme.danger)
                        .padding(.horizontal, theme.emLength(0.4))
                }
                if group.active {
                    TGCallPictures(remote: calls.remote, local: calls.local, modern: false)
                    tiles
                    TGSheetScroll(maxHeight: tgWindowHeight() * 0.3) {
                        ForEach(details?.people ?? []) { person in classicPerson(person) }
                    }
                }
                TGFlow(spacing: theme.emLength(0.4)) {
                    if group.active {
                        if group.canPip, anyVideo { TGButton(store.t("Picture in Picture")) { Task { await calls.pip(group: true) } } }
                        if !group.viewOnly {
                            TGButton(store.t(group.muted ? "Unmute microphone" : "Mute microphone"), primary: !group.muted) {
                                act("mute", value: !group.muted)
                            }
                        }
                        if !group.viewOnly, !group.screen {
                            TGButton(store.t(group.video ? "Stop camera" : "Start camera")) { act("camera", value: !group.video) }
                        }
                        if !group.viewOnly, group.canShareScreen {
                            TGButton(store.t(group.screen ? "Stop sharing screen" : "Share screen")) { act("screen", value: !group.screen) }
                        }
                        if !group.conference, !group.viewOnly, let mine {
                            TGButton(store.t(mine.raisedHand ? "Lower hand" : "Raise hand")) {
                                Task { await calls.raiseHand(!mine.raisedHand) }
                            }
                        }
                        if group.conference || group.canManage {
                            TGButton(store.t("Add members")) { Task { await calls.askInvite() } }
                        }
                        TGButton(store.t("Minimize")) { calls.minimised = true }
                        TGButton(store.t("Hang up"), danger: true) { Task { await calls.leave() } }
                        if group.canManage, !group.conference {
                            TGButton(store.t("End call for everyone")) { calls.askEndAll() }
                        }
                    } else {
                        TGButton(store.t("Cancelar"), danger: true) { Task { await calls.leave() } }
                    }
                }
                .padding(.top, theme.emLength(0.3))
            }
            .padding(theme.emLength(0.6))
            .frame(maxWidth: .infinity, alignment: .leading)
            .background(theme.fill(theme.panel))
            .tgTopLine(theme.text)
            .accessibilityElement(children: .contain)
            .accessibilityLabel(store.t("Group call"))
        }
    }

    @ViewBuilder private var tiles: some View {
        if !calls.tiles.isEmpty {
            LazyVGrid(columns: [GridItem(.adaptive(minimum: 120), spacing: 6)], spacing: 6) {
                ForEach(calls.tiles, id: \.0) { _, image in
                    Image(uiImage: image).resizable().scaledToFill().frame(height: 110).clipped()
                        .clipShape(modern ? AnyShape(RoundedRectangle(cornerRadius: 12, style: .continuous)) : AnyShape(theme.buttonShape))
                }
            }
            .accessibilityHidden(true)
        }
    }

    private func personLine(_ person: TGCallPerson) -> String {
        (person.name.isEmpty ? String(person.id) : person.name) + (person.isSelf ? " · " + store.t("You") : "")
    }

    private func marks(_ person: TGCallPerson) -> String {
        person.marks.replacingOccurrences(of: "Invited", with: store.t("Invited"))
    }

    private func classicPerson(_ person: TGCallPerson) -> some View {
        Button { calls.sheet = .person(person) } label: {
            HStack(spacing: theme.emLength(0.5)) {
                TGChatAvatar(store: store, chat: TGChat(id: person.id, name: person.name), size: 30)
                Text(personLine(person)).font(theme.ems(0.95)).foregroundStyle(theme.text).lineLimit(1)
                    .frame(maxWidth: .infinity, alignment: .leading)
                Text(marks(person)).font(theme.ems(0.85)).foregroundStyle(theme.muted)
            }
            .padding(.horizontal, theme.emLength(0.4))
            .frame(minHeight: 44)
            .contentShape(Rectangle())
        }
        .buttonStyle(TGItemPressStyle())
    }

    private var modernBody: some View {
        ZStack {
            LinearGradient(colors: [theme.strong.opacity(0.3), Color.black.opacity(0.94)], startPoint: .top, endPoint: .bottom)
                .background(.black)
                .ignoresSafeArea()
            VStack(spacing: 12) {
                HStack {
                    Button { calls.minimised = true } label: {
                        Image(systemName: "chevron.down").font(.title3.weight(.semibold)).foregroundStyle(.white)
                            .frame(width: 44, height: 44).background(.white.opacity(0.15), in: Circle())
                    }
                    .buttonStyle(.plain)
                    .accessibilityLabel(store.t("Minimize"))
                    Spacer()
                    if group.canManage, !group.conference, group.active {
                        Button(store.t("End call for everyone")) { calls.askEndAll() }
                            .font(.subheadline.weight(.semibold)).foregroundStyle(.red)
                    }
                }
                VStack(spacing: 4) {
                    Text(title).font(.title2.weight(.semibold)).foregroundStyle(.white).multilineTextAlignment(.center)
                    Text(status).font(.subheadline).foregroundStyle(.white.opacity(0.75))
                    if details?.recording == true {
                        Label(store.t("Record call"), systemImage: "record.circle").font(.footnote).foregroundStyle(.red)
                    }
                }
                if group.active {
                    TGCallPictures(remote: calls.remote, local: calls.local, modern: true)
                    tiles
                    ScrollView {
                        LazyVStack(spacing: 0) {
                            ForEach(details?.people ?? []) { person in modernPerson(person) }
                        }
                    }
                    .background(.white.opacity(0.08), in: RoundedRectangle(cornerRadius: 16, style: .continuous))
                } else {
                    Spacer()
                    ProgressView().tint(.white)
                    Spacer()
                }
                // As the private call: the controls on one row, «Hang up» under them.
                if group.active {
                    HStack(alignment: .top, spacing: 10) {
                        if !group.viewOnly {
                            TGRoundCallButton(symbol: group.muted ? "mic.slash.fill" : "mic.fill",
                                              label: store.t(group.muted ? "Unmute microphone" : "Mute microphone"),
                                              on: group.muted) { act("mute", value: !group.muted) }
                        }
                        if !group.viewOnly, !group.screen {
                            TGRoundCallButton(symbol: group.video ? "video.fill" : "video.slash.fill",
                                              label: store.t(group.video ? "Stop camera" : "Start camera"),
                                              on: group.video) { act("camera", value: !group.video) }
                        }
                        if !group.conference, !group.viewOnly, let mine {
                            TGRoundCallButton(symbol: "hand.raised.fill", label: store.t(mine.raisedHand ? "Lower hand" : "Raise hand"),
                                              on: mine.raisedHand) { Task { await calls.raiseHand(!mine.raisedHand) } }
                        }
                        Menu {
                            if !group.viewOnly, group.canShareScreen {
                                Button(store.t(group.screen ? "Stop sharing screen" : "Share screen")) { act("screen", value: !group.screen) }
                            }
                            if group.canPip, anyVideo { Button(store.t("Picture in Picture")) { Task { await calls.pip(group: true) } } }
                            if group.conference || group.canManage {
                                Button(store.t("Add members")) { Task { await calls.askInvite() } }
                            }
                            Button(store.t("Minimize")) { calls.minimised = true }
                        } label: {
                            VStack(spacing: 6) {
                                Image(systemName: "ellipsis").font(.system(size: 22, weight: .semibold)).foregroundStyle(.white)
                                    .frame(width: 62, height: 62).background(.white.opacity(0.18), in: Circle())
                                Text(store.t("More")).font(.caption2).foregroundStyle(.white.opacity(0.85)).frame(width: 76)
                            }
                        }
                    }
                }
                TGRoundCallButton(symbol: "phone.down.fill", label: store.t(group.active ? "Hang up" : "Cancelar"), tint: .red) {
                    Task { await calls.leave() }
                }
                .padding(.bottom, 16)
            }
            .padding(.horizontal, 16)
        }
    }

    private func modernPerson(_ person: TGCallPerson) -> some View {
        Button { calls.sheet = .person(person) } label: {
            HStack(spacing: 12) {
                TGChatAvatar(store: store, chat: TGChat(id: person.id, name: person.name), size: 36)
                Text(personLine(person)).font(.body).foregroundStyle(.white).lineLimit(1)
                    .frame(maxWidth: .infinity, alignment: .leading)
                if person.raisedHand { Image(systemName: "hand.raised.fill").foregroundStyle(.yellow) }
                if person.video { Image(systemName: "video.fill").foregroundStyle(.white.opacity(0.8)) }
                if person.screen { Image(systemName: "rectangle.on.rectangle").foregroundStyle(.white.opacity(0.8)) }
                if person.invitation {
                    Text(store.t("Invited")).font(.caption).foregroundStyle(.white.opacity(0.7))
                } else {
                    Image(systemName: person.muted ? "mic.slash.fill" : "mic.fill")
                        .foregroundStyle(person.muted ? .white.opacity(0.5) : .green)
                }
            }
            .padding(.horizontal, 14)
            .frame(minHeight: 52)
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .accessibilityElement(children: .combine)
    }
}

/// A minimised group call: «◉ Name» at the top in «Clásico» (#group-call-pill), a bubble to drag to either side
/// in «Moderno». Either brings the call back.
@available(iOS 17.0, *)
private struct TGCallBubble: View {
    @ObservedObject var store: TGStore
    @ObservedObject var calls: TGCalls
    let group: TGCall
    let modern: Bool
    @Environment(\.tgTheme) private var theme
    @State private var offset: CGSize = .zero
    @State private var dragged: CGSize = .zero
    @State private var right = true

    private var name: String { group.name.isEmpty ? store.t(group.conference ? "Conference call" : "Group call") : group.name }

    var body: some View {
        if modern {
            GeometryReader { space in
                let side: CGFloat = 64
                let x = right ? space.size.width - side - 12 : 12
                Button { calls.minimised = false } label: {
                    // As the list's floating button: the background's colour on the accent, readable on light accents too.
                    Image(systemName: group.muted ? "mic.slash.fill" : "waveform")
                        .font(.system(size: 24, weight: .semibold)).foregroundStyle(theme.background)
                        .frame(width: side, height: side)
                        .background(theme.controlStrong.gradient, in: Circle())
                        .shadow(color: .black.opacity(0.3), radius: 8, y: 3)
                }
                .buttonStyle(.plain)
                .accessibilityLabel(name)
                .accessibilityHint(store.t("Group call"))
                .position(x: x + side / 2 + dragged.width, y: space.size.height * 0.62 + offset.height + dragged.height)
                // 5.1: measured in the window's space (not one the bubble's own movement shifts), following the finger
                // 1:1 with no animation, and thrown to a side by the swipe's speed (where it would come to rest), then
                // settled by a spring that starts at the finger's speed, as the system's Picture in Picture.
                .gesture(DragGesture(coordinateSpace: .global)
                    .onChanged { value in
                        var still = Transaction()
                        still.disablesAnimations = true
                        withTransaction(still) { dragged = value.translation }
                    }
                    .onEnded { value in
                        let now = x + side / 2 + value.translation.width
                        let end = x + side / 2 + value.predictedEndTranslation.width
                        let toRight = end > space.size.width / 2
                        let target = toRight ? space.size.width - side / 2 - 12 : side / 2 + 12
                        let top = -space.size.height * 0.62 + 80
                        let bottom = space.size.height * 0.38 - 80
                        // Vertically it carries on a little in the swipe's direction, kept inside the safe band.
                        let glide = (value.predictedEndTranslation.height - value.translation.height) * 0.35
                        let height = min(bottom, max(top, offset.height + value.translation.height + glide))
                        let distance = target - now
                        let speed = abs(distance) > 1 ? value.velocity.width / distance : 0
                        let settle: Animation? = theme.reduceMotion ? nil
                            : .interpolatingSpring(mass: 1, stiffness: 190, damping: 27.6, initialVelocity: min(30, max(-30, speed)))
                        withAnimation(settle) {
                            right = toRight
                            offset.height = height
                            dragged = .zero
                        }
                    })
            }
        } else {
            // As app.css's #group-call-pill: centred, above the bottom edge.
            VStack {
                Spacer()
                Button { calls.minimised = false } label: {
                    TGControlFace(text: "◉ " + name, color: theme.controlStrong, bold: true)
                        .lineLimit(1)
                        .padding(.horizontal, theme.emLength(0.6))
                        .padding(.vertical, theme.emLength(0.3))
                        .background(theme.fill(theme.panel), in: theme.buttonShape)
                        .overlay(theme.buttonShape.stroke(theme.text, lineWidth: 1))
                }
                .buttonStyle(TGPressStyle())
                .padding(.horizontal, theme.emLength(1))
                .padding(.bottom, theme.emLength(4.5))
            }
        }
    }
}

// MARK: - the sheets

@available(iOS 17.0, *)
extension View {
    /// Phase 3s: the calls' sheets over any screen; [profile] opens someone's profile.
    func tgCallSheets(_ store: TGStore, modern: Bool, profile: @escaping (TGChat) -> Void) -> some View {
        modifier(TGCallSheets(store: store, calls: store.calls, modern: modern, profile: profile))
    }
}

@available(iOS 17.0, *)
private struct TGCallSheets: ViewModifier {
    @ObservedObject var store: TGStore
    @ObservedObject var calls: TGCalls
    let modern: Bool
    let profile: (TGChat) -> Void

    private func choices(_ sheet: TGCallSheet) -> TGSystemChoices? {
        switch sheet {
        case .group(let chat, let info):
            return TGSystemChoices(title: calls.groupTitle(chat, info), note: calls.groupNote(info),
                                   items: calls.groupChoices(chat, info))
        case .person(let person):
            return TGSystemChoices(title: person.name.isEmpty ? String(person.id) : person.name,
                                   items: calls.personChoices(person, profile: profile))
        case .conference(let peer, let message, let info):
            return TGSystemChoices(title: calls.conferenceTitle(info), note: calls.conferenceNote(info),
                                   items: calls.conferenceChoices(peer: peer, message: message, info))
        case .volume, .invite:
            return nil
        }
    }

    func body(content: Content) -> some View {
        content
            .tgChoiceSheet(store, item: $calls.sheet, modern: modern, onDismiss: calls.sheetGone) { sheet in
                switch sheet {
                case .group, .person, .conference:
                    if let menu = choices(sheet) {
                        TGSettingChoices(store: store, title: menu.title, note: menu.note, modern: modern,
                                         items: menu.items, then: calls.then, cancel: calls.dismiss)
                    }
                case .volume(let person):
                    TGCallVolumeSheet(store: store, calls: calls, person: person, modern: modern)
                case .invite(let people):
                    TGCallInviteSheet(store: store, calls: calls, people: people, modern: modern)
                }
            }
            .tgSettingQuestion(store, modern: modern, question: $calls.question)
    }
}

/// «Volume (%)» of someone in the call: 0 to 200.
@available(iOS 17.0, *)
private struct TGCallVolumeSheet: View {
    @ObservedObject var store: TGStore
    let calls: TGCalls
    let person: TGCallPerson
    let modern: Bool
    @State private var value: Double
    @Environment(\.tgTheme) private var theme

    init(store: TGStore, calls: TGCalls, person: TGCallPerson, modern: Bool) {
        self.store = store
        self.calls = calls
        self.person = person
        self.modern = modern
        _value = State(initialValue: Double(person.volume))
    }

    private var name: String { person.name.isEmpty ? String(person.id) : person.name }

    private func save() {
        let chosen = Int(value.rounded())
        calls.then { await calls.setVolume(person, chosen) }
    }

    var body: some View {
        if modern {
            NavigationStack {
                Form {
                    Section(store.t("Volume (%)")) {
                        HStack {
                            Slider(value: $value, in: 0...200, step: 1).tint(theme.controlStrong)
                            Text("\(Int(value))").monospacedDigit().frame(width: 44, alignment: .trailing)
                        }
                    }
                }
                .navigationTitle(name)
                .navigationBarTitleDisplayMode(.inline)
                .toolbar {
                    ToolbarItem(placement: .cancellationAction) { Button(store.t("Cancelar")) { calls.dismiss() } }
                    ToolbarItem(placement: .confirmationAction) { Button(store.t("Save")) { save() }.fontWeight(.semibold) }
                }
            }
            // 5.1: a fixed 240 points cut the slider and the buttons off at large text sizes.
            .presentationDetents([.medium, .large])
        } else {
            TGSheet(title: name) {
                Text(store.t("Volume (%)") + ": \(Int(value))").font(theme.ems(1)).foregroundStyle(theme.text)
                    .padding(.horizontal, theme.emLength(0.4))
                Slider(value: $value, in: 0...200, step: 1).tint(theme.strong).padding(.horizontal, theme.emLength(0.4))
                    .accessibilityLabel(store.t("Volume (%)"))
                TGSheetItem(store.t("Save")) { save() }
                TGSheetItem(store.t("Cancelar")) { calls.dismiss() }
            }
        }
    }
}

/// «Add members»: the contacts, searched by name or username; one tap invites them.
@available(iOS 17.0, *)
private struct TGCallInviteSheet: View {
    @ObservedObject var store: TGStore
    let calls: TGCalls
    let people: [TGCallContact]
    let modern: Bool
    @State private var query = ""
    @FocusState private var focused: Bool
    @Environment(\.tgTheme) private var theme

    private var shown: [TGCallContact] {
        let text = query.trimmingCharacters(in: .whitespaces).lowercased()
        return Array(people.filter { text.isEmpty || ($0.name + " " + $0.username).lowercased().contains(text) }.prefix(100))
    }

    var body: some View {
        if modern {
            NavigationStack {
                List(shown) { person in
                    Button { calls.then { await calls.invite(person) } } label: {
                        HStack(spacing: 12) {
                            TGChatAvatar(store: store, chat: TGChat(id: person.id, name: person.name), size: 36)
                            Text(person.name).foregroundStyle(theme.text)
                        }
                    }
                }
                .searchable(text: $query, placement: .navigationBarDrawer(displayMode: .always), prompt: store.t("Search contacts"))
                .navigationTitle(store.t("Add members"))
                .navigationBarTitleDisplayMode(.inline)
                .toolbar {
                    ToolbarItem(placement: .cancellationAction) { Button(store.t("Cancelar")) { calls.dismiss() } }
                }
            }
            .presentationDetents([.medium, .large])
        } else {
            TGSheet(title: store.t("Add members")) {
                TextField(store.t("Search contacts"), text: $query).focused($focused).tgField(focused: focused)
                    .padding(.horizontal, theme.emLength(0.4)).padding(.bottom, theme.emLength(0.4))
                TGSheetScroll(maxHeight: tgWindowHeight() * 0.45) {
                    ForEach(shown) { person in
                        TGSheetItem(person.name) { calls.then { await calls.invite(person) } }
                    }
                }
                TGSheetItem(store.t("Cancelar")) { calls.dismiss() }
            }
        }
    }
}

// MARK: - the history

@available(iOS 17.0, *)
struct TGCallsScreen: View {
    @ObservedObject var store: TGStore
    let modern: Bool

    var body: some View {
        // Another account has other calls: the history starts again.
        TGCallHistoryView(store: store, modern: modern).id(store.account ?? "")
    }
}

@available(iOS 17.0, *)
private struct TGCallHistoryView: View {
    @ObservedObject var store: TGStore
    /// 5.1: observed before, so a call's pictures (published several times a second) re-rendered the whole history;
    /// it is only read when a row is opened.
    let calls: TGCalls
    let modern: Bool
    @StateObject private var history: TGCallHistory
    @Environment(\.tgTheme) private var theme
    @Environment(\.dismiss) private var dismiss
    /// 4.0.1: a bottom tab's root has no «<».
    @Environment(\.tgTabRoot) private var tabRoot
    @Environment(\.tgNavigate) private var navigate

    init(store: TGStore, modern: Bool) {
        self.store = store
        calls = store.calls
        self.modern = modern
        _history = StateObject(wrappedValue: TGTabModels.shared(store) { TGCallHistory(store: store) })
    }

    var body: some View {
        Group {
            if modern { modernBody } else { classicBody }
        }
        .task { await history.appear() }
    }

    /// A conference opens its invitation (while you can join it); any other call opens its chat.
    private func open(_ record: TGCallRecord) {
        if record.conference, calls.groupAvailable, calls.featureOn {
            Task { await calls.openConference(peer: record.peer, message: record.message) }
        } else {
            navigate(.chat(history.chat(record)))
        }
    }

    private var tabs: [(Bool, String)] { [(false, "All"), (true, "Missed")] }

    // MARK: «Clásico»

    private var classicBody: some View {
        ZStack {
            theme.background.ignoresSafeArea()
            TGBackdrop(store: store)
            VStack(spacing: 0) {
                TGBar {
                    if !tabRoot { TGSymbolButton("<", label: store.t("Volver")) { dismiss() } }
                    TGBarTitle(store.t("Calls"))
                }
                HStack(spacing: theme.emLength(0.2)) {
                    ForEach(tabs, id: \.0) { missed, label in
                        let selected = history.missed == missed
                        Button { Task { await history.choose(missed: missed) } } label: {
                            Text(store.t(label)).font(theme.ems(1, bold: selected))
                                .foregroundStyle(selected ? theme.strong : theme.muted)
                                .padding(.horizontal, theme.emLength(0.6))
                                .padding(.vertical, theme.emLength(0.25))
                                .overlay(theme.buttonShape.stroke(selected ? theme.text : .clear, lineWidth: 1))
                                .frame(minHeight: 44)
                                .contentShape(Rectangle())
                        }
                        .buttonStyle(.plain)
                        .accessibilityAddTraits(selected ? .isSelected : [])
                    }
                    Spacer(minLength: 0)
                }
                .padding(.horizontal, theme.emLength(0.5))
                .tgSeparator(theme, style: "solid", color: theme.line)
                ScrollView {
                    LazyVStack(alignment: .leading, spacing: 0) {
                        ForEach(history.items) { record in classicRow(record) }
                        classicFooter
                    }
                    .padding(.bottom, theme.emLength(2))
                }
                .id(history.missed)
            }
        }
        .toolbar(.hidden, for: .navigationBar)
    }

    private func classicRow(_ record: TGCallRecord) -> some View {
        Button { open(record) } label: {
            HStack(spacing: theme.emLength(0.6)) {
                TGChatAvatar(store: store, chat: history.chat(record), size: 40)
                VStack(alignment: .leading, spacing: 2) {
                    HStack(alignment: .firstTextBaseline) {
                        Text(record.name).font(theme.ems(1, bold: true)).foregroundStyle(record.missed ? theme.danger : theme.strong)
                            .lineLimit(1)
                        Spacer(minLength: 0)
                        Text(history.date(record)).font(theme.ems(0.8)).foregroundStyle(theme.muted).lineLimit(1)
                    }
                    Text(history.detail(record)).font(theme.ems(0.9)).foregroundStyle(theme.secondary).lineLimit(1)
                }
            }
            .padding(.horizontal, theme.emLength(0.6))
            .padding(.vertical, theme.emLength(0.5))
            .frame(maxWidth: .infinity, alignment: .leading)
            .contentShape(Rectangle())
        }
        .buttonStyle(TGItemPressStyle())
        .tgSeparator(theme, style: "dashed", color: theme.line)
        .accessibilityElement(children: .combine)
    }

    @ViewBuilder private var classicFooter: some View {
        VStack(spacing: theme.emLength(0.5)) {
            if history.loading {
                HStack(spacing: theme.emLength(0.4)) {
                    Text(store.t("Cargando...")).font(theme.ems(0.9)).foregroundStyle(theme.muted)
                    TGSpinner(color: theme.muted)
                }
            } else if !history.status.isEmpty {
                Text(history.status).font(theme.ems(0.9)).foregroundStyle(theme.danger).multilineTextAlignment(.center)
            } else if history.tried, history.items.isEmpty {
                Text(store.t("Sin resultados.")).font(theme.ems(0.9)).foregroundStyle(theme.muted)
            }
            if history.more, !history.loading {
                TGButton(store.t("More")) { Task { await history.load(page: true) } }
            }
        }
        .frame(maxWidth: .infinity)
        .padding(.vertical, theme.emLength(0.8))
    }

    // MARK: «Moderno»

    private var modernBody: some View {
        List {
            Section {
                Picker(store.t("Calls"), selection: Binding(get: { history.missed }, set: { value in
                    Task { await history.choose(missed: value) }
                })) {
                    ForEach(tabs, id: \.0) { missed, label in Text(store.t(label)).tag(missed) }
                }
                .pickerStyle(.segmented)
                .listRowBackground(Color.clear)
                .listRowInsets(EdgeInsets())
            }
            Section {
                ForEach(history.items) { record in modernRow(record) }
            } footer: {
                modernFooter
            }
        }
        .listStyle(.insetGrouped)
        .scrollContentBackground(.hidden)
        .background(theme.background.ignoresSafeArea())
        .refreshable { await history.load() }
        .navigationTitle(store.t("Calls"))
        .navigationBarTitleDisplayMode(.inline)
        .tgBarBackground(theme)
    }

    private func modernRow(_ record: TGCallRecord) -> some View {
        Button { open(record) } label: {
            HStack(spacing: 12) {
                TGChatAvatar(store: store, chat: history.chat(record), size: 40)
                VStack(alignment: .leading, spacing: 2) {
                    // The date shares the name's line (as in «Clásico»), so the detail keeps the whole width.
                    HStack(alignment: .firstTextBaseline, spacing: 6) {
                        Text(record.name).font(theme.font(.body, bold: true))
                            .foregroundStyle(record.missed ? theme.danger : theme.strong).lineLimit(1)
                        Spacer(minLength: 0)
                        Text(history.date(record)).font(theme.font(.caption)).foregroundStyle(theme.secondary)
                            .lineLimit(1).fixedSize()
                    }
                    HStack(spacing: 4) {
                        Image(systemName: record.outgoing ? "arrow.up.right" : "arrow.down.left").font(.caption.weight(.semibold))
                        Text(history.detail(record)).lineLimit(1)
                    }
                    .font(theme.font(.footnote)).foregroundStyle(record.missed ? theme.danger : theme.secondary)
                }
                Image(systemName: record.conference ? "person.3" : record.video ? "video" : "phone")
                    .foregroundStyle(theme.controlStrong)
            }
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .listRowBackground(theme.panel)
        .accessibilityElement(children: .combine)
    }

    @ViewBuilder private var modernFooter: some View {
        VStack(spacing: 10) {
            if history.loading {
                HStack(spacing: 10) {
                    ProgressView().tint(theme.secondary)
                    Text(store.t("Cargando...")).foregroundStyle(theme.secondary)
                }
            } else if !history.status.isEmpty {
                Text(history.status).foregroundStyle(theme.danger).multilineTextAlignment(.center)
            } else if history.tried, history.items.isEmpty {
                Text(store.t("Sin resultados.")).foregroundStyle(theme.secondary)
            }
            if history.more, !history.loading {
                Button(store.t("More")) { Task { await history.load(page: true) } }.buttonStyle(.bordered).tint(theme.controlStrong)
            }
        }
        .font(theme.font(.body))
        .frame(maxWidth: .infinity)
        .padding(.vertical, 12)
    }
}

/// «📞 Join call» under a conference invitation (app.js: the comments-button style).
@available(iOS 17.0, *)
struct TGConferenceButton: View {
    @ObservedObject var store: TGStore
    let peer: Int64
    let message: TGMessage
    let modern: Bool
    var ink: Color?
    @Environment(\.tgTheme) private var theme

    var body: some View {
        Button { Task { await store.calls.openConference(peer: peer, message: message.id) } } label: {
            if modern {
                Label(store.t("Join call"), systemImage: "phone.fill").font(theme.font(.subheadline, bold: true))
                    .foregroundStyle(ink ?? theme.strong)
            } else {
                Text("📞 " + store.t("Join call")).font(theme.ems(0.9)).foregroundStyle(ink ?? theme.control)
                    .padding(.vertical, theme.emLength(0.2))
            }
        }
        .buttonStyle(.plain)
    }
}
