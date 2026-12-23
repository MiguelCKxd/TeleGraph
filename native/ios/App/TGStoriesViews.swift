// 4.0 phase 3q: «Historias» drawn in both designs (stories.js storiesView and storyViewer). The list: TeleGraph's
// bar, «[ Publish story ]» and dashed rows in «Clásico»; the system's list with photos in rings, a context menu
// and a swipe in «Moderno». The viewer covers the screen in both: progress bars, a tap on the left or right
// for the previous or next story, holding it pauses, a swipe to the side turns a cube to the next person and
// a swipe down closes it. The model is TGStories.swift; as native/android/App/TGStoriesViews.kt.
import AVFoundation
import ImageIO
import PhotosUI
import SwiftUI

/// Keep the author fixed while the story dismisses. Opening a profile must
/// never briefly visit its conversation or mark that chat as read.
@available(iOS 17.0, *)
struct TGStoryDestination {
    let chat: TGChat
    let profile: Bool
    let revision: Int

    @MainActor func valid(_ stories: TGStories) -> Bool {
        let store = stories.store
        return !store.locked && store.revision == revision && store.account == stories.account && !stories.viewing
    }

    var route: TGRoute { profile ? .profile(chat) : .chat(chat) }
}

@available(iOS 17.0, *)
struct TGStoryLiveBadge: View {
    let title: String
    var compact = false

    var body: some View {
        Group {
            if compact {
                Circle().fill(.red).frame(width: 8, height: 8).overlay(Circle().stroke(.white, lineWidth: 1))
            } else {
                Text(title).font(.system(size: 10, weight: .bold)).foregroundStyle(.white)
                    .lineLimit(1).minimumScaleFactor(0.65)
                    .padding(.horizontal, 4).padding(.vertical, 1)
                    .background(Color.red, in: Capsule())
            }
        }
        .accessibilityLabel(title)
        .allowsHitTesting(false)
    }
}

@available(iOS 17.0, *)
struct TGStoriesScreen: View {
    @ObservedObject var store: TGStore
    let modern: Bool
    @StateObject private var stories: TGStories
    @State private var destination: TGStoryDestination?
    @Environment(\.tgTheme) private var theme
    @Environment(\.dismiss) private var dismiss
    /// 4.0.1: a bottom tab's root has no «<».
    @Environment(\.tgTabRoot) private var tabRoot
    @Environment(\.tgNavigate) private var navigate

    init(store: TGStore, modern: Bool) {
        self.store = store
        self.modern = modern
        _stories = StateObject(wrappedValue: TGTabModels.shared(store) { TGStories(store: store) })
    }

    var body: some View {
        Group {
            if modern { modernBody } else { classicBody }
        }
        .task { await stories.refresh() }
        .tgStorySheets(store, stories, modern: modern, inViewer: false)
        .tgStoryCreation(store, stories, presented: $stories.picking)
        .fullScreenCover(isPresented: $stories.viewing, onDismiss: {
            defer { destination = nil }
            if let target = destination, target.valid(stories) { navigate(target.route) }
        }) {
            TGStoryViewer(store: store, stories: stories, modern: modern) { destination = $0 }
            .environment(\.tgTheme, theme)
        }
        .onChange(of: store.account) { stories.close() }
        .onChange(of: store.locked) { _, locked in if locked { stories.close() } }
    }

    /// Opens the viewer at someone's stories without the system's slide: it fades in by itself.
    private func open(_ peer: Int64) {
        guard let index = stories.groups?.firstIndex(where: { $0.peer == peer }) else { return }
        var transaction = Transaction()
        transaction.disablesAnimations = true
        withTransaction(transaction) { stories.open(index) }
    }

    private var title: String { store.t(stories.hidden ? "Hidden stories" : "Stories") }

    // MARK: «Clásico»

    private var classicBody: some View {
        ZStack {
            theme.backdrop.ignoresSafeArea()
            TGBackdrop(store: store)
            VStack(spacing: 0) {
                TGBar {
                    if !tabRoot { TGSymbolButton("<", label: store.t("Volver")) { dismiss() } }
                    TGBarTitle(title)
                    TGSymbolButton("↻", label: store.t("Actualizar")) { Task { await stories.refresh() } }
                }
                TGFlow(spacing: theme.emLength(0.4)) {
                    TGCloudLink(store: store, entry: .stories, compact: true)
                    if stories.uploading { TGSpinner(color: theme.strong) }
                    TGButton(store.t("Publish story"), primary: true) { stories.picking = true }.disabled(stories.uploading)
                    TGButton(store.t(stories.hidden ? "Stories" : "Hidden stories")) { Task { await stories.refresh(hidden: !stories.hidden) } }
                        .accessibilityAddTraits(stories.hidden ? .isSelected : [])
                }
                .frame(maxWidth: .infinity, alignment: .leading)
                .padding(.horizontal, theme.emLength(0.6))
                .padding(.vertical, theme.emLength(0.4))
                .tgSeparator(theme, style: "dashed", color: theme.line)
                ScrollView {
                    LazyVStack(alignment: .leading, spacing: 0) {
                        if let problem = stories.problem {
                            TGEmpty(text: problem)
                            TGButton(store.t("Reintentar")) { Task { await stories.refresh() } }.frame(maxWidth: .infinity)
                        } else if let groups = stories.groups {
                            if groups.isEmpty {
                                TGEmpty(text: store.t(stories.hidden ? "No hidden stories." : "No active stories."))
                            }
                            ForEach(stories.sections) { section in
                                if let heading = stories.heading(section.key) {
                                    Text(heading).font(theme.ems(0.85, bold: true)).foregroundStyle(theme.muted)
                                        .padding(.horizontal, theme.emLength(0.8)).padding(.top, theme.emLength(0.7))
                                        .padding(.bottom, theme.emLength(0.2))
                                        .accessibilityAddTraits(.isHeader)
                                }
                                // The groups themselves, not their places: a list asked for again may put another one there.
                                ForEach(section.items.map { groups[$0] }) { group in classicRow(group) }
                            }
                        } else {
                            TGEmpty(text: store.t("Cargando..."), busy: true).frame(minHeight: 120)
                        }
                    }
                    .padding(.bottom, theme.emLength(2))
                }
            }
        }
        .toolbar(.hidden, for: .navigationBar)
    }

    private func classicRow(_ group: TGStoryGroup) -> some View {
        HStack(spacing: theme.emLength(0.4)) {
            Button { open(group.peer) } label: {
                HStack(spacing: theme.emLength(0.6)) {
                    TGStoryRing(unread: group.unread, color: theme.strong, line: theme.line) {
                        TGChatAvatar(store: store, chat: stories.avatar(group), size: theme.emLength(2.4))
                    }
                    .overlay(alignment: .bottom) {
                        if group.live { TGStoryLiveBadge(title: store.t("Live")) }
                    }
                    VStack(alignment: .leading, spacing: theme.emLength(0.1)) {
                        HStack(spacing: theme.emLength(0.3)) {
                            Text(stories.name(group)).font(theme.ems(1, bold: group.unread))
                                .foregroundStyle(group.unread ? theme.strong : theme.text).lineLimit(1)
                            if let reacted = group.reacted {
                                TGReactionEmoji(store: store, value: reacted, font: theme.ems(1), side: theme.emLength(1.1))
                            }
                        }
                        Text(stories.subtitle(group)).font(theme.ems(0.82)).foregroundStyle(theme.muted).lineLimit(1)
                    }
                    .frame(maxWidth: .infinity, alignment: .leading)
                }
                .contentShape(Rectangle())
            }
            .buttonStyle(TGItemPressStyle())
            .accessibilityElement(children: .ignore)
            .accessibilityLabel(stories.name(group) + ", " + stories.subtitle(group))
            .accessibilityValue(group.live ? store.t("Live") : "")
            .accessibilityAddTraits(.isButton)
            if !group.own {
                TGSymbolButton("⋯", label: store.t("More")) { stories.sheet = .groupMenu(group.peer) }
            }
        }
        .padding(.horizontal, theme.emLength(0.8))
        .padding(.vertical, theme.emLength(0.45))
        .tgSeparator(theme, style: "dashed", color: theme.line)
    }

    // MARK: «Moderno»

    private var modernBody: some View {
        Group {
            if let problem = stories.problem {
                VStack(spacing: 14) {
                    Text(problem).font(theme.font(.body)).foregroundStyle(theme.secondaryStyle).multilineTextAlignment(.center)
                    Button(store.t("Reintentar")) { Task { await stories.refresh() } }.buttonStyle(.bordered).tint(theme.controlStrong)
                }
                .padding(24)
                .frame(maxWidth: .infinity, maxHeight: .infinity)
            } else if let groups = stories.groups {
                List {
                    TGCloudLink(store: store, entry: .stories).listRowBackground(theme.panel)
                    if groups.isEmpty {
                        Text(store.t(stories.hidden ? "No hidden stories." : "No active stories."))
                            .font(theme.font(.body)).foregroundStyle(theme.secondaryStyle).listRowBackground(theme.panel)
                    }
                    ForEach(stories.sections) { section in
                        Section {
                            ForEach(section.items.map { groups[$0] }) { group in modernRow(group) }
                        } header: {
                            if let heading = stories.heading(section.key) {
                                Text(heading).font(theme.font(.footnote)).foregroundStyle(theme.secondaryStyle).textCase(nil)
                            }
                        }
                    }
                }
                .listStyle(.insetGrouped)
                .scrollContentBackground(.hidden)
                .refreshable { await stories.refresh() }
            } else {
                HStack(spacing: 10) {
                    ProgressView().tint(theme.secondary)
                    Text(store.t("Cargando...")).font(theme.font(.body)).foregroundStyle(theme.secondaryStyle)
                }
                .frame(maxWidth: .infinity, maxHeight: .infinity)
            }
        }
        .background(theme.backdrop.ignoresSafeArea())
        .navigationTitle(title)
        .navigationBarTitleDisplayMode(.inline)
        .tgBarBackground(theme)
        .toolbar {
            ToolbarItem(placement: .topBarTrailing) {
                Button { Task { await stories.refresh(hidden: !stories.hidden) } } label: {
                    Image(systemName: stories.hidden ? "eye" : "eye.slash")
                        .accessibilityLabel(store.t(stories.hidden ? "Stories" : "Hidden stories"))
                }
            }
            ToolbarItem(placement: .topBarTrailing) {
                if stories.uploading {
                    ProgressView().tint(theme.controlStrong)
                } else {
                    Button { stories.picking = true } label: {
                        Image(systemName: "plus.circle").accessibilityLabel(store.t("Publish story"))
                    }
                }
            }
        }
    }

    private func modernRow(_ group: TGStoryGroup) -> some View {
        Button { open(group.peer) } label: {
            HStack(spacing: 12) {
                TGStoryRing(unread: group.unread, color: theme.controlStrong, line: theme.muted.opacity(0.5), modern: true) {
                    TGModernChatAvatar(store: store, chat: stories.avatar(group), size: 48)
                }
                .overlay(alignment: .bottom) {
                    if group.live { TGStoryLiveBadge(title: store.t("Live")) }
                }
                VStack(alignment: .leading, spacing: 2) {
                    HStack(spacing: 4) {
                        Text(stories.name(group)).font(theme.font(.body, bold: true)).foregroundStyle(theme.textStyle).lineLimit(1)
                        if let reacted = group.reacted {
                            TGReactionEmoji(store: store, value: reacted, font: theme.font(.footnote), side: 16)
                        }
                    }
                    Text(stories.subtitle(group)).font(theme.font(.footnote)).foregroundStyle(theme.secondaryStyle).lineLimit(1)
                }
                .frame(maxWidth: .infinity, alignment: .leading)
            }
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .listRowBackground(theme.panel)
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(stories.name(group) + ", " + stories.subtitle(group))
        .accessibilityValue(group.live ? store.t("Live") : "")
        .accessibilityAddTraits(.isButton)
        .contextMenu {
            if !group.own {
                Button { navigate(.chat(stories.chat(group))) } label: { Label(store.t("Open chat"), systemImage: "bubble.left") }
                Button { stories.toggleHidden(group.peer) } label: {
                    Label(store.t(group.hidden ? "Show stories" : "Hide stories"), systemImage: group.hidden ? "eye" : "eye.slash")
                }
            }
        }
        .swipeActions(edge: .trailing) {
            if !group.own {
                Button { stories.toggleHidden(group.peer) } label: {
                    Label(store.t(group.hidden ? "Show stories" : "Hide stories"), systemImage: group.hidden ? "eye" : "eye.slash")
                }
                .tint(theme.controlStrong)
            }
        }
    }
}

/// A photo in a ring: the accent colour while there is something new, a faint line once all were seen.
@available(iOS 17.0, *)
struct TGStoryRing<Content: View>: View {
    let unread: Bool
    let color: Color
    let line: Color
    var modern = false
    @ViewBuilder let content: () -> Content

    var body: some View {
        content()
            .padding(3)
            .overlay {
                if modern && unread {
                    Circle().stroke(AngularGradient(colors: [color, color.opacity(0.55), color], center: .center), lineWidth: 2.5)
                } else {
                    Circle().stroke(unread ? color : line, lineWidth: unread ? 2 : 1)
                }
            }
    }
}

// MARK: the sheets

@available(iOS 17.0, *)
extension View {
    /// The sheets and questions of the stories: over the list, or over the viewer while it is up.
    func tgStorySheets(_ store: TGStore, _ stories: TGStories, modern: Bool, inViewer: Bool,
                       openChat: ((TGChat) -> Void)? = nil) -> some View {
        modifier(TGStorySheetsModifier(store: store, stories: stories, modern: modern, inViewer: inViewer, openChat: openChat))
    }
}

@available(iOS 17.0, *)
@MainActor
private extension TGStorySheet {
    func reportChoices(_ store: TGStore, _ stories: TGStories) -> TGSystemChoices? {
        guard case let .reportReasons(peer, id, title, reasons) = self else { return nil }
        return TGSystemChoices(title: title.isEmpty ? store.t("Report") : title, items: reasons.map { reason in
            TGSettingItem(text: reason.text) { _ = await stories.report(peer: peer, id: id, option: reason.option) }
        })
    }
}

@available(iOS 17.0, *)
private struct TGStorySheetsModifier: ViewModifier {
    @ObservedObject var store: TGStore
    @ObservedObject var stories: TGStories
    let modern: Bool
    let inViewer: Bool
    let openChat: ((TGChat) -> Void)?
    @Environment(\.tgNavigate) private var navigate
    @State private var next: (() -> Void)?

    func body(content: Content) -> some View {
        content
            .tgChoiceSheet(store, item: Binding(get: { stories.viewing == inViewer ? stories.sheet : nil },
                                                set: { stories.sheet = $0 }), modern: modern, onDismiss: {
                let work = next
                next = nil
                work?()
            }) { sheet in
                TGStorySheetView(store: store, stories: stories, sheet: sheet, modern: modern, openChat: openChat ?? { navigate(.chat($0)) }) { work in
                    next = work
                    stories.sheet = nil
                }
            }
            .tgSettingQuestion(store, modern: modern,
                               question: Binding(get: { stories.viewing == inViewer ? stories.question : nil }, set: { stories.question = $0 }))
    }
}

@available(iOS 17.0, *)
private struct TGStorySheetView: View {
    @ObservedObject var store: TGStore
    @ObservedObject var stories: TGStories
    let sheet: TGStorySheet
    let modern: Bool
    let openChat: (TGChat) -> Void
    /// Closes the sheet, then runs `work`.
    let then: (@escaping () -> Void) -> Void
    @Environment(\.tgTheme) private var theme
    @State private var written = ""

    private func close() { then {} }

    private func go(_ work: @escaping @MainActor () async -> Void) -> () -> Void {
        { then { Task { await work() } } }
    }

    var body: some View {
        switch sheet {
        case .groupMenu(let peer):
            if let group = stories.group(peer) {
                choices(group.name, [
                    (store.t("Open chat"), false, { then { openChat(stories.chat(group)) } }),
                    (store.t(group.hidden ? "Show stories" : "Hide stories"), false, { then { stories.toggleHidden(peer) } }),
                ])
            }
        case .editStory(let id):
            TGCloudPanel(store: store, entry: .story_editor, peer: 0, topic: nil,
                         args: ["story_id": .number(Double(id))],
                         completed: { _ in Task { await stories.refresh() } }) { _ in }
        case .storyMenu:
            if let group = stories.currentGroup, let story = stories.currentStory {
                // 5.1: «Open chat» from this menu opens it (it only closed the viewer).
                choices(stories.name(group), tgStoryActions(store, stories, group, story, openChat: openChat).map { action in
                    (action.title, action.danger, { then { action.run() } })
                })
            }
        case .seers(let views, let reactions, let forwards, let rows):
            seers(stories.seersLine(views: views, reactions: reactions, forwards: forwards), rows)
        case .reportReasons:
            if let menu = sheet.reportChoices(store, stories) {
                choices(menu.title, menu.items.map { ($0.text, $0.danger, go($0.work)) })
            }
        case .reportComment(let peer, let id, let option, let optional):
            TGComposeForm(store: store, title: store.t("Report"), action: store.t("Send"), modern: modern,
                          ready: optional || !written.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty,
                          submit: { await stories.report(peer: peer, id: id, option: option,
                                                         message: written.trimmingCharacters(in: .whitespacesAndNewlines)) },
                          close: close) {
                TGComposeField(label: store.t("Add a comment for Telegram") + (optional ? "" : " *"), text: $written, modern: modern,
                               lines: 3...6)
            }
        }
    }

    // MARK: a list to choose from

    @ViewBuilder
    private func choices(_ title: String, _ items: [(String, Bool, () -> Void)]) -> some View {
        if modern {
            NavigationStack {
                List {
                    ForEach(Array(items.enumerated()), id: \.offset) { _, item in
                        Button(item.0, action: item.2).foregroundStyle(item.1 ? theme.danger : theme.text)
                    }
                    .listRowBackground(Rectangle().fill(theme.fill(theme.panel)))
                }
                .scrollContentBackground(.hidden)
                .background(theme.fill(theme.background))
                .navigationTitle(title)
                .navigationBarTitleDisplayMode(.inline)
                .toolbar {
                    ToolbarItem(placement: .cancellationAction) {
                        Button(store.t("Cancelar"), action: close).foregroundStyle(theme.controlStrongStyle)
                    }
                }
            }
            .presentationDetents([.medium, .large])
            .presentationDragIndicator(.visible)
            .presentationBackground(theme.translucent ? AnyShapeStyle(.regularMaterial) : AnyShapeStyle(theme.background))
            .presentationCornerRadius(theme.modernSheetRadius)
        } else {
            TGSheet(title: title) {
                TGSheetScroll(maxHeight: tgWindowHeight() * 0.55) {
                    ForEach(Array(items.enumerated()), id: \.offset) { _, item in TGSheetItem(item.0, danger: item.1, action: item.2) }
                }
                TGSheetItem(store.t("Cancelar"), action: close)
            }
        }
    }

    // MARK: «Viewers»

    @ViewBuilder
    private func seers(_ line: String, _ rows: [TGStorySeer]) -> some View {
        if modern {
            NavigationStack {
                List {
                    Section {
                        if rows.isEmpty {
                            Text(store.t("Nobody has seen this story yet.")).foregroundStyle(theme.secondaryStyle)
                        }
                        ForEach(rows) { row in
                            HStack(spacing: 12) {
                                TGModernChatAvatar(store: store, chat: seer(row), size: 36)
                                VStack(alignment: .leading, spacing: 2) {
                                    Text(row.name).font(theme.font(.body)).foregroundStyle(theme.textStyle)
                                    Text(stories.ago(row.date)).font(theme.font(.footnote)).foregroundStyle(theme.secondaryStyle)
                                }
                                .frame(maxWidth: .infinity, alignment: .leading)
                                if let reaction = row.reaction {
                                    TGReactionEmoji(store: store, value: reaction, font: theme.font(.body), side: 20)
                                }
                            }
                            .accessibilityElement(children: .combine)
                        }
                    } header: {
                        Text(line).font(theme.font(.footnote)).foregroundStyle(theme.secondaryStyle).textCase(nil)
                    }
                    .listRowBackground(Rectangle().fill(theme.fill(theme.panel)))
                }
                .scrollContentBackground(.hidden)
                .background(theme.fill(theme.background))
                .navigationTitle(store.t("Viewers"))
                .navigationBarTitleDisplayMode(.inline)
                .toolbar {
                    ToolbarItem(placement: .confirmationAction) {
                        Button(store.t("Cerrar"), action: close).foregroundStyle(theme.controlStrongStyle)
                    }
                }
            }
            .presentationDetents([.medium, .large])
            .presentationDragIndicator(.visible)
            .presentationBackground(theme.translucent ? AnyShapeStyle(.regularMaterial) : AnyShapeStyle(theme.background))
            .presentationCornerRadius(theme.modernSheetRadius)
        } else {
            TGSheet(title: store.t("Viewers")) {
                Text(line).font(theme.ems(0.85)).foregroundStyle(theme.muted)
                    .padding(.horizontal, theme.emLength(0.4)).padding(.bottom, theme.emLength(0.4))
                TGSheetScroll(maxHeight: tgWindowHeight() * 0.5) {
                    if rows.isEmpty {
                        TGEmpty(text: store.t("Nobody has seen this story yet."))
                    }
                    ForEach(rows) { row in
                        HStack(spacing: theme.emLength(0.5)) {
                            TGChatAvatar(store: store, chat: seer(row), size: theme.emLength(2))
                            VStack(alignment: .leading, spacing: 0) {
                                Text(row.name).font(theme.ems(1)).foregroundStyle(theme.textStyle).lineLimit(1)
                                Text(stories.ago(row.date)).font(theme.ems(0.82)).foregroundStyle(theme.muted)
                            }
                            .frame(maxWidth: .infinity, alignment: .leading)
                            if let reaction = row.reaction {
                                TGReactionEmoji(store: store, value: reaction, font: theme.ems(1), side: theme.emLength(1.1))
                            }
                        }
                        .padding(.horizontal, theme.emLength(0.6)).padding(.vertical, theme.emLength(0.3))
                        .tgSeparator(theme, style: "dashed", color: theme.line)
                        .accessibilityElement(children: .combine)
                    }
                }
                TGSheetItem(store.t("Cerrar"), action: close)
            }
        }
    }

    private func seer(_ row: TGStorySeer) -> TGChat {
        if let known = store.chats.chat(row.id) { return known }
        var chat = TGChat(id: row.id, name: row.name)
        chat.photo = ""
        return chat
    }
}

/// One action of a story's «⋯» (stories.js storyActions).
@available(iOS 17.0, *)
struct TGStoryAction {
    let title: String
    var danger = false
    let run: () -> Void
}

/// What a story allows: share, its link; on yours, who saw it, keeping it on your profile and deleting it; on
/// someone else's, their chat, hiding their stories and reporting it.
@available(iOS 17.0, *)
@MainActor func tgStoryActions(_ store: TGStore, _ stories: TGStories, _ group: TGStoryGroup, _ story: TGStory,
                               openChat: ((TGChat) -> Void)? = nil) -> [TGStoryAction] {
    var actions: [TGStoryAction] = []
    if !story.noforwards { actions.append(TGStoryAction(title: store.t("Share")) { stories.share() }) }
    if stories.canCopyLink(group) { actions.append(TGStoryAction(title: store.t("Copy link")) { Task { await stories.copyLink() } }) }
    if group.own {
        actions.append(TGStoryAction(title: store.panelText("Edit story")) { stories.sheet = .editStory(story.id) })
        actions.append(TGStoryAction(title: store.t("Viewers")) { Task { await stories.showSeers() } })
        actions.append(TGStoryAction(title: store.t(story.pinned ? "Remove from profile" : "Keep on profile")) {
            Task { await stories.togglePinned() }
        })
        actions.append(TGStoryAction(title: store.t("Delete story"), danger: true) { stories.askDelete() })
    } else {
        actions.append(TGStoryAction(title: store.t("Open chat")) {
            stories.finish()
            openChat?(stories.chat(group))
        })
        actions.append(TGStoryAction(title: store.t(group.hidden ? "Show stories" : "Hide stories")) {
            // As the web: the viewer closes, then the question comes over the list.
            stories.finish()
            Task {
                try? await Task.sleep(nanoseconds: 350_000_000)
                stories.toggleHidden(group.peer)
            }
        })
        actions.append(TGStoryAction(title: store.t("Report"), danger: true) {
            Task { _ = await stories.report(peer: group.peer, id: story.id) }
        })
    }
    return actions
}

// MARK: the viewer

/// The stories over everything: one person's at a time, the next person's coming round as a cube's face.
/// 5.0: how far the story showing has gone (0…1), read only by its bar.
@available(iOS 17.0, *)
@Observable @MainActor final class TGStoryClock {
    var progress: Double = 0
}

/// One story's bar: full or empty (`fixed`), or following the clock while it is the one showing.
@available(iOS 17.0, *)
private struct TGStoryBar: View {
    let clock: TGStoryClock
    let fixed: Double?

    var body: some View {
        GeometryReader { box in
            let fill = fixed ?? clock.progress
            ZStack(alignment: .leading) {
                Capsule().fill(.white.opacity(0.35))
                Capsule().fill(.white).frame(width: box.size.width * fill)
            }
        }
    }
}

@available(iOS 17.0, *)
struct TGStoryViewer: View {
    @ObservedObject var store: TGStore
    @ObservedObject var stories: TGStories
    let modern: Bool
    let openAuthor: (TGStoryDestination) -> Void
    private func openChat(_ chat: TGChat) {
        openAuthor(.init(chat: chat, profile: false, revision: store.revision))
    }
    @Environment(\.tgTheme) private var theme
    /// «❚❚» or the reply field paused it; holding a finger pauses it too.
    @State private var paused = false
    @State private var holding = false
    /// 5.0: the photo's clock and the video's time move 20 times a second; only the bars read them (`TGStoryBar`),
    /// so the rest of the viewer (both faces of the cube) no longer redraws with every step.
    @State private var clock = TGStoryClock()
    @State private var readyKey: String?
    private var ready: Bool { readyKey == key && !key.isEmpty }
    @State private var shown = false
    @State private var drag: CGSize = .zero
    @State private var holdTask: Task<Void, Never>?
    @GestureState private var touching = false
    @Environment(\.scenePhase) private var phase
    @State private var menu = false
    @State private var reply = ""
    /// 5.1: a reply on its way: a second tap (or Return then Send) does not send it twice.
    @State private var replying = false
    @FocusState private var typing: Bool
    /// 5.1: what a finger moving on the story is doing: nothing yet, turning to another person, or pulling it down.
    private enum Axis { case none, side, down }
    @State private var axis = Axis.none
    /// 5.1: the cube follows the finger: how far it has been pulled sideways (points, negative towards the next
    /// person), the neighbour shown on the incoming face (+1 next, −1 previous, 0 none) and the page's width.
    @State private var swipe: CGFloat = 0
    @State private var peek = 0
    @State private var pageWidth: CGFloat = 390
    /// The turn already made by the finger, the cube carries on from it instead of starting again from 0.
    @State private var carried: Double?
    @State private var leaving = false
    /// 5.1: with VoiceOver a photo does not move on every few seconds while it is being read; Next and Previous do.
    @Environment(\.accessibilityVoiceOverEnabled) private var voiceOver

    private var visible: Bool {
        phase == .active && shown && !leaving && stories.viewing && !store.locked && store.account == stories.account
    }

    private var stopped: Bool {
        !visible || paused || holding || typing || menu || axis != .none || stories.sheet != nil || stories.question != nil
    }

    /// The story showing, as «peer/id»: what restarts the bars and the photo's clock.
    private var key: String {
        guard let group = stories.currentGroup, let story = stories.currentStory else { return "" }
        return "\(group.peer)/\(story.id)"
    }

    /// How far a drag down has gone, 0…1.
    private var pull: CGFloat { min(1, max(0, drag.height) / 400) }

    /// How far the cube has turned from the person it leaves (`stories.leaving`) to the one showing.
    @State private var turn: Double = 0

    /// One face of the cube: the person showing, and while it turns the person it leaves, at the story they were at;
    /// while a finger turns it, the person coming. `turn`: −1 (gone round to the left) … 0 (facing) … 1 (still to
    /// come from the right).
    private struct Face: Identifiable {
        let group: TGStoryGroup
        let story: Int
        let active: Bool
        let turn: Double
        var id: Int64 { group.peer }
    }

    /// The person a swipe to the side would show (as `TGStories.moveGroup`), at the story it would open.
    private func neighbour(_ step: Int) -> (TGStoryGroup, Int)? {
        guard step != 0, let groups = stories.groups else { return nil }
        let index = stories.position.group + step
        guard groups.indices.contains(index), !groups[index].stories.isEmpty else { return nil }
        return (groups[index], step > 0 ? groups[index].start : 0)
    }

    private var faces: [Face] {
        guard let groups = stories.groups, let current = stories.currentGroup else { return [] }
        if let leaving = stories.leaving, leaving.peer != current.peer,
           let group = groups.first(where: { $0.peer == leaving.peer }), group.stories.indices.contains(leaving.story) {
            let side: Double = leaving.forward ? 1 : -1
            return [Face(group: group, story: leaving.story, active: false, turn: -side * turn),
                    Face(group: current, story: stories.position.story, active: true, turn: side * (1 - turn))]
        }
        let shift = Double(swipe / max(1, pageWidth))
        if let (group, story) = neighbour(peek) {
            return [Face(group: group, story: story, active: false, turn: shift + Double(peek)),
                    Face(group: current, story: stories.position.story, active: true, turn: shift)]
        }
        // Nobody on that side: the face gives a little, as a scroll view's edge.
        return [Face(group: current, story: stories.position.story, active: true, turn: shift * 0.25)]
    }

    var body: some View {
        ZStack {
            Color.black.opacity(shown ? 1 - pull * 0.8 : 0).ignoresSafeArea()
            // Both faces keep their place (and what they loaded) while the cube turns.
            ForEach(faces) { face in
                page(face.group, face.story, active: face.active)
                    .modifier(TGCubeFace(turn: face.turn))
                    .allowsHitTesting(face.active)
                    .accessibilityHidden(!face.active)
            }
        }
        // The app's short messages stay under the viewer: they show here, under the header.
        .overlay(alignment: .top) {
            TGStatusReader(notices: store.status) { notices in
                ZStack {
                    if let line = notices.toast {
                        Text(line).font(modern ? theme.font(.footnote) : theme.ems(0.85)).foregroundStyle(.white)
                            .multilineTextAlignment(.center)
                            .padding(.horizontal, 12).padding(.vertical, 6)
                            .background(.black.opacity(0.6), in: Capsule())
                            .padding(.top, 92).padding(.horizontal, 24)
                            .transition(.opacity)
                            .allowsHitTesting(false)
                    }
                }
                .animation(theme.reduceMotion ? nil : .easeOut(duration: 0.2), value: notices.toast)
            }
        }
        .offset(y: max(0, drag.height))
        .scaleEffect(1 - pull * 0.15)
        .opacity(shown ? 1 : 0)
        .presentationBackground(.clear)
        .statusBarHidden()
        .tgStorySheets(store, stories, modern: modern, inViewer: true, openChat: openChat)
        .onAppear { withAnimation(theme.reduceMotion ? nil : .easeOut(duration: 0.2)) { shown = true } }
        // 5.1: closing on its own (end of the stories, Share, Open chat, Hide…) fades as the viewer's own close does.
        .onChange(of: stories.closeRequest) { leave() }
        .onChange(of: touching) { _, down in if !down { cancelTouch() } }
        .onChange(of: phase) { _, state in if state != .active { cancelTouch() } }
        .onDisappear { cancelTouch() }
        .onChange(of: stories.leaving) { _, now in
            guard let now else { return }
            // 5.1: after a swipe the cube goes on from where the finger left it, in the time that is left.
            let start = carried ?? 0
            carried = nil
            turn = start
            let animation: Animation = start > 0 ? .easeOut(duration: max(0.15, 0.35 * (1 - start))) : .easeInOut(duration: 0.4)
            withAnimation(theme.reduceMotion ? nil : animation) { turn = 1 } completion: {
                guard stories.leaving?.serial == now.serial else { return }
                stories.turned(now.serial)
                turn = 0
            }
        }
        .onChange(of: key, initial: true) {
            clock.progress = 0
            if readyKey != key { readyKey = nil }
            reply = ""
        }
        .onChange(of: visible && ready ? key : nil, initial: true) { _, value in
            guard let value, value == key, let group = stories.currentGroup, let story = stories.currentStory else { return }
            stories.read(group, story)
        }
        .task(id: "\(key)|\(stopped)|\(ready)|\(voiceOver)") { await tick() }
    }

    /// A photo's clock: six seconds once it has loaded, while nothing stops it.
    private func tick() async {
        guard ready, !stopped, !voiceOver, stories.currentStory?.video == false, stories.currentStory?.live == false else { return }
        let step = 0.05
        while !Task.isCancelled {
            try? await Task.sleep(nanoseconds: UInt64(step * 1_000_000_000))
            guard !Task.isCancelled else { return }
            clock.progress = min(1, clock.progress + step / tgStoryPhotoSeconds)
            if clock.progress >= 1 { return stories.move(1) }
        }
    }

    /// Closes with the viewer fading and sliding down.
    private func leave() {
        // 5.1: once (a close asked for while the fade runs would close again whatever came up meanwhile).
        guard !leaving else { return }
        leaving = true
        typing = false
        withAnimation(theme.reduceMotion ? nil : .easeIn(duration: 0.18)) {
            shown = false
            // 5.0.1: a drag to close carries on off the screen instead of springing back first (as the viewer).
            if drag != .zero { drag = CGSize(width: 0, height: drag.height >= 0 ? 600 : -600) }
        }
        Task {
            try? await Task.sleep(nanoseconds: 200_000_000)
            var transaction = Transaction()
            transaction.disablesAnimations = true
            withTransaction(transaction) { stories.close() }
        }
    }

    /// One person's page; `active` is the one showing (the other is the face the cube turns away from).
    @ViewBuilder
    private func page(_ group: TGStoryGroup, _ index: Int, active: Bool) -> some View {
        let story = group.stories.indices.contains(index) ? group.stories[index] : nil
        ZStack {
            // 5.1: the picture keeps its size while the reply is typed; only the footer rises over the keyboard
            // (the whole story used to shrink to fit above it).
            ZStack {
                Color.black
                if let story, !story.live { media(group, story, index, active: active) }
                if active { touchArea }
                if let story, story.live {
                    VStack(spacing: 18) {
                        TGStoryLiveBadge(title: store.t("Live"))
                        if !story.caption.isEmpty {
                            Text(story.caption).foregroundStyle(.white).multilineTextAlignment(.center).lineLimit(5)
                        }
                        Button {
                            Task { await stories.watch(group, story) }
                        } label: {
                            if stories.joiningLive {
                                ProgressView()
                            } else {
                                Label(store.t("Join call"), systemImage: "play.fill")
                            }
                        }
                        .buttonStyle(.borderedProminent)
                        .disabled(!active || stories.joiningLive)
                        .accessibilityIdentifier("TG.story.watch")
                    }
                    .padding()
                }
            }
            .ignoresSafeArea(.keyboard, edges: .bottom)
            VStack(spacing: 0) {
                header(group, story, index, active: active)
                Spacer(minLength: 0)
                if let story, !story.live { footer(group, story, index) }
            }
            .opacity(holding ? 0 : 1)
            .animation(theme.reduceMotion ? nil : .easeOut(duration: 0.15), value: holding)
        }
        .accessibilityAction(named: store.t("Next")) { stories.move(1) }
        .accessibilityAction(named: store.t("Previous")) { stories.move(-1) }
    }

    private func media(_ group: TGStoryGroup, _ story: TGStory, _ index: Int, active: Bool) -> some View {
        TGStoryMedia(store: store, key: TGLargePictures.key(stories.account, group.peer, story.id),
                     address: { stories.url(group, story, view: $0) }, video: story.video,
                     active: active, stopped: stopped || !active, modern: modern,
                     ready: {
                         guard active, stories.currentGroup?.peer == group.peer, stories.currentStory?.id == story.id else { return }
                         readyKey = "\(group.peer)/\(story.id)"
                     },
                     progress: { value in if active { clock.progress = value } },
                     ended: { if active { stories.move(1) } })
            .id("\(group.peer)/\(story.id)")
            .accessibilityLabel(story.caption.isEmpty ? stories.name(group) : story.caption)
            // 5.0.1: the next photo of this person is fetched while this one shows.
            .task(id: active ? "\(group.peer)/\(story.id)" : "") {
                guard active, group.stories.indices.contains(index + 1) else { return }
                let next = group.stories[index + 1]
                guard !next.video, !next.live else { return }
                try? await Task.sleep(for: .milliseconds(300))
                guard !Task.isCancelled else { return }
                _ = await TGLargePictures.load(TGLargePictures.key(stories.account, group.peer, next.id),
                                               stories.url(group, next, view: UUID().uuidString))
                    }
    }

    /// A tap on the left third goes back, anywhere else forward; holding pauses; a swipe to the side turns the
    /// cube to another person and one down closes.
    /// 5.1: measured in the screen's space: the viewer moves with the finger, so its own space halved the pull
    /// down (and made the story tremble). The cube and the pull follow the finger as it goes, and on release the
    /// speed of the flick counts too; whatever follows carries on from where the finger left it.
    private var touchArea: some View {
        GeometryReader { box in
            Color.clear
                .contentShape(Rectangle())
                .gesture(
                    DragGesture(minimumDistance: 0, coordinateSpace: .global)
                        .updating($touching) { _, down, _ in down = true }
                        .onChanged { value in
                            if holdTask == nil {
                                holdTask = Task {
                                    try? await Task.sleep(for: .seconds(theme.presentation.gestures.hold(0.25)))
                                    if !Task.isCancelled { holding = true }
                                }
                            }
                            let moved = value.translation
                            if axis == .none, hypot(moved.width, moved.height) > theme.presentation.gestures.drag(10) {
                                if abs(moved.width) > abs(moved.height) {
                                    // Not while the cube is still turning from a tap: it would jump when it stops.
                                    if stories.leaving == nil { axis = .side }
                                } else if moved.height > 0 {
                                    axis = .down
                                }
                            }
                            switch axis {
                            case .side:
                                pageWidth = max(1, box.size.width)
                                swipe = moved.width
                                peek = moved.width < 0 ? 1 : moved.width > 0 ? -1 : peek
                            case .down:
                                drag = CGSize(width: 0, height: max(0, moved.height))
                            case .none:
                                break
                            }
                        }
                        .onEnded { value in
                            holdTask?.cancel()
                            holdTask = nil
                            let moved = value.translation
                            let flung = value.predictedEndTranslation
                            let held = holding
                            let was = axis
                            holding = false
                            axis = .none
                            switch was {
                            case .down:
                                if moved.height > theme.presentation.gestures.swipe(120) || (flung.height > theme.presentation.gestures.swipe(400) && flung.height > moved.height) { return leave() }
                                withAnimation(theme.reduceMotion ? nil : .spring(response: 0.3, dampingFraction: 1)) { drag = .zero }
                            case .side:
                                release(moved: moved.width, flung: flung.width)
                            case .none:
                                if held || abs(moved.width) > 12 || abs(moved.height) > 12 { return }
                                if typing { typing = false; return }
                                // The tapped side, from where the story is on the screen.
                                let frame = box.frame(in: .global)
                                stories.move(value.location.x - frame.minX < frame.width / 3 ? -1 : 1)
                            }
                        }
                )
        }
        .accessibilityHidden(true)
    }

    // A cancelled gesture never reaches onEnded. A completed one has
    // already released holdTask and must keep its closing/turn animation.
    private func cancelTouch() {
        guard let holdTask else { return }
        holdTask.cancel()
        self.holdTask = nil
        holding = false
        axis = .none
        swipe = 0
        peek = 0
        if !leaving { drag = .zero }
    }

    /// A sideways drag let go: on to that person when it went far or fast enough, else the cube turns back.
    private func release(moved: CGFloat, flung: CGFloat) {
        let width = max(1, pageWidth)
        let step = moved < 0 ? 1 : -1
        let far = abs(moved) > width * theme.presentation.gestures.swipe(0.3) || (abs(flung) > width * theme.presentation.gestures.swipe(0.5) && flung * moved > 0)
        guard far, moved != 0 else { return settle() }
        if neighbour(step) != nil {
            let progress = min(1, Double(abs(moved) / width))
            if !theme.reduceMotion {
                // In this very update, so the first frame of the turn is where the finger was.
                turn = progress
                carried = progress
            }
            swipe = 0
            peek = 0
            stories.moveGroup(step)
        } else if step > 0 {
            // Past the last person the viewer closes, as Telegram.
            stories.moveGroup(step)
        } else {
            settle()
        }
    }

    /// The cube turns back to the person showing; the neighbour's face goes once it is out of sight.
    private func settle() {
        withAnimation(theme.reduceMotion ? nil : .spring(response: 0.3, dampingFraction: 1)) { swipe = 0 } completion: {
            if swipe == 0 && axis == .none { peek = 0 }
        }
    }

    // MARK: the header

    @ViewBuilder
    private func header(_ group: TGStoryGroup, _ story: TGStory?, _ index: Int, active: Bool) -> some View {
        // 5.1: no larger than the largest standard text size, as the app's bars: with the accessibility sizes the
        // close button went off the screen. The theme is read inside, where the size is already limited.
        TGStandardSize { theme in
            VStack(spacing: modern ? 10 : theme.emLength(0.4)) {
                bars(group, index, active: active)
                HStack(spacing: modern ? 10 : theme.emLength(0.4)) {
                    let identity = HStack(spacing: modern ? 10 : theme.emLength(0.4)) {
                        if modern {
                            TGModernChatAvatar(store: store, chat: stories.avatar(group), size: 36)
                        } else {
                            TGChatAvatar(store: store, chat: stories.avatar(group), size: theme.emLength(2))
                        }
                        VStack(alignment: .leading, spacing: 0) {
                            Text(stories.name(group)).font(modern ? theme.font(.subheadline, bold: true) : theme.ems(0.95, bold: true))
                                .foregroundStyle(.white).lineLimit(1)
                            if let story {
                                let details = [stories.ago(story.date), story.edited ? store.t("edited") : "", story.pinned ? "📌" : ""]
                                    .filter { !$0.isEmpty }.joined(separator: " · ")
                                if !details.isEmpty {
                                    Text(details).font(modern ? theme.font(.caption) : theme.ems(0.78)).foregroundStyle(.white.opacity(0.75)).lineLimit(1)
                                }
                            }
                        }
                        .frame(maxWidth: .infinity, alignment: .leading)
                    }
                    .frame(minHeight: 44)
                    .contentShape(Rectangle())
                    .accessibilityElement(children: .combine)
                    if group.own {
                        identity
                    } else {
                        let profile = theme.presentation.storyOpenProfile
                        Button {
                            guard active, !leaving, axis == .none, !holding, !store.locked,
                                  store.account == stories.account, stories.viewing, stories.leaving == nil,
                                  stories.currentGroup?.peer == group.peer, stories.currentStory?.id == story?.id else { return }
                            openAuthor(.init(chat: stories.chat(group), profile: profile, revision: store.revision))
                            leave()
                        } label: { identity }
                        .buttonStyle(.plain)
                        .accessibilityHint(store.t(profile ? "Contact card" : "Open chat"))
                        .accessibilityIdentifier("TG.story.author")
                    }
                    if story?.live == true {
                        if modern { modernButton("xmark", store.t("Cerrar")) { leave() } }
                        else { classicButton("×", store.t("Cerrar"), look: theme) { leave() } }
                    } else if modern {
                        modernButton(paused ? "play.fill" : "pause.fill", store.t(paused ? "Play" : "Pause")) { paused.toggle() }
                        // 5.1: the menu hangs from its button (on iPad it pointed at the middle of the screen); one face only.
                        modernButton("ellipsis", store.t("More")) { menu = true }
                            .confirmationDialog(stories.currentGroup.map(stories.name) ?? "", isPresented: active ? $menu : .constant(false),
                                                titleVisibility: .visible) { menuActions }
                        modernButton("xmark", store.t("Cerrar")) { leave() }
                    } else {
                        classicButton(paused ? "▶" : "❚❚", store.t(paused ? "Play" : "Pause"), look: theme) { paused.toggle() }
                        classicButton("⋯", store.t("More"), look: theme) { stories.sheet = .storyMenu }
                        classicButton("×", store.t("Cerrar"), look: theme) { leave() }
                    }
                }
            }
            .padding(.horizontal, modern ? 12 : theme.emLength(0.6))
            .padding(.top, 8)
            .padding(.bottom, 24)
            .background(LinearGradient(colors: [.black.opacity(0.55), .clear], startPoint: .top, endPoint: .bottom).allowsHitTesting(false))
        }
    }

    /// The «⋯» menu of Moderno.
    @ViewBuilder private var menuActions: some View {
        if let group = stories.currentGroup, let story = stories.currentStory {
            ForEach(Array(tgStoryActions(store, stories, group, story, openChat: openChat).enumerated()), id: \.offset) { _, action in
                // Once the dialog has gone: what it starts may raise a sheet or a question.
                Button(action.title, role: action.danger ? .destructive : nil) {
                    Task {
                        try? await Task.sleep(nanoseconds: 300_000_000)
                        action.run()
                    }
                }
            }
        }
        Button(store.t("Cancelar"), role: .cancel) {}
    }

    /// One bar for each story of this person: the ones seen full, the one showing filling up.
    private func bars(_ group: TGStoryGroup, _ at: Int, active: Bool) -> some View {
        HStack(spacing: 3) {
            ForEach(Array(group.stories.enumerated()), id: \.element.id) { index, _ in
                TGStoryBar(clock: clock, fixed: index < at ? 1 : index == at ? (active ? nil : 1) : 0)
                    .frame(height: modern ? 2.5 : 2)
            }
        }
        .accessibilityHidden(true)
    }

    private func modernButton(_ symbol: String, _ label: String, action: @escaping () -> Void) -> some View {
        Button(action: action) {
            Image(systemName: symbol).font(.system(size: 17, weight: .semibold)).foregroundStyle(.white)
                .frame(width: 40, height: 40).contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .accessibilityLabel(label)
    }

    private func classicButton(_ symbol: String, _ label: String, look: TGTheme? = nil, action: @escaping () -> Void) -> some View {
        Button(action: action) {
            Text("[" + symbol + "]").font((look ?? theme).ems(1, bold: true)).foregroundStyle(.white)
                .frame(minWidth: 44, minHeight: 44).contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .accessibilityLabel(label)
    }

    // MARK: the footer

    @ViewBuilder
    private func footer(_ group: TGStoryGroup, _ story: TGStory, _ index: Int) -> some View {
        VStack(alignment: .leading, spacing: modern ? 10 : theme.emLength(0.45)) {
            if !story.caption.isEmpty {
                Text(story.caption).font(modern ? theme.font(.body) : theme.ems(0.95)).foregroundStyle(.white)
                    .fixedSize(horizontal: false, vertical: true)
            }
            if group.own {
                let stats = stories.stats(story)
                if !stats.isEmpty {
                    Button { Task { await stories.showSeers() } } label: {
                        Text(stats).font(modern ? theme.font(.footnote) : theme.ems(0.85)).foregroundStyle(.white.opacity(0.8))
                    }
                    .buttonStyle(.plain)
                    .accessibilityHint(store.t("Viewers"))
                }
            } else {
                reactions(story)
                if group.kind == "user" { replyField }
            }
            if !modern { classicNav(group, index) }
        }
        .padding(.horizontal, modern ? 14 : theme.emLength(0.6))
        .padding(.top, 28)
        .padding(.bottom, 10)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(LinearGradient(colors: [.clear, .black.opacity(0.6)], startPoint: .top, endPoint: .bottom).allowsHitTesting(false))
    }

    /// 5.1: the row needed 376 points in Moderno (cut on 375-point phones) and grew with the text size in Clásico:
    /// it scrolls sideways when it does not fit.
    private func reactions(_ story: TGStory) -> some View {
        ViewThatFits(in: .horizontal) {
            reactionRow(story)
            ScrollView(.horizontal, showsIndicators: false) { reactionRow(story) }
        }
        .frame(maxWidth: .infinity)
        .accessibilityElement(children: .contain)
        .accessibilityLabel(store.t("React"))
    }

    private func reactionRow(_ story: TGStory) -> some View {
        HStack(spacing: modern ? 4 : theme.emLength(0.2)) {
            ForEach(tgStoryReactions, id: \.self) { emoji in
                let chosen = story.reaction == emoji
                Button { Task { await stories.react(emoji) } } label: {
                    TGReactionEmoji(store: store, value: emoji, font: .system(size: modern ? 24 : 22), side: modern ? 26 : 24)
                        .frame(minWidth: 40, minHeight: 40)
                        .background(chosen ? .white.opacity(0.3) : .clear, in: modern ? AnyShape(Circle()) : AnyShape(Rectangle()))
                        .overlay { if chosen && !modern { Rectangle().stroke(.white, lineWidth: 1) } }
                }
                .buttonStyle(.plain)
                .accessibilityAddTraits(chosen ? .isSelected : [])
            }
        }
        .fixedSize(horizontal: true, vertical: false)
    }

    private var replyField: some View {
        HStack(spacing: modern ? 8 : theme.emLength(0.4)) {
            TextField("", text: $reply, prompt: Text(store.t("Reply privately…")).foregroundStyle(.white.opacity(0.6)))
                .focused($typing)
                .submitLabel(.send)
                .onSubmit { send() }
                .foregroundStyle(.white)
                .tint(.white)
                .font(modern ? theme.font(.body) : theme.ems(0.95))
                .padding(.horizontal, 12).padding(.vertical, 9)
                .background(.white.opacity(0.12), in: modern ? AnyShape(Capsule()) : AnyShape(Rectangle()))
                .overlay { (modern ? AnyShape(Capsule()) : AnyShape(Rectangle())).stroke(.white.opacity(typing ? 0.9 : 0.4), lineWidth: 1) }
                .accessibilityLabel(store.t("Reply privately…"))
            if modern {
                Button(action: send) {
                    Image(systemName: "arrow.up.circle.fill").font(.system(size: 30)).foregroundStyle(.white)
                }
                .buttonStyle(.plain)
                .disabled(replying || reply.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty)
                .accessibilityLabel(store.t("Send"))
            } else {
                classicButton(store.t("Send"), store.t("Send"), action: send)
            }
        }
    }

    private func send() {
        let text = reply, target = key
        guard !replying, !target.isEmpty, !text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty else { return }
        replying = true
        Task { @MainActor in
            defer { replying = false }
            guard visible, key == target, await stories.reply(text),
                  key == target, reply == text else { return }
            reply = ""
            typing = false
        }
    }

    /// «[ Previous ] 2 / 5 [ Next ]», as the web's .story-nav.
    private func classicNav(_ group: TGStoryGroup, _ index: Int) -> some View {
        let first = stories.groups?.first?.peer == group.peer && index == 0
        return HStack {
            classicButton(store.t("Previous"), store.t("Previous")) { stories.move(-1) }
                .disabled(first)
                .opacity(first ? 0.4 : 1)
            Spacer()
            Text("\(index + 1) / \(group.stories.count)").font(theme.ems(0.85)).foregroundStyle(.white.opacity(0.75))
            Spacer()
            classicButton(store.t("Next"), store.t("Next")) { stories.move(1) }
        }
    }
}

// MARK: the photo or the video

/// A story's picture or video, filling the width; says when it is ready (marked seen and the clock starts),
/// how far a video has played and when it ended.
@available(iOS 17.0, *)
private struct TGStoryMedia: View {
    @ObservedObject var store: TGStore
    /// 5.0.1: the story's place in the memory of photos (TGLargePictures).
    let key: String
    /// The address for one showing: the core downloads it once for it.
    let address: (String) -> URL
    let video: Bool
    /// 5.1: the face showing. A face can become the one showing without being made again (the person coming as
    /// the cube follows a finger, or going back to the one being left): it then says it is ready from here.
    let active: Bool
    let stopped: Bool
    let modern: Bool
    let ready: () -> Void
    let progress: (Double) -> Void
    let ended: () -> Void
    @Environment(\.tgTheme) private var theme
    @State private var player: AVPlayer?
    /// 5.1: this player holds the app's sound (through `TGAudioRoute`, which leaves a call's microphone alone).
    @State private var claimed = false
    @State private var failed = false
    @State private var started = false
    @State private var watcher: Any?
    @State private var view = UUID().uuidString
    @State private var picture: UIImage?
    /// 5.1: the photo is on screen. Tasks and the player's observer keep the closures of when they started, which
    /// may be those of a face that was not showing then: readiness goes through here, read with the current ones.
    @State private var loaded = false

    private var url: URL { address(view) }

    var body: some View {
        ZStack {
            if failed {
                Text(store.t("Media unavailable.")).font(modern ? theme.font(.body) : theme.ems(1)).foregroundStyle(.white)
            } else if video {
                if let player { TGStoryPlayerView(player: player) }
                if !started { ProgressView().tint(.white) }
            } else {
                // 5.0.1: from memory at once when it was seen or fetched ahead; decoded at screen size off the
                // main thread otherwise (AsyncImage kept nothing and decoded the full photo while drawing).
                if let shown = picture ?? TGLargePictures.cached(key) {
                    Image(uiImage: shown).resizable().scaledToFit()
                } else {
                    ProgressView().tint(.white)
                }
            }
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .onAppear { if video && active { begin() } }
        .onDisappear { stop() }
        .onChange(of: stopped) { _, now in
            guard let player else { return }
            if now { player.pause() } else { player.play() }
        }
        .onReceive(NotificationCenter.default.publisher(for: .AVPlayerItemDidPlayToEndTime)) { note in
            guard let item = player?.currentItem, note.object as? AVPlayerItem === item, !stopped else { return }
            ended()
        }
        .task(id: stopped ? nil : player.map(ObjectIdentifier.init)) {
            if !stopped { await watch() }
        }
        .task(id: key) {
            guard !video else { return }
            if let known = TGLargePictures.cached(key) {
                picture = known
                loaded = true
                return
            }
            guard let image = await TGLargePictures.load(key, url), !Task.isCancelled else {
                if !Task.isCancelled { failed = true }
                return
            }
            picture = image
            loaded = true
        }
        .onChange(of: loaded) { _, now in if now { ready() } }
        .onChange(of: started) { _, now in
            guard now else { return }
            if stopped { player?.pause() }
            ready()
        }
        .onChange(of: active) { _, now in
            guard now else { return }
            if video {
                // Its player's observer reports to the face as it was: a new one reports to the face showing.
                if !started { begin() } else { ready() }
            } else if loaded {
                ready()
            }
        }
    }

    private func begin() {
        // 5.0.1: flipping quickly appeared again before disappearing; the previous player kept playing sound.
        stop()
        // 5.1: through `TGAudioRoute`: setting `.playback` here cut a call's microphone, and the user's music never
        // came back after the viewer closed.
        TGAudioRoute.claim(.moviePlayback)
        claimed = true
        let player = AVPlayer(url: url)
        self.player = player
        watcher = player.addPeriodicTimeObserver(forInterval: CMTime(value: 1, timescale: 10), queue: .main) { [weak player] time in
            // Ignore a queued tick from a story that has already been replaced.
            MainActor.assumeIsolated {
                guard let player, self.player === player, time.seconds.isFinite,
                      let duration = player.currentItem?.duration.seconds, duration.isFinite, duration > 0 else { return }
                progress(max(0, min(1, time.seconds / duration)))
            }
        }
        if !stopped { player.play() }
    }

    private func stop() {
        if let watcher { player?.removeTimeObserver(watcher) }
        watcher = nil
        player?.pause()
        player?.replaceCurrentItem(with: nil)
        player = nil
        if claimed {
            claimed = false
            TGAudioRoute.release()
        }
    }

    /// Ready once it plays; «Media unavailable.» if it fails.
    private func watch() async {
        while let player, !Task.isCancelled {
            if player.currentItem?.status == .failed {
                failed = true
                return
            }
            if !started && player.timeControlStatus == .playing {
                started = true
            }
            try? await Task.sleep(nanoseconds: 150_000_000)
        }
    }
}

/// The video without controls: the viewer's taps belong to the stories.
private struct TGStoryPlayerView: UIViewRepresentable {
    let player: AVPlayer

    final class Surface: UIView {
        override class var layerClass: AnyClass { AVPlayerLayer.self }
        var playerLayer: AVPlayerLayer { layer as! AVPlayerLayer }
    }

    func makeUIView(context: Context) -> Surface {
        let view = Surface()
        view.playerLayer.videoGravity = .resizeAspect
        view.playerLayer.player = player
        view.isUserInteractionEnabled = false
        return view
    }

    func updateUIView(_ view: Surface, context: Context) {
        if view.playerLayer.player !== player { view.playerLayer.player = player }
    }
}

// MARK: the cube

/// A face of the cube the viewer turns between people: `turn` is how far it has gone round, −1 (gone to the
/// left) to 1 (still to come from the right).
private struct TGCubeFace: ViewModifier, Animatable {
    var turn: Double

    // Animatable asks from outside the main actor (Swift 6); the turn is a plain number.
    nonisolated var animatableData: Double {
        get { turn }
        set { turn = newValue }
    }

    func body(content: Content) -> some View {
        GeometryReader { box in
            content
                .frame(width: box.size.width, height: box.size.height)
                .rotation3DEffect(.degrees(turn * 90), axis: (x: 0, y: 1, z: 0), anchor: turn < 0 ? .trailing : .leading, perspective: 0.4)
                .offset(x: turn * box.size.width)
        }
    }
}

/// 5.0.1: story photos and the viewer's pictures kept in memory for a while, and the next ones fetched ahead:
/// a tap shows them at once instead of a spinner. Decoded off the main thread (AsyncImage kept nothing and
/// decoded the whole photo while drawing it).
@available(iOS 17.0, *)
@MainActor
enum TGLargePictures {
    private static let cache: NSCache<NSString, UIImage> = {
        let cache = NSCache<NSString, UIImage>()
        cache.countLimit = 12
        cache.totalCostLimit = 160 * 1024 * 1024
        return cache
    }()
    private static var loading: [NSString: Task<UIImage?, Never>] = [:]

    static func key(_ account: String?, _ peer: Int64, _ story: Int64) -> String { "\(account ?? "")/\(peer)/\(story)" }

    static func cached(_ key: String) -> UIImage? { cache.object(forKey: key as NSString) }

    static func load(_ key: String, _ url: URL, side: Int = 2560) async -> UIImage? {
        let name = key as NSString
        if let image = cache.object(forKey: name) { return image }
        let task = loading[name] ?? Task { () -> UIImage? in
            defer { loading[name] = nil }
            guard let (data, response) = try? await URLSession.shared.data(from: url),
                  (response as? HTTPURLResponse)?.statusCode == 200 else { return nil }
            let image = await Task.detached(priority: .userInitiated) { downsample(data, side: side) }.value
            if let image, let cg = image.cgImage { cache.setObject(image, forKey: name, cost: cg.bytesPerRow * cg.height) }
            return image
        }
        loading[name] = task
        return await task.value
    }

    private nonisolated static func downsample(_ data: Data, side: Int) -> UIImage? {
        guard let source = CGImageSourceCreateWithData(data as CFData, nil),
              let image = CGImageSourceCreateThumbnailAtIndex(source, 0, [
                  kCGImageSourceCreateThumbnailFromImageAlways: true,
                  kCGImageSourceCreateThumbnailWithTransform: true,
                  kCGImageSourceShouldCacheImmediately: true,
                  kCGImageSourceThumbnailMaxPixelSize: side,
              ] as CFDictionary) else { return nil }
        return UIImage(cgImage: image)
    }
}
