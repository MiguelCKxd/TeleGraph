import SwiftUI

// 3.5 (11): stories on the Apple Watch. The list groups accounts with what is new first; a story
// shows a small preview, the quick reactions and a private reply. The iPhone (or the watch's own
// connection) answers the same requests as on Wear OS (watch_stories.py).

struct StoryEntry: Decodable, Hashable {
    let id: Int
    let kind: String?
    let caption: String
    let date: Double?
    var reaction: String?
    let views: Int?
}

struct StoryGroup: Decodable, Hashable {
    let peer: Int64
    let name: String
    let own: Bool
    let kind: String
    var unread: Bool
    var read_max: Int
    var stories: [StoryEntry]

    var fresh: [StoryEntry] { own ? [] : stories.filter { $0.id > read_max } }
    var title: String { own ? L("Tus historias", "Your stories") : name }
    var firstIndex: Int { fresh.first.flatMap { first in stories.firstIndex { $0.id == first.id } } ?? 0 }
}

private struct StoryList: Decodable {
    let account: String?
    let groups: [StoryGroup]
}

private struct StoryPreview: Decodable {
    let image: Data?
    let caption: String?
    var picture: UIImage?

    private enum CodingKeys: String, CodingKey { case image, caption }
}

private struct StoryReaction: Decodable { let reaction: String? }

private let quickReactions = ["❤️", "👍", "🔥", "😂", "😮", "😢", "👏", "🎉"]

private func storyRequest(_ op: String, _ group: StoryGroup, _ story: StoryEntry, _ account: String?,
                          _ extra: [String: Any] = [:]) -> [String: Any] {
    var body = extra
    body["op"] = op
    body["peer"] = group.peer
    body["id"] = story.id
    if let account { body["account"] = account }
    return body
}

struct WatchStoriesView: View {
    @EnvironmentObject private var engine: Engine
    @State private var groups: [StoryGroup] = []
    @State private var account: String?
    @State private var loaded = false
    @State private var loading = true
    @State private var problem: String?

    var body: some View {
        List {
            Button {
                Task { await load() }
            } label: {
                Label(L("Actualizar", "Refresh"), systemImage: "arrow.clockwise")
            }
            .disabled(loading)
            if loading && !loaded {
                ProgressView()
            } else if let problem {
                Text(problem).font(Theme.mono(12)).foregroundStyle(Theme.muted)
                Button(L("Reintentar", "Retry")) { Task { await load() } }
            } else if groups.isEmpty {
                Text(L("No hay historias activas.", "No active stories.")).font(Theme.mono(12)).foregroundStyle(Theme.muted)
            }
            ForEach(Array(groups.enumerated()), id: \.element.peer) { index, group in
                NavigationLink {
                    WatchStoryView(groups: $groups, account: account, groupIndex: index, storyIndex: group.firstIndex)
                } label: {
                    VStack(alignment: .leading, spacing: 2) {
                        HStack(spacing: 4) {
                            if !group.fresh.isEmpty {
                                Circle().fill(Theme.strong).frame(width: 7, height: 7)
                            }
                            Text(group.title).font(Theme.mono(14, bold: !group.fresh.isEmpty))
                                .foregroundStyle(group.fresh.isEmpty ? Theme.text : Theme.strong).lineLimit(1)
                        }
                        Text(summary(group)).font(Theme.mono(11)).foregroundStyle(Theme.muted)
                    }
                }
                .listRowBackground(Theme.panel)
                .disabled(loading)
            }
        }
        .navigationTitle(L("Historias", "Stories"))
        .task { if !loaded { await load() } }
    }

    private func summary(_ group: StoryGroup) -> String {
        if !group.fresh.isEmpty {
            return L("{count} nuevas", "{count} new", count: group.fresh.count)
        }
        return group.stories.count == 1 ? L("1 historia", "1 story")
            : L("{count} historias", "{count} stories", count: group.stories.count)
    }

    private func load() async {
        loading = true
        defer { loading = false }
        do {
            let list = try await engine.request(["op": "stories"], as: StoryList.self)
            groups = list.groups
            account = list.account
            problem = nil
            loaded = true
        } catch {
            if !PhoneError.isCancellation(error) { problem = error.localizedDescription }
        }
    }
}

struct WatchStoryView: View {
    @Binding var groups: [StoryGroup]
    let account: String?
    @State private var groupIndex: Int
    @State private var storyIndex: Int
    @State private var reacting = false
    @State private var replying = false
    @State private var visit = UUID()

    init(groups: Binding<[StoryGroup]>, account: String?, groupIndex: Int, storyIndex: Int) {
        _groups = groups
        self.account = account
        _groupIndex = State(initialValue: groupIndex)
        _storyIndex = State(initialValue: storyIndex)
    }
    @EnvironmentObject private var engine: Engine
    @Environment(\.dismiss) private var dismiss
    @State private var preview: StoryPreview?
    @State private var loading = true
    @State private var reply = ""
    @State private var notice: String?

    private var current: (StoryGroup, StoryEntry)? {
        guard groups.indices.contains(groupIndex), groups[groupIndex].stories.indices.contains(storyIndex) else { return nil }
        return (groups[groupIndex], groups[groupIndex].stories[storyIndex])
    }

    var body: some View {
        List {
            if let (group, story) = current {
                Text("\(group.title) · \(storyIndex + 1)/\(group.stories.count)")
                    .font(Theme.mono(12, bold: true)).foregroundStyle(Theme.strong).lineLimit(2)
                    .listRowBackground(Color.clear)
                if loading {
                    // 5.1: the story's own shape while it loads, so the caption and the buttons below do not jump
                    // when the picture arrives.
                    Color.clear.aspectRatio(9 / 16, contentMode: .fit)
                        .overlay { ProgressView() }
                        .listRowBackground(Color.clear)
                } else if let image = preview?.picture {
                    Image(uiImage: image).resizable().scaledToFit()
                        .accessibilityLabel(story.kind == "video" ? L("Vídeo", "Video") : L("Foto", "Photo"))
                        .listRowBackground(Color.clear)
                } else {
                    Text(L("Contenido no disponible.", "Media unavailable.")).font(Theme.mono(11)).foregroundStyle(Theme.muted)
                }
                let caption = (preview?.caption).flatMap { $0.isEmpty ? nil : $0 } ?? story.caption
                if !caption.isEmpty {
                    Text(caption).font(Theme.mono(12))
                }
                if story.kind == "video" {
                    Text(L("Vídeo: míralo en el teléfono.", "Video: watch it on the phone.")).font(Theme.mono(10)).foregroundStyle(Theme.muted)
                }
                if group.own, let views = story.views {
                    Text(L("{count} visualizaciones", "{count} views", count: views)).font(Theme.mono(11)).foregroundStyle(Theme.muted)
                }
                if !group.own {
                    LazyVGrid(columns: [GridItem(.adaptive(minimum: 42), spacing: 2)], spacing: 2) {
                        ForEach(quickReactions, id: \.self) { emoji in
                            Button(emoji) { react(emoji) }
                                .disabled(reacting)
                                .buttonStyle(.bordered)
                                .tint(story.reaction == emoji ? Theme.strong : nil)
                                .accessibilityAddTraits(story.reaction == emoji ? .isSelected : [])
                        }
                    }
                    .listRowBackground(Color.clear)
                    if story.reaction != nil {
                        Button(L("Quitar reacción", "Remove reaction")) { react(nil) }.disabled(reacting)
                    }
                    if group.kind == "user" {
                        TextField(L("Responder en privado…", "Reply privately…"), text: $reply)
                            .disabled(replying)
                            .onSubmit { sendReply() }
                    }
                }
                if let notice {
                    Text(notice).font(Theme.mono(11)).foregroundStyle(Theme.muted)
                }
                HStack {
                    // 5.1: backward / forward follow the reading direction (right to left in Arabic, Hebrew and Urdu).
                    Button {
                        move(-1)
                    } label: {
                        Image(systemName: "chevron.backward").accessibilityLabel(L("Anterior", "Previous"))
                    }
                    .disabled(storyIndex == 0 && groupIndex == 0)
                    Button {
                        move(1)
                    } label: {
                        Image(systemName: "chevron.forward").accessibilityLabel(L("Siguiente", "Next"))
                    }
                }
                .listRowBackground(Color.clear)
            }
        }
        .privacySensitive()
        .navigationTitle(L("Historia", "Story"))
        .task(id: "\(groupIndex)/\(storyIndex)") { await show() }
    }

    private func move(_ step: Int) {
        guard groups.indices.contains(groupIndex) else { dismiss(); return }
        visit = UUID()
        notice = nil
        reply = ""
        preview = nil
        loading = true
        let next = storyIndex + step
        if groups[groupIndex].stories.indices.contains(next) {
            storyIndex = next
        } else if step > 0 && groups.indices.contains(groupIndex + 1) {
            // Past this account's last story: the next account, from its first new story.
            groupIndex += 1
            storyIndex = groups[groupIndex].firstIndex
        } else if step < 0 && groups.indices.contains(groupIndex - 1) {
            // 5.1: before this account's first story: the previous account's last one, as in Telegram.
            groupIndex -= 1
            storyIndex = max(0, groups[groupIndex].stories.count - 1)
        } else if step > 0 {
            dismiss()
        }
    }

    private func show() async {
        guard let (group, story) = current else { loading = false; return }
        preview = nil
        notice = nil
        reply = ""
        loading = true
        if !group.own && story.id > group.read_max {
            // 5.1: marked as seen alongside, not before the picture (it used to wait for that answer first).
            let seen = storyRequest("story_seen", group, story, account)
            Task {
                guard let answer = try? await engine.request(seen, as: [String: Bool].self), answer["ok"] == true,
                      let index = groups.firstIndex(where: { $0.peer == group.peer }),
                      groups[index].read_max < story.id else { return }
                groups[index].read_max = story.id
                groups[index].unread = !groups[index].fresh.isEmpty
            }
        }
        var answer = try? await engine.request(storyRequest("story_preview", group, story, account), as: StoryPreview.self)
        guard let (now, shown) = current, now.peer == group.peer, shown.id == story.id, !Task.isCancelled else { return }
        // 5.1: decoded once here, not on every redraw of the story.
        if let data = answer?.image { answer?.picture = UIImage(data: data) }
        preview = answer
        loading = false
    }

    private func react(_ emoji: String?) {
        guard !reacting, let (group, story) = current else { return }
        reacting = true
        let target = visit
        let extra: [String: Any] = emoji.map { ["emoji": $0] } ?? [:]
        Task {
            defer { reacting = false }
            do {
                let result = try await engine.request(storyRequest("story_react", group, story, account, extra), as: StoryReaction.self)
                if let index = groups.firstIndex(where: { $0.peer == group.peer }),
                   let item = groups[index].stories.firstIndex(where: { $0.id == story.id }) {
                    groups[index].stories[item].reaction = result.reaction
                }
                guard visit == target else { return }
                notice = emoji == nil ? L("Reacción quitada.", "Reaction removed.") : L("Reacción enviada.", "Reaction sent.")
            } catch {
                if visit == target { notice = error.localizedDescription }
            }
        }
    }

    private func sendReply() {
        let text = reply.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !replying, !text.isEmpty, let (group, story) = current else { return }
        let target = visit
        replying = true
        Task {
            defer { replying = false }
            do {
                let request = storyRequest("story_reply", group, story, account, ["text": text])
                let answer = try await engine.request(request, as: [String: Bool].self)
                guard visit == target, answer["ok"] == true else { return }
                if reply.trimmingCharacters(in: .whitespacesAndNewlines) == text { reply = "" }
                notice = L("Respuesta enviada.", "Reply sent.")
            } catch {
                if visit == target { notice = error.localizedDescription }
            }
        }
    }
}
