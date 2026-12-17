// 4.3 (point 10): who reacted to a message, as Telegram shows it on a long press of a reaction: a tab
// for all and one per reaction with its count, then each person with their photo, name, when they
// reacted and with what; a custom emoji reaction says which pack it comes from, and opens it.
// As native/android/App/TGReactors.kt.
import SwiftUI

/// One person who reacted (core reaction_list.entries).
public struct TGReactor: Identifiable, Hashable, Sendable {
    public var peer: Int64
    public var name: String
    public var value: String
    public var date: Double

    public var id: String { "\(peer)·\(value)" }

    init?(_ json: JSONValue) {
        guard let peer = json["peer"]?.int, let value = json["value"]?.string, !value.isEmpty else { return nil }
        self.peer = peer
        name = json["name"]?.string ?? ""
        self.value = value
        date = json["date"]?.double ?? 0
    }
}

@available(iOS 17.0, *)
struct TGReactorsSheet: View {
    @ObservedObject var store: TGStore
    @ObservedObject var conversation: TGConversation
    let message: Int64
    let start: String
    let reactions: [TGReaction]
    let modern: Bool
    let then: (@escaping () -> Void) -> Void
    @Environment(\.tgTheme) private var theme
    /// The reaction listed; empty for all of them.
    @State private var shown: String = ""
    @State private var people: [TGReactor] = []
    @State private var next: String?
    @State private var loading = false
    @State private var failure: String?
    /// The pack a custom emoji reaction comes from.
    @State private var pack: String?

    private var total: Int { reactions.reduce(0) { $0 + $1.count } }

    private func load(more: Bool = false) async {
        guard !loading else { return }
        loading = true
        defer { loading = false }
        let value = shown
        do {
            let page = try await conversation.reactors(id: message, value: value.isEmpty ? nil : value, offset: more ? next : nil)
            guard value == shown else { return }
            // 5.0.1: compare by identity: the same person with a changed name or date was repeated in the list.
            var seen = more ? Set(people.map(\.id)) : []
            people = (more ? people : []) + page.people.filter { seen.insert($0.id).inserted }
            next = page.next
            failure = nil
        } catch is CancellationError {
        } catch {
            failure = store.failureText(error) ?? store.t("Error")
        }
    }

    private func choose(_ value: String) {
        guard value != shown else { return }
        shown = value
        people = []
        next = nil
        pack = nil
        Task {
            await load()
            await findPack()
        }
    }

    private func findPack() async {
        let value = shown
        guard TGReaction.isCustom(value), let found = try? await conversation.packOf(value), value == shown else { return }
        pack = found.pack.title
    }

    private func when(_ seconds: Double) -> String {
        let formatter = DateFormatter()
        formatter.locale = TGJoined.locale(store.language)
        formatter.doesRelativeDateFormatting = true
        formatter.dateStyle = .medium
        formatter.timeStyle = store.settings["show_seconds"]?.bool == true ? .medium : .short
        return formatter.string(from: Date(timeIntervalSince1970: seconds))
    }

    private func openPack() {
        let value = shown
        let conversation = conversation
        then { conversation.tool = .pack(id: value, custom: true) }
    }

    private var tabs: some View {
        ScrollView(.horizontal, showsIndicators: false) {
            HStack(spacing: 6) {
                tab(value: "", label: { Image(systemName: "heart.fill").font(.system(size: 13)) }, count: total)
                ForEach(reactions, id: \.value) { reaction in
                    tab(value: reaction.value, label: {
                        TGReactionEmoji(store: store, value: reaction.value, font: theme.font(.subheadline), side: 18)
                    }, count: reaction.count)
                }
            }
            .padding(.horizontal, 16)
        }
    }

    private func tab<Label: View>(value: String, @ViewBuilder label: () -> Label, count: Int) -> some View {
        let chosen = value == shown
        return Button { choose(value) } label: {
            HStack(spacing: 4) {
                label()
                Text("\(count)").font(theme.font(.subheadline, bold: chosen))
            }
            .foregroundStyle(chosen ? theme.background : theme.text)
            .padding(.horizontal, 10).padding(.vertical, 6)
            .background(chosen ? theme.strong : theme.text.opacity(0.08), in: Capsule())
        }
        .buttonStyle(.plain)
        .accessibilityAddTraits(chosen ? .isSelected : [])
    }

    private func row(_ person: TGReactor) -> some View {
        HStack(spacing: 12) {
            avatar(person)
            VStack(alignment: .leading, spacing: 2) {
                Text(person.name).font(theme.font(.body)).foregroundStyle(theme.text).lineLimit(1)
                Text(when(person.date)).font(theme.font(.footnote)).foregroundStyle(theme.muted)
            }
            Spacer(minLength: 8)
            TGReactionEmoji(store: store, value: person.value, font: theme.font(.title3), side: 24)
        }
        .padding(.horizontal, 16).padding(.vertical, 6)
        .accessibilityElement(children: .combine)
    }

    @ViewBuilder private func avatar(_ person: TGReactor) -> some View {
        let initials = String(person.name.prefix(1)).uppercased()
        let fallback = Circle().fill(theme.strong.opacity(0.25))
            .overlay(Text(initials).font(theme.font(.subheadline, bold: true)).foregroundStyle(theme.text))
        if let account = conversation.account {
            TGCachedImage(url: store.client.resource("/avatar", ["peer": String(person.peer), "account_key": account]), side: 38) {
                fallback
            }
            .frame(width: 38, height: 38).clipShape(Circle())
        } else {
            fallback.frame(width: 38, height: 38)
        }
    }

    private var list: some View {
        LazyVStack(alignment: .leading, spacing: 0) {
            if let pack {
                Button(action: openPack) {
                    (Text(store.t("This reaction is from the pack")) + Text(" ") + Text(pack).bold())
                        .font(theme.font(.footnote)).foregroundStyle(theme.strong)
                        .frame(maxWidth: .infinity, alignment: .leading)
                        .padding(.horizontal, 16).padding(.vertical, 8)
                }
                .buttonStyle(.plain)
            }
            ForEach(people) { person in
                row(person).onAppear {
                    if person == people.last, next != nil { Task { await load(more: true) } }
                }
            }
            if loading { ProgressView().frame(maxWidth: .infinity).padding(12) }
            if let failure { Text(failure).font(theme.font(.footnote)).foregroundStyle(theme.danger).padding(16) }
        }
    }

    var body: some View {
        Group {
            if modern {
                NavigationStack {
                    VStack(spacing: 8) {
                        tabs
                        ScrollView { list }
                    }
                    .padding(.top, 8)
                    .background(theme.fill(theme.background))
                    .navigationTitle(store.t("Reactions"))
                    .navigationBarTitleDisplayMode(.inline)
                }
                .presentationDetents([.medium, .large])
            } else {
                TGSheet(title: store.t("Reactions")) {
                    tabs
                    ScrollView { list }.frame(height: UIScreen.main.bounds.height * 0.45)
                    TGSheetItem(store.t("Cancelar")) { then {} }.padding(.top, theme.emLength(0.3))
                }
            }
        }
        .task {
            shown = start
            await load()
            await findPack()
        }
    }
}

/// Marks a reaction under a message of «Moderno», whose long press opens the message's system menu: the
/// menu asks it whether the press was on a reaction, and then lists who reacted instead (as Telegram).
struct TGReactionChip: UIViewRepresentable {
    let value: String

    private static let chips = NSHashTable<Marker>.weakObjects()
    /// When a long press last opened the list: the finger lifting off the reaction must not toggle it too.
    @MainActor private static var held: Date?

    @MainActor static func hold() { held = Date() }

    /// Whether a tap on a reaction is the end of a long press (once): then it does not toggle the reaction.
    @MainActor static func endsHold() -> Bool {
        defer { held = nil }
        guard let held else { return false }
        return Date().timeIntervalSince(held) < 3
    }

    final class Marker: UIView {
        var value = ""
    }

    /// The reaction under `location` (in `view`), if the press was on one.
    @MainActor static func value(at location: CGPoint, in view: UIView) -> String? {
        chips.allObjects.first {
            $0.window != nil && $0.isDescendant(of: view) && $0.bounds.contains($0.convert(location, from: view))
        }?.value
    }

    func makeUIView(context: Context) -> Marker {
        let marker = Marker()
        marker.isUserInteractionEnabled = false
        marker.value = value
        Self.chips.add(marker)
        return marker
    }

    func updateUIView(_ uiView: Marker, context: Context) { uiView.value = value }
}

/// 4.3 (point 17): the emoji status beside a profile's name; a tap opens the pack it comes from, as Telegram.
@available(iOS 17.0, *)
struct TGStatusPackButton: View {
    @ObservedObject var store: TGStore
    let status: TGEmojiStatus?
    let font: Font
    let side: CGFloat
    let modern: Bool
    @State private var open = false
    @State private var next: (() -> Void)?

    /// Shown while it lasts (a status may be set for a while only), and not with emoji written as text.
    static func live(_ status: TGEmojiStatus?, _ store: TGStore) -> TGEmojiStatus? {
        guard let status, !store.asciiText, (status.until ?? .infinity) > Date().timeIntervalSince1970 else { return nil }
        return status
    }

    var body: some View {
        if let status = Self.live(status, store) {
            Button { open = true } label: { TGReactionEmoji(store: store, value: status.id, font: font, side: side) }
                .buttonStyle(.plain)
                .accessibilityLabel(store.t("View pack"))
                .sheet(isPresented: $open, onDismiss: {
                    let work = next
                    next = nil
                    work?()
                }) {
                    TGMessageToolSheet(store: store, conversation: store.conversation, tool: .pack(id: status.id, custom: true),
                                       modern: modern) { work in
                        next = work
                        open = false
                    }
                }
        }
    }
}
