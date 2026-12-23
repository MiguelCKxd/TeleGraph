import SwiftUI

private struct TGWindowWideKey: EnvironmentKey { static let defaultValue = false }
extension EnvironmentValues {
    var tgWindowWide: Bool {
        get { self[TGWindowWideKey.self] }
        set { self[TGWindowWideKey.self] = newValue }
    }
}

@available(iOS 17.0, *)
struct TGWindowWorkspace: ViewModifier {
    @ObservedObject var store: TGStore
    @ObservedObject var windows: TGWindows
    let openChat: (TGChat) -> Void
    @State private var controlInset: CGFloat = 0
    @Environment(\.dynamicTypeSize) private var typeSize
    @Environment(\.layoutDirection) private var direction

    init(store: TGStore, openChat: @escaping (TGChat) -> Void) {
        self.store = store
        windows = store.windows
        self.openChat = openChat
    }

    func body(content: Content) -> some View {
        GeometryReader { geo in
            let docked = windows.wide ? windows.items.filter { $0.frame.docked } : []
            ZStack(alignment: .topLeading) {
                HStack(spacing: 0) {
                    content.frame(maxWidth: .infinity, maxHeight: .infinity)
                    if !docked.isEmpty {
                        let width = min(360, geo.size.width * 0.43)
                        ScrollView(.horizontal) {
                            HStack(spacing: 1) {
                                ForEach(docked) { chat in
                                    TGWindowPanel(model: chat, windows: windows, docked: true, bounds: geo.size, direction: direction,
                                                  openChat: openChat)
                                        .frame(width: width)
                                }
                            }.frame(maxHeight: .infinity)
                        }
                        .frame(width: min(CGFloat(docked.count) * width, geo.size.width * 0.56))
                        // Only behind the column: the line colour does not spill into the safe area.
                        .background(store.theme.line, ignoresSafeAreaEdges: [])
                    }
                }
                // 5.1: the floating windows are placed from the left in any language. In a right-to-left one this layer
                // was mirrored, so a window sat on the other side and moved against the finger; the layer is laid out
                // left to right now, and each window's content in the app's direction (TGWindowPanel).
                ZStack(alignment: .topLeading) {
                    ForEach(windows.items.filter { !windows.wide || !$0.frame.docked }) { chat in
                        TGWindowPanel(model: chat, windows: windows, docked: false, bounds: geo.size, direction: direction,
                                      openChat: openChat)
                    }
                }
                .frame(width: geo.size.width, height: geo.size.height, alignment: .topLeading)
                .environment(\.layoutDirection, .leftToRight)
            }
            // The gradient is shared across both columns. Measure the current scene
            // once, including its safe areas, instead of caching a portrait key window
            // in each equatable bubble. Only the gradient reads this environment key.
            .environment(\.tgBubbleViewport, CGSize(
                width: geo.size.width + geo.safeAreaInsets.leading + geo.safeAreaInsets.trailing,
                height: geo.size.height + geo.safeAreaInsets.top + geo.safeAreaInsets.bottom))
            .environment(\.tgWindowWide, windows.wide)
            .onChange(of: geo.size, initial: true) { _, size in windows.measure(size) }
            .onChange(of: typeSize, initial: true) { _, size in windows.measure(text: size) }
        }
        .padding(.top, controlInset)
        .background {
            if #available(iOS 26.0, *), UIDevice.current.userInterfaceIdiom == .pad, !TGMac.running {
                TGWindowControlProbe(top: $controlInset).allowsHitTesting(false)
                if controlInset > 0 { store.theme.backdrop.ignoresSafeArea() }
            }
        }
        // 5.1.1: watched apart, so a Mac window's focus does not lay the home out again.
        .tgOnScenePhase { next in if next != .active { Task { await windows.flushDrafts() } } }
        .sheet(isPresented: $windows.listing) { TGWindowList(store: store, windows: windows) }
    }
}

@available(iOS 17.0, *)
private struct TGWindowList: View {
    @ObservedObject var store: TGStore
    @ObservedObject var windows: TGWindows
    @Environment(\.dismiss) private var dismiss
    var body: some View {
        NavigationStack {
            List {
                ForEach(windows.items) { item in
                    HStack {
                        Button { windows.restore(item) } label: {
                            TGInlineLabel(store: store, text: item.chat.name, emoji: item.chat.nameEmoji,
                                          status: item.chat.emojiStatus, account: item.account)
                        }.buttonStyle(.borderless)
                        Spacer()
                        Button { Task { await windows.close(item) } } label: { Image(systemName: "xmark") }
                            .accessibilityLabel(store.t("Close chat")).buttonStyle(.borderless)
                    }
                }
                if windows.items.isEmpty { Text(store.t("Sin resultados.")) }
            }
            .navigationTitle(store.t("Windows"))
            .toolbar { ToolbarItem(placement: .cancellationAction) { Button(store.t("Close")) { dismiss() } } }
        }
        .presentationDetents([.medium, .large])
    }
}

@available(iOS 17.0, *)
private struct TGWindowPanel: View {
    @ObservedObject var model: TGWindowChat
    @ObservedObject var windows: TGWindows
    let docked: Bool
    let bounds: CGSize
    /// The app's direction, for the content (a floating window is placed in a left-to-right layer).
    let direction: LayoutDirection
    let openChat: (TGChat) -> Void
    @Environment(\.tgTheme) private var theme
    @GestureState private var move = CGSize.zero
    @GestureState private var resize = CGSize.zero
    private var frame: TGWindowFrame {
        var f = model.frame.fitted(in: bounds)
        f.x += move.width; f.y += move.height
        return f.resized(by: resize, in: bounds)
    }

    var body: some View {
        let f = frame, minimized = f.minimized && !docked
        VStack(spacing: 0) {
            HStack(spacing: 3) {
                TGInlineLabel(store: model.store, text: model.chat.name, emoji: model.chat.nameEmoji, status: model.chat.emojiStatus, account: model.account).bold().lineLimit(1).frame(maxWidth: .infinity, alignment: .leading)
                    .padding(.vertical, 8).contentShape(Rectangle())
                    .gesture(drag, including: docked ? .none : .all)
                    .onTapGesture { windows.bringForward(model) }
                if !docked {
                    control(minimized ? "arrow.up.left.and.arrow.down.right" : "minus", minimized ? "Open chat" : "Minimize") {
                        var next = model.frame; next.minimized.toggle(); windows.change(model, next)
                    }
                }
                if windows.wide {
                    control(docked ? "macwindow" : "sidebar.trailing", docked ? "Float" : "Dock to the side") {
                        var next = model.frame; next.docked = !docked; next.minimized = false; windows.change(model, next)
                    }
                }
                control("arrow.up.right", "Open chat") { openChat(model.chat) }
                control("xmark", "Close chat") { Task { await windows.close(model) } }
            }
            .padding(.horizontal, 6)
            .frame(minHeight: 40)
            .background(theme.panel)
            if !minimized {
                Divider()
                TGWindowConversation(model: model)
                if !docked {
                    HStack {
                        Spacer()
                        Image(systemName: "arrow.down.right").padding(.horizontal, 8).padding(.vertical, 3)
                            .contentShape(Rectangle()).gesture(grip).accessibilityLabel(model.store.t("Resize"))
                            .accessibilityAdjustableAction { direction in
                                let step: CGFloat = direction == .increment ? 24 : -24
                                windows.change(model, frame.resized(by: CGSize(width: step, height: step), in: bounds))
                            }
                    }.background(theme.panel)
                }
            }
        }
        .frame(width: docked ? nil : f.width, height: docked ? nil : minimized ? 44 : f.height)
        .frame(maxHeight: docked ? .infinity : nil)
        .background(theme.background, in: RoundedRectangle(cornerRadius: docked ? 0 : theme.modern ? 12 : 1))
        .overlay { RoundedRectangle(cornerRadius: docked ? 0 : theme.modern ? 12 : 1).strokeBorder(theme.line).allowsHitTesting(false) }
        .shadow(color: .black.opacity(docked ? 0 : 0.22), radius: 5)
        .foregroundStyle(theme.textStyle)
        .font(theme.modern ? theme.font(.subheadline) : theme.ems(0.9))
        .environment(\.layoutDirection, direction)
        .offset(x: docked ? 0 : f.x, y: docked ? 0 : f.y)
        .simultaneousGesture(TapGesture().onEnded { if !docked { windows.bringForward(model) } })
    }

    private func control(_ icon: String, _ key: String, action: @escaping () -> Void) -> some View {
        Button(action: action) { Image(systemName: icon).frame(minWidth: 29, minHeight: 38) }
            .buttonStyle(.plain).accessibilityLabel(model.store.t(key))
    }

    private var drag: some Gesture {
        DragGesture(coordinateSpace: .global).updating($move) { value, state, _ in state = value.translation }
            .onEnded { value in
                var next = model.frame.fitted(in: bounds)
                next.x += value.translation.width; next.y += value.translation.height
                windows.bringForward(model); windows.change(model, next.fitted(in: bounds))
            }
    }

    private var grip: some Gesture {
        DragGesture(coordinateSpace: .global).updating($resize) { value, state, _ in state = value.translation }
            .onEnded { value in
                windows.change(model, model.frame.resized(by: value.translation, in: bounds))
            }
    }
}

/// Only the visible mention, never the entire window, observes focus changes.
@available(iOS 17.0, *)
private struct TGWindowMentionReceipt: View {
    let acknowledge: @MainActor () async -> Void
    @State private var active = false

    var body: some View {
        Color.clear.allowsHitTesting(false)
            .tgOnScenePhase(initial: true) { active = $0 == .active }
            .task(id: active) {
                guard active else { return }
                do { try await Task.sleep(for: .milliseconds(320)) } catch { return }
                guard !Task.isCancelled else { return }
                await acknowledge()
            }
    }
}

@available(iOS 17.0, *)
private struct TGWindowConversation: View {
    @ObservedObject var model: TGWindowChat
    @ObservedObject private var wallpapers: TGWallpapers
    @Environment(\.tgTheme) private var baseTheme
    init(model: TGWindowChat) {
        self.model = model
        wallpapers = model.store.wallpapers
    }
    private var theme: TGTheme {
        guard model.account == store.account else { return baseTheme }
        return baseTheme.conversation(wallpapers.look.palette(model.id, dark: baseTheme.dark),
                                      source: wallpapers.look.source(model.id, dark: baseTheme.dark))
    }
    @State private var bottomVisible = true
    @State private var cloud: TGCloudEntry?
    @State private var selected: TGMessage?
    @State private var target: TGMessage?
    @State private var visibleMention: Int64?
    @State private var reading = false
    @State private var confirmMentions = false
    private var store: TGStore { model.store }

    var body: some View {
        VStack(spacing: 0) {
            if let error = model.failure {
                HStack {
                    Text(error).font(.footnote)
                    Button(store.t("Reintentar")) { Task { await model.open(read: false) } }
                }.padding(4)
            }
            if model.loading { ProgressView().accessibilityLabel(store.t("Cargando...")) }
            if let topics = model.topics, model.topic == nil {
                ScrollView {
                    LazyVStack(alignment: .leading) {
                        ForEach(topics) { topic in
                            Button { Task { await model.choose(topic) } } label: {
                                HStack {
                                    Label(topic.title, systemImage: topic.closed ? "lock" : "number")
                                    if topic.mentions > 0 {
                                        Text("@\(topic.mentions)").accessibilityLabel(store.t("Mentions") + " " + String(topic.mentions))
                                    }
                                }
                            }.disabled(model.loading)
                        }
                        if model.moreTopics != nil {
                            Button(store.t("More")) { Task { await model.allTopics(more: true) } }.disabled(model.loading)
                        }
                        if topics.isEmpty && !model.loading { Text(store.t("Sin resultados.")) }
                    }.padding()
                }
            } else {
                if let topic = model.topic {
                    HStack {
                        Button(store.t("Todos los temas")) { Task { await model.allTopics() } }.disabled(model.sending)
                        Spacer()
                        Text(topic.title).lineLimit(1)
                    }.padding(4)
                }
                ScrollViewReader { reader in
                    ScrollView {
                        LazyVStack(alignment: .leading, spacing: 5) {
                            if !model.loading && model.messages.isEmpty { Text(store.t("No hay mensajes en este chat.")) }
                            ForEach(model.messages.suffix(200)) { msg in
                                message(msg)
                            }
                            Color.clear.frame(height: 1).id("end")
                                .onAppear { bottomVisible = true }.onDisappear { bottomVisible = false }
                        }.padding(.horizontal, 6)
                    }
                    // A picture that loads after the jump to the end does not leave the last messages out of sight.
                    .defaultScrollAnchor(.bottom)
                    .task(id: model.topic?.id) { reader.scrollTo("end", anchor: .bottom) }
                    .onChange(of: model.messages.last?.id) { old, _ in
                        if old == nil || bottomVisible { reader.scrollTo("end", anchor: .bottom) }
                    }
                }
                .background { TGChatBackdropView(store: store, wallpapers: store.wallpapers, peer: model.id) }
                .tgIncomingSurface(store.wallpapers, peer: model.id)
                if model.context, let reason = model.sendBlocked {
                    TGReadOnlyBar(store: store, chats: store.chats, chat: model.chat, reason: reason, modern: theme.modern)
                } else {
                    composer
                }
            }
        }.frame(maxWidth: .infinity, maxHeight: .infinity)
        .onChange(of: model.topic?.id) { target = nil; selected = nil; visibleMention = nil; cloud = nil }
        .sheet(item: $cloud, onDismiss: { selected = target; target = nil }) { entry in
            TGCloudPanel(store: store, entry: entry, peer: model.id, topic: model.topic?.id,
                         args: entry == .calendar ? ["compact": true] : [:]) { destination in
                guard model.context, destination["peer"]?.int == model.id,
                      destination["topic_id"]?.int == model.topic?.id else { return }
                target = TGMessage(destination["message"])
                visibleMention = nil
            }.environment(\.tgTheme, theme)
        }
        .sheet(item: $selected) { msg in
            NavigationStack {
                ScrollView {
                    message(msg, outsidePage: true).padding()
                        .background {
                            if visibleMention == msg.id {
                                TGWindowMentionReceipt {
                                    guard model.context, selected?.id == msg.id else { return }
                                    _ = await model.readMention("seen", exposed: msg.id)
                                    if visibleMention == msg.id { visibleMention = nil }
                                }
                            }
                        }
                }
                .toolbar { Button(store.t("Cerrar")) { selected = nil } }
                .navigationTitle(model.topic?.title ?? model.chat.name)
                .navigationBarTitleDisplayMode(.inline)
            }.environment(\.tgTheme, theme)
        }
    }

    @ViewBuilder private var tools: some View {
        let chat = model.chat
        if model.context, chat.kind != "secret" {
            Menu {
                ForEach(TGCloudEntry.tools(for: chat).filter { $0 != .tools }) { item in
                    Button { cloud = item } label: { Label(store.t(item.title), systemImage: item.icon) }
                }
            } label: {
                Image(systemName: "plus.circle").frame(minWidth: 32, minHeight: 40)
            }
            .accessibilityLabel(store.t("Telegram tools"))
            if model.mentionCount > 0 {
                Button {
                    guard !reading else { return }
                    reading = true
                    Task {
                        defer { reading = false }
                        guard let message = await model.readMention("next") else { return }
                        visibleMention = message.canSeeMention ? message.id : nil
                        selected = message
                    }
                } label: { Text("@\(model.mentionCount)").lineLimit(1).minimumScaleFactor(0.75) }
                .contextMenu { Button(store.t("Mark all mentions as read")) { confirmMentions = true } }
                .disabled(reading || model.loading)
                .accessibilityLabel(store.t("Next mention"))
                .accessibilityValue(String(model.mentionCount))
                .accessibilityAction(named: Text(store.t("Mark all mentions as read"))) { confirmMentions = true }
                .alert(store.t("Mark all mentions as read"), isPresented: $confirmMentions) {
                    Button(store.t("Mark all mentions as read")) {
                        reading = true
                        Task { _ = await model.readMention("all"); reading = false }
                    }
                    Button(store.t("Cancelar"), role: .cancel) {}
                }
            }
        }
    }

    private func message(_ msg: TGMessage, outsidePage: Bool = false) -> some View {
        VStack(alignment: .leading, spacing: 2) {
            if !msg.service {
                HStack { Text(msg.sender).bold(); Spacer(minLength: 2); Text(msg.time).foregroundColor(theme.messageMetadata(out: msg.out)) }.font(.caption)
            }
            if msg.kind == "sticker", let id = msg.stickerID, store.inlineMedia {
                TGStickerImage(store: store, id: id, emoji: store.t("Stickers"), side: 120, api: model.api)
            } else if msg.visual && store.inlineMedia {
                // 5.1: through the app's thumbnail cache: an AsyncImage kept nothing, so each preview that scrolled back
                // into this lazy list showed the grey box and loaded again.
                TGCachedPicture(url: model.thumbnail(for: msg)) { image in
                    if let image { Image(uiImage: image).resizable().scaledToFit() } else { theme.line.opacity(0.3) }
                }
                // A fixed box: a picture that arrives after the jump to the end does not push the last messages out of sight.
                .frame(width: 160, height: 100, alignment: .leading)
            }
            let body = msg.body.isEmpty ? msg.text : msg.body
            if !store.asciiText, msg.emoji.isEmpty, body.tgSingleEmoji {
                TGReactionEmoji(store: store, value: body, font: .largeTitle, side: 48, api: model.api)
            } else if !body.isEmpty {
                TGInlineLabel(store: store, text: body, emoji: msg.emoji, account: model.account)
                    .multilineTextAlignment(.leading)
            }
            if !msg.reactions.isEmpty {
                ScrollView(.horizontal, showsIndicators: false) {
                    HStack(spacing: 4) {
                        ForEach(msg.reactions, id: \.value) { reaction in
                            TGReactionEmoji(store: store, value: reaction.value, font: .caption, side: 16, api: model.api)
                            Text(String(reaction.count)).font(.caption)
                        }
                    }
                }
            }
            // Phase 3w: «Join call» under a conference invitation, as in the chat (calls are the active account's).
            if msg.kind == "conference" && store.calls.groupAvailable && model.account == store.account {
                TGConferenceButton(store: store, peer: model.id, message: msg, modern: theme.modern)
            }
            if model.account == store.account {
                if msg.keyboard.contains(where: { $0.contains(where: \.miniAppButton) }) {
                    TGBotKeyboard(store: store, message: msg, modern: theme.modern, windowChat: model.chat)
                }
                if store.textLinks, let url = msg.link, TGMiniLinks.bot(url) != nil {
                    Button(store.t("Open app")) { store.openMiniApp(url, peer: model.id) }
                }
            }
        }
        .padding(5)
        .foregroundStyle(theme.bubbleInk(out: msg.out, boxed: theme.bubbles) ?? theme.text)
        .tgChatBubble(theme, out: msg.out, fill: theme.bubbles
                      ? (msg.out ? theme.bubbleOut ?? theme.selected : theme.bubbleIn ?? theme.panel)
                      : (msg.out ? theme.selected : theme.panel),
                      shape: RoundedRectangle(cornerRadius: theme.bubbleRadius))
        .frame(maxWidth: .infinity, alignment: msg.service ? .center : msg.out ? .trailing : .leading)
        .contextMenu {
            if !msg.service && model.canWrite {
                Button(store.t("Responder")) { model.reply(to: msg.id) }
            }
            if model.copyText(for: msg, outsidePage: outsidePage) != nil {
                Button(store.t("Copiar")) {
                    if let text = model.copyText(for: msg, outsidePage: outsidePage) { tgCopy(store, text) }
                }
            }
        }
        .accessibilityActions {
            if !msg.service && model.canWrite {
                Button(store.t("Responder")) { model.reply(to: msg.id) }
            }
        }
    }

    private var composer: some View {
        VStack(alignment: .leading, spacing: 3) {
            if model.unsupportedDraft { TGDraftNotice(store: store) }
            if model.account == store.account && model.chat.kind == "bot" {
                TGMiniAppMenu(store: store, chat: model.chat)
            }
            if let reply = model.reply {
                HStack {
                    let target = model.messages.first { $0.id == reply }
                    TGInlineLabel(store: store, text: target?.body ?? String(reply), emoji: target?.emoji ?? [],
                                  prefix: Text(store.t("Respondiendo a") + " "), account: model.account).lineLimit(1)
                    Spacer()
                    Button { model.reply(to: nil) } label: { Image(systemName: "xmark") }.accessibilityLabel(store.t("Cancelar"))
                }.font(.caption)
            }
            if !model.files.isEmpty { Text(model.files.map(\.name).joined(separator: " · ")).font(.caption).lineLimit(2) }
            if model.quality != "original", !model.files.isEmpty, model.files.allSatisfy(\.captionMedia) {
                Toggle(store.panelText("Caption above media"), isOn: $model.captionAbove)
            }
            if model.files.contains(where: \.isPhoto) {
                Picker(store.t("Photo quality"), selection: Binding(get: { model.quality }, set: model.quality)) {
                    ForEach(TGAttachment.qualities, id: \.0) { id, label in Text(store.t(label)).tag(id) }
                }
            }
            if model.context, model.canWrite {
                TGCloudComposer(store: store, chat: model.chat, text: model.text)
            }
            HStack {
                tools
                TextField(store.t("Escribe un mensaje"), text: Binding(get: { model.text }, set: model.edit), axis: .vertical)
                    .lineLimit(1...4).textFieldStyle(.roundedBorder)
                    .disabled(!model.canWrite)
                Button { Task { await model.send() } } label: { Image(systemName: "paperplane.fill").padding(4) }
                    .accessibilityLabel(store.t("Enviar")).disabled(!model.canSend)
            }
        }.padding(5)
    }
}

/// A secondary iPad scene hosts just its own chat, using a separate store permanently bound to its account.
@available(iOS 17.0, *)
struct TGSystemChatScene: View {
    @ObservedObject var store: TGStore
    @ObservedObject private var windows: TGWindows
    let peer: Int64
    let account: String
    init(store: TGStore, peer: Int64, account: String) {
        self.store = store
        windows = store.windows
        self.peer = peer
        self.account = account
    }
    var body: some View {
        Group {
            if !store.started { ProgressView() }
            else if store.locked {
                if store.theme.modern { TGModernLockView(store: store) } else { TGLockView(store: store) }
            } else if store.account == account, store.stage == .ready {
                if let chat = windows.items.first {
                    NavigationStack {
                        TGWindowConversation(model: chat).navigationTitle(chat.chat.name).navigationBarTitleDisplayMode(.inline)
                    }
                } else { ProgressView() }
            } else { Text(store.t("The active account changed.")) }
        }
        .environment(\.tgTheme, store.theme)
        .modifier(TGColorStopClock(enabled: store.theme.animateColorStops && !store.locked && store.stage == .ready))
        .environment(\.layoutDirection, store.rtl ? .rightToLeft : .leftToRight)
        .preferredColorScheme(store.theme.dark ? .dark : .light)
        .tint(store.theme.controlStrong)
        .background(store.theme.backgroundStyle)
        .modifier(TGMiniAppPresenter(store: store))
        // 5.1: this window's notices (a send that failed…) show here too; they had nowhere to appear.
        .background { TGToastHost(store: store).frame(width: 0, height: 0).accessibilityHidden(true) }
        .onAppear { store.start() }
        .onDisappear { store.stop() }
        .onChange(of: store.revision, initial: true) { _, _ in windows.openScene(peer: peer, account: account) }
        // 5.1.1: watched apart, so a Mac window's focus does not lay the home out again.
        .tgOnScenePhase { next in if next != .active { Task { await windows.flushDrafts() } } }
    }
}

/// Both the custom top bars and the compact navigation bar in the window
/// workspace may extend underneath iPad's traffic lights. Ask this scene for
/// their actual reserved height, including when a Slide Over window resizes.
@available(iOS 26.0, *)
private struct TGWindowControlProbe: UIViewRepresentable {
    @Binding var top: CGFloat

    final class Probe: UIView {
        var changed: ((CGFloat) -> Void)?
        private var last: CGFloat?

        override func didMoveToWindow() {
            super.didMoveToWindow()
            measure()
        }
        override func safeAreaInsetsDidChange() {
            super.safeAreaInsetsDidChange()
            measure()
        }
        override func layoutSubviews() {
            super.layoutSubviews()
            measure()
        }

        private func measure() {
            guard let window else { return }
            let required = window.edgeInsets(for: .safeArea(cornerAdaptation: .vertical)).top
            let extra = max(0, required - max(window.safeAreaInsets.top, convert(bounds, to: window).minY))
            guard extra != last else { return }
            last = extra
            Task { @MainActor [weak self] in
                guard let self, self.window != nil, last == extra else { return }
                changed?(extra)
            }
        }
    }

    func makeUIView(context: Context) -> Probe {
        let view = Probe()
        view.isUserInteractionEnabled = false
        view.changed = { top = $0 }
        return view
    }

    func updateUIView(_ uiView: Probe, context: Context) {}
}
