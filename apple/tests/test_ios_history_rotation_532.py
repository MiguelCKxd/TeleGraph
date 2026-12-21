"""Reading positions during iOS history reflow, independent of stored Telegram data."""
from pathlib import Path
import shutil
import subprocess
import sys
import unittest


APP = Path(__file__).resolve().parents[1] / 'native/ios/App'


class HistoryRotation(unittest.TestCase):
    @unittest.skipUnless(shutil.which('swift') and sys.platform == 'darwin', 'Swift and CoreGraphics required')
    def test_round_trip_with_partial_media_insets_and_bounds(self):
        source = (APP / 'TGConversation.swift').read_text()
        model = source[source.index('    struct ReadingPoint:'):source.index('    var readingPoint:')]
        program = 'import Foundation\nimport CoreGraphics\n' + model + r'''
func rect(_ y: CGFloat, _ height: CGFloat) -> CGRect {
    CGRect(x: 0, y: y, width: 300, height: height)
}
let upright = rect(300, 620)
let landscape = rect(400, 208)
for (row, resized) in [(rect(224, 800), rect(260, 1000)), (rect(600, 32), rect(608, 44)),
                       (rect(298, 307), rect(284, 115)), (rect(608, 110), rect(530, 235))] {
    let point = ReadingPoint.capture(1234, frame: row, viewport: upright, width: 402, focus: 7)!
    let changed = point.offset(frame: resized, viewport: landscape, current: 320, minimum: -80, maximum: 2000)
    let moved = landscape.offsetBy(dx: 0, dy: changed - 320)
    let back = ReadingPoint.capture(1234, frame: resized, viewport: moved, width: 730, focus: 7)!
    let original = back.offset(frame: row, viewport: upright, current: 138, minimum: -162, maximum: 2000)
    precondition(abs(original - 138) < 0.001 && back.id == 1234 && back.focus == 7)
    precondition(back.offset(frame: rect(-400, 10), viewport: upright, current: 0, minimum: -20, maximum: 100) == -20)
    precondition(back.offset(frame: rect(1600, 10), viewport: upright, current: 0, minimum: -20, maximum: 100) == 100)
    precondition(back.offset(frame: rect(1600, 10), viewport: upright, current: 0, minimum: -20, maximum: -100) == -20)
}
for invisible in [rect(-400, 100), rect(620, 0), rect(1200, 100)] {
    precondition(ReadingPoint.capture(4, frame: invisible, viewport: upright, width: 402, focus: 0) == nil)
}
'''
        result = subprocess.run(['swift', '-'], input=program, text=True, capture_output=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr[:1000])

    def test_rotation_never_survives_chat_change_or_user_navigation(self):
        conversation = (APP / 'TGConversation.swift').read_text()
        chat = (APP / 'TGChatView.swift').read_text()
        self.assertIn('readingPoint = nil', conversation.split('private func reset() {', 1)[1].split('}', 1)[0])
        restore = chat.split('private func restorePosition(', 1)[1].split('rememberPosition()', 1)[0]
        for guard in ['!Task.isCancelled', 'conversation.readingPoint == point', 'point.focus',
                      'conversation.message(id) != nil', '!moving', '!gliding', '!going', '!fetchingLatest']:
            self.assertIn(guard, restore)
        self.assertIn('conversation.readingPoint = nil', chat.split('moving: { active in', 1)[1].split('} else', 1)[0])
        self.assertIn('motion.session == conversation.readingSession', restore)
        self.assertIn('conversation.readingPoint?.focus != conversation.focusRevision', chat)

    def test_only_a_pane_transfer_defers_the_final_close(self):
        wide = (APP / 'TGWide.swift').read_text()
        hold = wide.split('struct TGConversationHold:', 1)[1].split('.onChange(of: target)', 1)[0]
        self.assertIn('appearanceLayout = layout?.layoutRevision', hold)
        self.assertIn('appearanceLayout != layout.layoutRevision', hold)
        self.assertIn('conversation.readingSession == session, Self.holders[key] == nil', hold)
        self.assertIn('else if !covered { close() }', hold)

    def test_outgoing_gradient_uses_current_workspace_bounds_after_rotation(self):
        drawing = (APP / 'TGChatThemeViews.swift').read_text().split('private struct TGMessageGradient:', 1)[1]
        drawing = drawing.split('struct TGChatThemeViews:', 1)[0]
        self.assertIn(r'@Environment(\.tgBubbleViewport)', drawing)
        self.assertIn('screenWide && !menuPreview', drawing)
        self.assertNotIn('UIApplication.shared.connectedScenes', drawing)
        workspace = (APP / 'TGWindowsViews.swift').read_text()
        self.assertIn(r'.environment(\.tgBubbleViewport,', workspace)
        self.assertIn('geo.size.width + geo.safeAreaInsets.leading + geo.safeAreaInsets.trailing', workspace)
        self.assertIn('geo.size.height + geo.safeAreaInsets.top + geo.safeAreaInsets.bottom', workspace)

    def test_rotation_view_is_transient_and_scoped_to_the_current_list(self):
        chat = (APP / 'TGChatView.swift').read_text()
        block = chat.split('private struct TGHistoryTransition:', 1)[1].split('/// 5.1:', 1)[0]
        self.assertIn('list.window === window', block)
        self.assertIn('!list.isTracking, !list.isDecelerating', block)
        self.assertIn('!UIAccessibility.isReduceMotionEnabled', block)
        self.assertLess(block.index('list.snapshotView('), block.index('list.alpha = 0'))
        self.assertIn('self.page === page', block)
        self.assertIn('if !accepted { finish() }', block)
        self.assertIn('history.alpha = 1', block)
        self.assertIn('page?.removeFromSuperview()', block)
        self.assertIn('finish()', block.split('override func viewWillDisappear', 1)[1].split('}', 1)[0])
        self.assertIn('observer.finish()', block.split('static func dismantleUIViewController', 1)[1])
        for operation in ['window.snapshotView', 'UIImage', 'FileManager', 'UserDefaults', 'Task.sleep']:
            self.assertNotIn(operation, block)

    def test_pane_transfer_is_bound_to_the_visible_account_and_route(self):
        wide = (APP / 'TGWide.swift').read_text()
        bridge = wide.split('private struct TGPaneTransfer:', 1)[1].split('/// The home', 1)[0]
        self.assertIn('config.changesColumns(size.width)', bridge)
        self.assertIn('case .chat, .topic', bridge)
        self.assertIn('!UIAccessibility.isReduceMotionEnabled', bridge)
        self.assertIn('home.window === window', bridge)
        self.assertIn('intersection(home.bounds)', bridge)
        self.assertIn('owner: store.locked ? nil : store.account', wide)
        self.assertIn('bridge.config?.owner != owner || bridge.config?.route != route', bridge)
        self.assertIn('UIApplication.willResignActiveNotification', bridge)
        self.assertIn('if !accepted { finish() }', bridge)
        self.assertIn('self.page === page', bridge)
        self.assertIn('page?.removeFromSuperview()', bridge)
        self.assertIn('bridge.finish()', bridge.split('static func dismantleUIViewController', 1)[1])
        for operation in ['window.snapshotView', 'UIImage', 'FileManager', 'UserDefaults', 'Task.sleep']:
            self.assertNotIn(operation, bridge)
