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
    /// 5.1: not observed: only its requests and the account are read, and every chat event redrew the open list.
    let conversation: TGConversation
    let message: Int64
    let start: String
    let reactions: [TGReaction]
    let modern: Bool
    let then: (@escaping () -> Void) -> Void
    @Environment(\.tgTheme) private var theme
    /// The reaction listed; empty for all of them.
    @State private var shown: String
    @State private var people: [TGReactor] = []
    @State private var next: String?
    /// A page of `shown` is on its way (the first one, or the next one while scrolling).
    @State private var loading = true
    @State private var failure: String?
    /// The pack a custom emoji reaction comes from.
    @State private var pack: String?
    /// The next page being asked for; a change of tab drops it.
    @State private var paging: Task<Void, Never>?

    init(store: TGStore, conversation: TGConversation, message: Int64, start: String, reactions: [TGReaction], modern: Bool,
         then: @escaping (@escaping () -> Void) -> Void) {
        self.store = store
        self.conversation = conversation
        self.message = message
        self.start = start
        self.reactions = reactions
        self.modern = modern
        self.then = then
        // 5.1: the tab pressed is chosen from the first frame («All» was highlighted, then the list jumped to it).
        _shown = State(initialValue: start)
    }

    private var total: Int { reactions.reduce(0) { $0 + $1.count } }

    /// A page of `value` (after `offset`, or the first one). 5.1: an answer for another tab is dropped and never
    /// blocks this one: a tab chosen while the previous one loaded stayed empty for good.
    private func fetch(_ value: String, after offset: String?) async {
        loading = true
        do {
            let page = try await conversation.reactors(id: message, value: value.isEmpty ? nil : value, offset: offset)
            guard value == shown, !Task.isCancelled else { return }
            // 5.0.1: compare by identity: the same person with a changed name or date was repeated in the list.
            var seen = offset != nil ? Set(people.map(\.id)) : []
            people = (offset != nil ? people : []) + page.people.filter { seen.insert($0.id).inserted }
            next = page.next
            failure = nil
        } catch {
            if value == shown, !Task.isCancelled, !(error is CancellationError) {
                failure = store.failureText(error) ?? store.t("Error")
            }
        }
        // A cancelled request (the tab left and chosen again) leaves the spinner to the one asked after it.
        if value == shown, !Task.isCancelled { loading = false }
    }

    /// The first page of the tab shown and its pack: started again on each change of tab (`.task(id:)`).
    private func firstPage() async {
        let value = shown
        await fetch(value, after: nil)
        guard value == shown, !Task.isCancelled else { return }
        await findPack(value)
    }

    private func more() {
        guard paging == nil, !loading, let offset = next else { return }
        let value = shown
        paging = Task {
            await fetch(value, after: offset)
            if value == shown { paging = nil }
        }
    }

    private func choose(_ value: String) {
        guard value != shown else { return }
        // Cleared in the same frame as the tab: the previous tab's people never show under the new one.
        paging?.cancel()
        paging = nil
        shown = value
        people = []
        next = nil
        pack = nil
        failure = nil
        loading = true
    }

    private func findPack(_ value: String) async {
        guard TGReaction.isCustom(value), let found = try? await conversation.packOf(value), value == shown else { return }
        pack = found.pack.title
    }

    private func when(_ seconds: Double) -> String {
        TGDateFormatters.formatter(TGJoined.locale(store.language), date: .medium,
                                   time: store.settings["show_seconds"]?.bool == true ? .medium : .short, relative: true)
            .string(from: Date(timeIntervalSince1970: seconds))
    }

    private func openPack() {
        let value = shown
        let conversation = conversation
        then { conversation.tool = .pack(id: value, custom: true) }
    }

    // 5.1: each design's own type and shapes, as the sheets beside it (it used Moderno's capsules and sizes in both).
    private func font(_ style: Font.TextStyle, _ ems: CGFloat, bold: Bool = false) -> Font {
        modern ? theme.font(style, bold: bold) : theme.ems(ems, bold: bold)
    }

    private var tabs: some View {
        ScrollView(.horizontal, showsIndicators: false) {
            HStack(spacing: modern ? 6 : theme.emLength(0.3)) {
                tab(value: "", label: { Image(systemName: "heart.fill").font(.system(size: 13)) }, count: total)
                ForEach(reactions, id: \.value) { reaction in
                    tab(value: reaction.value, label: {
                        TGReactionEmoji(store: store, value: reaction.value, font: font(.subheadline, 0.9), side: 18)
                    }, count: reaction.count)
                }
            }
            .padding(.horizontal, modern ? 16 : theme.emLength(0.4))
            .padding(.vertical, 2)
        }
        .scrollBounceBehavior(.basedOnSize, axes: .horizontal)
    }

    private func tab<Label: View>(value: String, @ViewBuilder label: () -> Label, count: Int) -> some View {
        let chosen = value == shown
        let number = Text("\(count)").monospacedDigit()
        return Button { choose(value) } label: {
            HStack(spacing: 4) {
                label()
                // 5.1: as wide as in bold from the start: choosing a tab no longer pushes the ones after it.
                number.font(font(.subheadline, 0.9, bold: chosen))
                    .tgReservingWidth(of: number.font(font(.subheadline, 0.9, bold: true)))
            }
            .foregroundStyle(chosen ? theme.background : modern ? theme.text : theme.control)
            .padding(.horizontal, 10).padding(.vertical, 6)
            .background { tabShape(chosen) }
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .accessibilityAddTraits(chosen ? .isSelected : [])
    }

    @ViewBuilder private func tabShape(_ chosen: Bool) -> some View {
        if modern {
            Capsule().fill(chosen ? theme.strong : theme.text.opacity(0.08))
        } else {
            theme.buttonShape.fill(chosen ? theme.controlStrong : theme.text.opacity(0.08))
        }
    }

    private func row(_ person: TGReactor) -> some View {
        HStack(spacing: 12) {
            avatar(person)
            VStack(alignment: .leading, spacing: 2) {
                Text(person.name).font(font(.body, 1)).foregroundStyle(theme.textStyle).lineLimit(1)
                Text(when(person.date)).font(font(.footnote, 0.8)).foregroundStyle(modern ? theme.secondary : theme.muted)
                    .lineLimit(1)
            }
            Spacer(minLength: 8)
            TGReactionEmoji(store: store, value: person.value, font: font(.title3, 1.3), side: 24)
        }
        .padding(.horizontal, modern ? 16 : theme.emLength(0.6)).padding(.vertical, 6)
        .modifier(TGReactorSeparator(modern: modern))
        .accessibilityElement(children: .combine)
    }

    @ViewBuilder private func avatar(_ person: TGReactor) -> some View {
        let initials = String(person.name.prefix(1)).uppercased()
        let fallback = Circle().fill(theme.strong.opacity(0.25))
            .overlay(Text(initials).font(font(.subheadline, 0.9, bold: true)).foregroundStyle(theme.textStyle))
        if let account = conversation.account {
            TGCachedImage(url: store.client.resource("/avatar", ["peer": String(person.peer), "account_key": account]), side: 38) {
                fallback
            }
            .frame(width: 38, height: 38).clipShape(Circle())
        } else {
            fallback.frame(width: 38, height: 38)
        }
    }

    /// «This reaction is from the pack» and the pack's name in bold. Its translations are written to stand before the
    /// name (a colon where the language needs one).
    private func packLine(_ name: String) -> Text {
        Text(store.t("This reaction is from the pack") + " ") + Text(name).bold()
    }

    private var list: some View {
        LazyVStack(alignment: .leading, spacing: 0) {
            if let pack {
                Button(action: openPack) {
                    packLine(pack)
                        .font(font(.footnote, 0.85)).foregroundStyle(modern ? theme.strong : theme.control)
                        .frame(maxWidth: .infinity, alignment: .leading)
                        .padding(.horizontal, modern ? 16 : theme.emLength(0.6)).padding(.vertical, 8)
                        .contentShape(Rectangle())
                }
                .buttonStyle(.plain)
            }
            ForEach(people) { person in
                row(person).onAppear {
                    if person.id == people.last?.id { more() }
                }
            }
            if loading {
                Group { if modern { ProgressView().tint(theme.secondary) } else { TGSpinner(color: theme.muted) } }
                    .frame(maxWidth: .infinity).padding(12)
            }
            if let failure {
                Text(failure).font(font(.footnote, 0.85)).foregroundStyle(theme.danger)
                    .fixedSize(horizontal: false, vertical: true).padding(16)
            }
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
                    .frame(maxHeight: .infinity, alignment: .top)
                    .background(theme.fill(theme.background))
                    .navigationTitle(store.t("Reactions"))
                    .navigationBarTitleDisplayMode(.inline)
                    .toolbar {
                        ToolbarItem(placement: .cancellationAction) {
                            Button(store.t("Cerrar")) { then {} }.foregroundStyle(theme.controlStrongStyle)
                        }
                    }
                }
                .presentationDetents([.medium, .large])
                .presentationDragIndicator(.visible)
                .presentationBackground(theme.translucent ? AnyShapeStyle(.regularMaterial) : AnyShapeStyle(theme.background))
                .presentationCornerRadius(theme.modernSheetRadius)
            } else {
                TGSheet(title: store.t("Reactions"), key: "reactors") {
                    tabs.padding(.bottom, theme.emLength(0.3))
                    // A fixed height: the sheet does not grow row by row while the pages arrive.
                    ScrollView { list }.frame(height: tgWindowHeight() * 0.45)
                    TGSheetItem(store.t("Cancelar")) { then {} }
                }
            }
        }
        .task(id: shown) { await firstPage() }
    }
}

/// Clásico's dashed line under each person, as under the items of its other sheets.
@available(iOS 17.0, *)
private struct TGReactorSeparator: ViewModifier {
    let modern: Bool
    @Environment(\.tgTheme) private var theme

    func body(content: Content) -> some View {
        if modern { content } else { content.tgSeparator(theme, style: "dashed", color: theme.line) }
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
    /// 5.1: only the finger of that press. When the list cancelled its touch, the mark stayed for three seconds and
    /// swallowed the next real tap on a reaction; a touch that began after the press is a new tap.
    @MainActor static func endsHold() -> Bool {
        defer { held = nil }
        guard let held else { return false }
        if let began = TGTouchWatch.lastBegan { return began < held }
        return Date().timeIntervalSince(held) < 3
    }

    final class Marker: UIView {
        var value = ""

        override func didMoveToWindow() {
            super.didMoveToWindow()
            if let window { TGTouchWatch.watch(window) }
        }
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

/// 5.1: notes when a finger last touched down in a window with reactions, without taking part in any gesture: it
/// fails at once, and touches go on to their views as before.
private final class TGTouchWatch: UIGestureRecognizer, UIGestureRecognizerDelegate {
    @MainActor static var lastBegan: Date?

    @MainActor static func watch(_ window: UIWindow) {
        guard !(window.gestureRecognizers ?? []).contains(where: { $0 is TGTouchWatch }) else { return }
        let watch = TGTouchWatch(target: nil, action: nil)
        watch.cancelsTouchesInView = false
        watch.delaysTouchesBegan = false
        watch.delaysTouchesEnded = false
        watch.delegate = watch
        window.addGestureRecognizer(watch)
    }

    override func touchesBegan(_ touches: Set<UITouch>, with event: UIEvent) {
        Self.lastBegan = Date()
        state = .failed
    }

    func gestureRecognizer(_ gesture: UIGestureRecognizer, shouldRecognizeSimultaneouslyWith other: UIGestureRecognizer) -> Bool {
        true
    }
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
