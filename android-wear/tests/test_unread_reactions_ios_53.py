"""Run the actual viewport coordinator with a synthetic actor, without a network or an account."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

APP = Path(__file__).resolve().parents[1] / 'native' / 'ios' / 'App'


class UnreadReactions(unittest.TestCase):
    @unittest.skipUnless(sys.platform == 'darwin' and shutil.which('swiftc'), 'Requires Swift and Combine')
    def test_batch_deduplication_cancellation_and_retry(self):
        view = (APP / 'TGChatView.swift').read_text()
        viewport = view[view.index('@MainActor private final class TGReactionViewport:'):
                        view.index('@available(iOS 17.0, *)\nprivate struct TGReactionViewportKey:')]
        program = '''
import Foundation
import Combine

@MainActor final class TGConversation {
    enum ReactionRead { case next, seen, all }
    var calls: [(ReactionRead, Set<Int64>)] = []
    func readReactions(_ action: ReactionRead, ids: Set<Int64>) async {
        if !Task.isCancelled { calls.append((action, ids)) }
    }
}
''' + viewport + '''
@main struct Runner {
    @MainActor static func main() async {
        let c = TGConversation(), marker = TGReactionViewport()
        let a = UUID(), b = UUID(), second = UUID()
        func settle() async { while marker.busy { await Task.yield() } }
        marker.update(a, 42)
        marker.update(b, 61)
        marker.update(second, 42)
        marker.update(a, nil)
        marker.submit(.seen, to: c)
        marker.submit(.seen, to: c)
        await settle()
        precondition(c.calls.count == 1 && c.calls[0].1 == [42, 61])
        marker.submit(.seen, to: c)
        await settle()
        precondition(c.calls.count == 1)
        marker.update(second, nil)
        marker.update(second, 42)
        marker.submit(.seen, to: c)
        await settle()
        precondition(c.calls.count == 2 && c.calls[1].1 == [42])
        marker.submit(.all, to: c)
        marker.stop()
        await Task.yield()
        precondition(c.calls.count == 2 && !marker.busy)
        marker.submit(.next, to: c)
        await settle()
        precondition(c.calls.count == 3 && c.calls.last!.0 == .next)
    }
}
'''
        with tempfile.TemporaryDirectory() as work:
            runner = Path(work) / 'runner.swift'
            runner.write_text(program)
            executable = Path(work) / 'runner'
            subprocess.run(['swiftc', '-parse-as-library', '-swift-version', '6', runner, '-o', executable], check=True)
            subprocess.run([executable], check=True)
