// Telegram date entities. A reminder is scheduled in Saved Messages, independent of Calendar.
import EventKit
import EventKitUI
import SwiftUI

@available(iOS 17.0, *)
private struct TGDatePanel<Extra: View>: View {
    let store: TGStore
    let title: String
    @Binding var date: Date
    let earliest: Date
    let close: () -> Void
    var silent: Binding<Bool>?
    @ViewBuilder let extra: () -> Extra
    @Environment(\.tgTheme) private var theme

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(spacing: 12) {
                    DatePicker(store.t("Date"), selection: $date, in: earliest...TGFormattedDate.latest,
                               displayedComponents: .date)
                        .datePickerStyle(.graphical)
                    DatePicker(store.t("Time"), selection: $date, in: earliest...TGFormattedDate.latest,
                               displayedComponents: .hourAndMinute)
                        .datePickerStyle(.compact)
                    extra()
                }
                .padding(.horizontal, 22).padding(.bottom)
            }
            .navigationTitle(title)
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button(action: close) { Label(store.t("Cancelar"), systemImage: "xmark") }
                }
                if let silent {
                    ToolbarItem(placement: .primaryAction) {
                        Button { silent.wrappedValue.toggle() } label: {
                            Image(systemName: silent.wrappedValue ? "bell.slash" : "bell")
                        }
                        .accessibilityLabel(store.t("Send without sound"))
                        .accessibilityAddTraits(silent.wrappedValue ? .isSelected : [])
                    }
                }
            }
        }
        .tint(theme.strong)
        .presentationDetents([.height(silent == nil ? 570 : 630), .large])
        .environment(\.locale, store.language.isEmpty ? .current : Locale(identifier: store.language))
    }
}

@available(iOS 17.0, *)
struct TGFormatDateSheet: View {
    let store: TGStore
    let conversation: TGConversation
    @Environment(\.tgTheme) private var theme
    let start: Int
    let end: Int
    let close: () -> Void
    @State private var date = Date()
    @State private var draft = ""
    @State private var previous: TGFormattedDate?

    var body: some View {
        TGDatePanel(store: store, title: store.t("Date"), date: $date, earliest: Date(timeIntervalSince1970: 0), close: close) {
            Button {
                let timestamp = Int(date.timeIntervalSince1970)
                guard previous?.date != date else { return close() }
                let flags = previous?.flags ?? 0
                apply(String(timestamp) + (flags == 0 ? "" : ":" + String(flags)))
            } label: {
                Text(store.t(previous == nil ? "Add date" : "Guardar")).frame(maxWidth: .infinity)
            }
            .buttonStyle(.borderedProminent).controlSize(.large).buttonBorderShape(.capsule)
            .foregroundStyle(theme.background)
            if let previous {
                // Reapplying the same entity toggles it off without clearing unrelated styles.
                Button(store.t("Remove date"), role: .destructive) {
                    apply(previous.flags == 0 ? String(Int(previous.date.timeIntervalSince1970)) : previous.id)
                }
            }
        }
        .onAppear {
            draft = conversation.composerText
            let existing = conversation.composerFormats.first { $0.style == "date" && $0.start == start && $0.end == end }
            previous = existing.flatMap { TGFormattedDate($0.argument) }
            if let previous {
                date = min(previous.date, TGFormattedDate.latest)
            } else if start >= 0, end <= draft.utf16.count, start < end,
                      let detector = try? NSDataDetector(types: NSTextCheckingResult.CheckingType.date.rawValue),
                      let match = detector.firstMatch(in: draft, range: NSRange(location: start, length: end - start)),
                      let suggestion = match.date, suggestion.timeIntervalSince1970 > 0, suggestion <= TGFormattedDate.latest {
                date = suggestion
            }
        }
    }

    private func apply(_ value: String) {
        guard conversation.composerText == draft else { return close() }
        if conversation.format("date", start: start, end: end, argument: value) { close() }
    }
}

@available(iOS 17.0, *)
struct TGReminderSheet: View {
    let store: TGStore
    let close: () -> Void
    let submit: (Date, Int, Bool) async throws -> Void
    @Environment(\.tgTheme) private var theme
    private let earliest: Date
    @State private var date: Date
    @State private var silent = false
    @State private var days = 0
    @State private var busy = false
    @State private var error: String?
    @State private var premium: Bool?
    private static let intervals = [(0, "Never"), (1, "Every day"), (7, "Every week"), (14, "Every two weeks"),
                                    (30, "Every month"), (91, "Every three months"), (182, "Every six months"), (365, "Every year")]

    init(store: TGStore, initial: Date?, close: @escaping () -> Void,
         submit: @escaping (Date, Int, Bool) async throws -> Void) {
        self.store = store
        self.close = close
        self.submit = submit
        let now = Date()
        earliest = now.addingTimeInterval(16)
        let suggested = initial.flatMap { $0 > now.addingTimeInterval(16) ? $0 : nil } ?? now.addingTimeInterval(300)
        _date = State(initialValue: min(suggested, TGFormattedDate.latest))
    }

    var body: some View {
        TGDatePanel(store: store, title: store.t("Reminder"), date: $date, earliest: earliest, close: close, silent: $silent) {
            HStack {
                Text(store.t("Repeat"))
                Spacer()
                Picker(store.t("Repeat"), selection: $days) {
                    ForEach(Self.intervals, id: \.0) { option in Text(store.t(option.1)).tag(option.0) }
                }
                .labelsHidden()
            }
            if days != 0 && premium == false {
                Text(store.t("Repeating reminders require Telegram Premium.")).font(.footnote)
            }
            if let error { Text(error).font(.footnote).foregroundStyle(.red) }
            Button {
                busy = true
                error = nil
                Task {
                    defer { busy = false }
                    guard date.timeIntervalSinceNow > 15 else { error = store.t("Choose a later time."); return }
                    do {
                        try await submit(date, days * 86400, silent)
                        close()
                    } catch { self.error = store.failureText(error) }
                }
            } label: {
                let label = date.formatted(Date.FormatStyle(date: .abbreviated, time: .shortened)
                    .locale(store.language.isEmpty ? .current : Locale(identifier: store.language)))
                Text(store.t("Remind {date}").replacingOccurrences(of: "{date}", with: label)).frame(maxWidth: .infinity)
            }
            .buttonStyle(.borderedProminent).controlSize(.large).buttonBorderShape(.capsule)
            .foregroundStyle(theme.background)
            .disabled(days != 0 && premium == false)
        }
        .disabled(busy)
        .interactiveDismissDisabled(busy)
        .task(id: days != 0) {
            guard days != 0, premium == nil, let owner = store.account else { return }
            // If status cannot be checked, let the server make the final decision.
            if let reply = try? await store.client.bound(to: owner).premium(), store.account == owner {
                premium = reply["premium"]?.bool
            }
        }
    }
}

@available(iOS 17.0, *)
struct TGMessageDateActions: View {
    let store: TGStore
    let conversation: TGConversation
    let messageID: Int64
    let value: TGFormattedDate
    @Environment(\.dismiss) private var dismiss
    @State private var calendar = false
    @State private var reminder = false

    var body: some View {
        let locale = store.language.isEmpty ? Locale.current : Locale(identifier: store.language)
        let full = value.display(locale, full: true) ?? ""
        VStack(alignment: .leading, spacing: 0) {
            Text(full).font(.footnote).foregroundStyle(.secondary).padding(.vertical, 10)
            Divider()
            if conversation.message(messageID)?.protected == false {
                action("Copy date", "doc.on.doc") {
                    guard conversation.message(messageID)?.protected == false else { return }
                    UIPasteboard.general.string = full
                    store.toast = store.t("Date copied to clipboard.")
                    dismiss()
                }
            }
            action("Add to calendar", "calendar") { calendar = true }
            if let owner = store.account, let peer = conversation.peer, conversation.message(messageID)?.protected == false {
                action("Create a reminder", "bell") { reminder = true }
                    .sheet(isPresented: $reminder, onDismiss: { dismiss() }) {
                        TGReminderSheet(store: store, initial: value.date, close: { reminder = false }) { date, period, silent in
                            guard store.account == owner, conversation.peer == peer,
                                  conversation.message(messageID)?.protected == false else { throw TGClientError.core(store.t("Error")) }
                            _ = try await store.client.bound(to: owner).call("date_reminder", [
                                "peer": .number(Double(peer)), "message": .string(String(messageID)),
                                "when": .string(String(Int(date.timeIntervalSince1970))), "account": .string(owner),
                                "repeat_period": .number(Double(period)), "silent": .bool(silent)
                            ])
                            if store.account == owner { store.toast = store.t("You created a reminder in Saved Messages.") }
                        }
                    }
            }
        }
        .padding(.horizontal, 16).padding(.vertical, 4)
        .frame(idealWidth: 280)
        .sheet(isPresented: $calendar, onDismiss: { dismiss() }) {
            TGDateEventEditor(date: value.date, close: { calendar = false }).ignoresSafeArea()
        }
    }

    private func action(_ text: String, _ symbol: String, run: @escaping () -> Void) -> some View {
        Button(action: run) {
            Label(store.t(text), systemImage: symbol).frame(maxWidth: .infinity, minHeight: 44, alignment: .leading)
                .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
    }
}

/// iOS 17's system editor lets the user review, save or cancel without calendar read access.
@available(iOS 17.0, *)
private struct TGDateEventEditor: UIViewControllerRepresentable {
    let date: Date
    let close: () -> Void

    final class Coordinator: NSObject, EKEventEditViewDelegate {
        let close: () -> Void
        init(close: @escaping () -> Void) { self.close = close }

        func eventEditViewController(_ controller: EKEventEditViewController, didCompleteWith action: EKEventEditViewAction) {
            close()
        }
    }

    func makeCoordinator() -> Coordinator { Coordinator(close: close) }
    func makeUIViewController(context: Context) -> EKEventEditViewController {
        let controller = EKEventEditViewController()
        let store = EKEventStore()
        let event = EKEvent(eventStore: store)
        event.startDate = date
        event.endDate = date.addingTimeInterval(3600)
        controller.eventStore = store
        controller.event = event
        controller.editViewDelegate = context.coordinator
        return controller
    }

    func updateUIViewController(_ controller: EKEventEditViewController, context: Context) {}
}
