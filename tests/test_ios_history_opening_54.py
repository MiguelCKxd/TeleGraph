"""Empty local snapshots await the real history. Retrying never changes the preview's read policy."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

APP = Path(__file__).resolve().parents[1] / "native/ios/App"


class Opening(unittest.TestCase):
    def test_live_and_cached_pages_in_both_layouts(self):
        conversation = (APP / "TGConversation.swift").read_text()
        self.assertIn('case "history_error":', conversation)
        self.assertIn('if topic == nil && !historyReady', conversation)
        self.assertIn('let openedAt = openingRevision', conversation)
        self.assertIn('read: previewing ? .bool(false) : nil', conversation)
        for file in ("TGChatView.swift", "TGModernChatView.swift"):
            text = (APP / file).read_text()
            self.assertIn("!conversation.loading && conversation.firstPage == .ready", text)
            # Do not inline the large attachment tuple back into each modifier.
            self.assertIn("let words = TGBubbleSection", text)
            self.assertIn("let preview = TGBubbleSection", text)

    @unittest.skipUnless(shutil.which("swiftc"), "Requires Swift")
    def test_retry_ownership_and_cancellation(self):
        chat = (APP / "TGConversation.swift").read_text()
        start = chat.index("    func retryFirstPage()")
        methods = chat[start:chat.index("    func recoverFirstPage", start)]
        model = """
import Foundation
final class Chat {
    enum FirstPage { case ready, waiting, retry }
    enum Stage { case ready, loading }
    var stage = Stage.ready, firstPage = FirstPage.waiting
    var loading = false, historyReady = false, locked = false, preview = true
    var store: Chat { self }
    var peer: Int64? = 27, account: String? = "A", currentAccount = "A"
    var topic: Int?, discussion: Int?, messages: [Int] = []
    var composeSession = UUID(), loadTask: Task<Void, Never>?, cacheRecovery: Task<Void, Never>?
    var attempts = 0
    func current(_ id: Int64, _ owner: String) -> Bool { owner == currentAccount && id == peer }
    func loadOpening(_ id: Int64, account: String, topic: Int?, previewing: Bool) {
        precondition(id == 27 && account == "A" && previewing)
        attempts += 1
    }
""" + methods + """
}
let c = Chat()
c.allowFirstPageRetry(session: UUID())
precondition(c.firstPage == .waiting)
c.historyReady = true
c.allowFirstPageRetry(session: c.composeSession)
precondition(c.firstPage == .waiting)
c.historyReady = false
c.allowFirstPageRetry(session: c.composeSession)
precondition(c.firstPage == .retry)
c.locked = true
c.retryFirstPage()
c.locked = false
c.currentAccount = "B"
c.retryFirstPage()
c.currentAccount = "A"
c.messages = [123]
c.retryFirstPage()
precondition(c.attempts == 0)
c.messages = []
c.retryFirstPage()
c.retryFirstPage()
precondition(c.attempts == 1 && c.loading && c.firstPage == .ready)
"""
        with tempfile.TemporaryDirectory() as work:
            exe = Path(work) / "retry"
            subprocess.run(["swiftc", "-swift-version", "6", "-", "-o", str(exe)], input=model, text=True, check=True)
            subprocess.run([exe], cwd=work, check=True)
