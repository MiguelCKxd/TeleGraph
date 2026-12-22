import AppIntents
import Foundation

@available(iOS 17.0, *)
struct TGOpenHomeIconIntent: AppIntent {
    static var title: LocalizedStringResource { "TeleGraph Icon" }
    static var openAppWhenRun: Bool { true }
    @available(iOS 26.0, *)
    static var supportedModes: IntentModes { .foreground(.immediate) }
    static var authenticationPolicy: IntentAuthenticationPolicy { .requiresLocalDeviceAuthentication }

    @Parameter(title: "ID") var iconID: String

    @MainActor func perform() async throws -> some IntentResult {
        guard let id = UUID(uuidString: iconID.trimmingCharacters(in: .whitespacesAndNewlines)) else {
            throw CocoaError(.fileReadInvalidFileName)
        }
        try TGHomeIconLibrary.shared.activate(id)
        return .result()
    }
}

@available(iOS 17.0, *)
@MainActor
extension TGStore {
    /// The main foreground scene retries after launch, unlock and the initial account choice.
    /// No secondary chat window consumes the routing request and no session is created here.
    func followHomeIcon() {
        guard started, client.windowAccount == nil, !locked, !accounts.isEmpty, !busy, chosen == nil,
              stage == .chooseAccount || stage == .ready,
              let request = TGHomeIconLibrary.shared.take() else { return }
        let requested = request == "__last__" ? account ?? accounts.first(where: \.current)?.key : request
        guard let key = requested, key != account || stage == .chooseAccount,
              let target = accounts.first(where: { $0.key == key && $0.userID != nil }) else { return }
        let currentRevision = revision
        Task { [weak self] in
            guard let self, self.revision == currentRevision, !self.locked, self.chosen == nil,
                  self.accounts.contains(where: { $0.key == key && $0.userID == target.userID }) else { return }
            if self.stage == .chooseAccount {
                await self.choose(target, ask: self.settings["ask_account_startup"]?.bool != false)
            } else if self.stage == .ready {
                await self.select(target)
            }
        }
    }
}

extension TGNativeRoot {
    @objc(takeHomeIconAccount)
    public static func takeHomeIconAccount() -> String? { TGHomeIconLibrary.shared.take() }

    @objc(setHomeIconListener:)
    public static func setHomeIconListener(_ listener: @escaping () -> Void) {
        TGHomeIconLibrary.shared.setListener(listener)
    }

    @objc(forgetHomeIconAccount:)
    public static func forgetHomeIconAccount(_ account: String) {
        TGHomeIconLibrary.shared.forget(account)
    }
}
