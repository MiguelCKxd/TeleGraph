"""5.1.1 (2): TeleGraph on a Mac (the iPhone and iPad app on Apple silicon, from TestFlight).

Measured with the preview built for the Mac (native/ios/Preview with tools/native_preview.py) and Instruments' Time
Profiler: with a chat open, a third of the main thread went to the pointer. Every move of the mouse, and every frame of
a scroll under a still pointer, hit-tested the whole chat for the hover highlights of the bubbles, the reactions and the
list's rows, which a Mac does not even draw. These tests keep what was changed from coming back, and check that an
iPhone and an iPad keep exactly what they had.
"""
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
IOS = ROOT / 'native' / 'ios' / 'App'


def read(name):
    return (IOS / name).read_text('utf-8')


def sources():
    return {path.name: path.read_text('utf-8') for path in sorted(IOS.glob('*.swift'))}


def block(text, start, end):
    """The text between `start` and the next `end` after it."""
    at = text.index(start)
    return text[at:text.index(end, at + len(start))]


class OneFlagForTheMac(unittest.TestCase):
    def test_the_flag(self):
        wide = read('TGWide.swift')
        self.assertIn('static let running = ProcessInfo.processInfo.isiOSAppOnMac || '
                      'ProcessInfo.processInfo.isMacCatalystApp', wide)
        # The right click's places use the same one.
        self.assertIn('static var enabled: Bool { TGMac.running }', read('TGMessageMenu.swift'))
        for name, text in sources().items():
            if name != 'TGWide.swift':
                self.assertNotIn('isiOSAppOnMac', text, name)


class NoPointerEffectsOnAMac(unittest.TestCase):
    def test_hover_highlights_go_through_one_modifier(self):
        for name, text in sources().items():
            if name == 'TGWide.swift':
                continue
            self.assertNotIn('.hoverEffect(', text, name)
            self.assertNotIn('contentShape(.hoverEffect', text, name)

    def test_iphone_and_ipad_keep_the_highlight(self):
        wide = read('TGWide.swift')
        self.assertIn('if TGMac.running { self } else { hoverEffect(.highlight) }', wide)
        self.assertIn('if TGMac.running { self } else { contentShape(.hoverEffect, shape).hoverEffect(.highlight) }', wide)

    def test_where_it_is_used(self):
        self.assertIn('.tgHoverHighlight()\n            .plainRow(theme)', read('TGChatListView.swift'))
        chat = read('TGChatView.swift')
        self.assertEqual(chat.count('.tgHoverHighlight()'), 2)  # the bubble and a reaction
        modern = read('TGModernChatView.swift')
        self.assertIn('.tgHoverHighlight(Capsule())', modern)
        self.assertIn('.tgHoverHighlight()\n        .onTapGesture(count: 2, perform: quickReact)', modern)


class FocusDoesNotRedrawScreens(unittest.TestCase):
    """A Mac window goes inactive each time another window is clicked and active again when it comes back."""

    def test_big_views_do_not_read_the_scene_phase(self):
        for name in ('TGChatView.swift', 'TGModernChatView.swift', 'TGWindowsViews.swift', 'TGWallpaperViews.swift'):
            self.assertNotIn('@Environment(\\.scenePhase)', read(name), name)
            self.assertIn('.tgOnScenePhase {', read(name), name)

    def test_the_watch_reads_it_alone(self):
        wide = read('TGWide.swift')
        watch = block(wide, 'struct TGScenePhaseWatch: View {', '\n}\n')
        self.assertIn('@Environment(\\.scenePhase) private var phase', watch)
        self.assertIn('Color.clear', watch)
        self.assertIn('.onChange(of: phase) { _, now in changed(now) }', watch)
        self.assertIn('background { TGScenePhaseWatch(changed: changed) }', wide)

    def test_same_actions_as_before(self):
        chat = read('TGChatView.swift')
        self.assertIn('.tgOnScenePhase { phase in\n            if phase != .active { messageMenu.dismiss(); '
                      'conversation.flushDraft() } else { conversation.refreshPinnedSoon() }', chat)
        scope = block(chat, 'struct TGChatAudioScope: ViewModifier {', 'static func next(')
        self.assertIn('guard phase == .background else { return }\n                video.cancel()\n'
                      '                if audio.round { audio.stop() }', scope)
        self.assertIn('if phase != .active { messageMenu.dismiss(); conversation.flushDraft() } else '
                      '{ conversation.refreshPinnedSoon() }', read('TGModernChatView.swift'))
        self.assertEqual(read('TGWindowsViews.swift').count(
            '.tgOnScenePhase { next in if next != .active { Task { await windows.flushDrafts() } } }'), 2)
        self.assertIn('.tgOnScenePhase { now in\n            if now == .background { tilt.pause() } else if moving '
                      '{ tilt.start() }', read('TGWallpaperViews.swift'))


class LoopsRestBehindOtherWindows(unittest.TestCase):
    def test_rule(self):
        self.assertIn('static func plays(in phase: ScenePhase) -> Bool { running ? phase == .active : '
                      'phase != .background }', read('TGWide.swift'))

    def test_stickers_and_emoji_follow_it(self):
        self.assertIn('let source = TGMac.plays(in: phase) && !theme.reduceMotion', read('TGStickerMotion.swift'))
        self.assertIn('!theme.reduceMotion && TGMac.plays(in: phase)', read('TGInlineEmoji.swift'))
        for name in ('TGStickerMotion.swift', 'TGInlineEmoji.swift'):
            self.assertNotIn('phase != .background', read(name), name)


class RightClickRegistry(unittest.TestCase):
    def test_moving_places_do_not_walk_the_windows(self):
        menu = read('TGMessageMenu.swift')
        targets = menu.split('private struct TGSecondaryClickTarget:', 1)[1]
        self.assertNotIn('.onGeometryChange', targets)
        self.assertNotIn('connectedScenes', targets)
        self.assertIn('window === owner', targets)
        self.assertIn('view.area(at: location, in: window)', targets)
        self.assertIn('guard !windows.contains(window)', targets)


class ReturnSendsOnAMac(unittest.TestCase):
    def test_only_on_a_mac(self):
        rich = read('TGRichText.swift')
        self.assertIn('send: TGMac.running ? send : nil)', rich)
        self.assertIn('.modifier(TGReturnSends(send: TGMac.running ? send : nil))', rich)
        modifier = block(rich, 'struct TGReturnSends: ViewModifier {', '\n}\n')
        self.assertIn('if let send {', modifier)
        self.assertIn('content.onKeyPress(.return, phases: .down)', modifier)
        self.assertIn('!TGFirstResponder.composing()', modifier)
        self.assertIn('return .ignored', modifier)

    def test_modifiers_add_a_line(self):
        rich = read('TGRichText.swift')
        self.assertIn('modifiers.subtracting([.capsLock, .numericPad, .function]).isEmpty', rich)
        self.assertIn('flags.subtracting([.alphaShift, .numericPad]).isEmpty', rich)

    def test_the_emoji_field(self):
        emoji = read('TGInlineEmoji.swift')
        presses = block(emoji, 'override func pressesBegan(', 'super.pressesBegan(presses, with: event)')
        self.assertIn('let send, markedTextRange == nil', presses)
        self.assertIn('key.keyCode == .keyboardReturnOrEnter || key.keyCode == .keypadEnter', presses)
        self.assertIn('TGReturnKey.sends(key.modifierFlags)', presses)
        self.assertIn('view.send = send', emoji)
        # The photo editor's caption keeps Return for its lines.
        self.assertNotIn('send:', block(read('TGPhotoTools.swift'), 'TGEmojiField(', '\n'))

    def test_both_composers_send_like_their_button(self):
        for name in ('TGChatView.swift', 'TGModernChatView.swift'):
            text = read(name)
            self.assertIn('send: returnSends)', text, name)
            helper = block(text, 'private func returnSends() {', '\n    }\n')
            self.assertIn('guard conversation.canSubmit, conversation.editing != nil || conversation.slowLeft() <= 0',
                          helper, name)
            self.assertIn('Task { await conversation.submit() }', helper, name)


class MacKeys(unittest.TestCase):
    def test_arrows_and_control_tab(self):
        keys = block(read('TGWide.swift'), 'private struct TGHomeKeys: View {', 'private var rows: [TGChat]')
        mac = keys[keys.index('if TGMac.running {'):]
        self.assertIn('.keyboardShortcut(.upArrow, modifiers: [])', mac)
        self.assertIn('.keyboardShortcut(.downArrow, modifiers: [])', mac)
        self.assertIn('.keyboardShortcut(.tab, modifiers: [.control, .shift])', mac)
        self.assertIn('.keyboardShortcut(.tab, modifiers: .control)', mac)
        # What 5.1 already answered stays for every device.
        for shortcut in ('.keyboardShortcut("f", modifiers: .command)', '.keyboardShortcut("n", modifiers: .command)',
                         '.keyboardShortcut(.escape, modifiers: [])',
                         '.keyboardShortcut(.upArrow, modifiers: .option)'):
            self.assertIn(shortcut, keys[:keys.index('if TGMac.running {')])


if __name__ == '__main__':
    unittest.main()
