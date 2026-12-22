"""The custom Chats counter uses its own paint. System tabs keep SwiftUI's badge."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


APP = Path(__file__).resolve().parents[1] / 'native/ios/App'


def read(name):
    return (APP / (name + '.swift')).read_text(encoding='utf-8')


def section(text, start, end):
    return text[text.index(start):text.index(end, text.index(start))]


class ChatsCounter(unittest.TestCase):
    def test_system_badge_is_scoped_to_the_chats_item_and_has_solid_pickers(self):
        wide = read('TGWide')
        bridge = section(wide, 'private func applyBadge()', 'private let press =')
        self.assertIn('items[badge.index].title == badge.title', bridge)
        self.assertIn('item.badgeColor =', bridge)
        self.assertIn('item.setBadgeTextAttributes(', bridge)
        self.assertNotIn('.badgeValue =', bridge)
        self.assertNotIn('.appearance()', bridge)
        self.assertNotIn('subviews', bridge)
        self.assertIn('background: digitsOnly ? .clear : look.tabBadgeColor', wide)
        settings = read('TGSettings')
        self.assertIn('!systemBar || $0 == .auto || $0 == .number', settings)
        self.assertIn('.colour(key: "b:tab_badge_color"', settings)
        self.assertIn('.colour(key: "b:tab_badge_text_color"', settings)
        self.assertIn('chosen.isEmpty ? [] : [chosen] + gradient.dropFirst()', settings)

    def test_both_custom_layouts_keep_accessibility_and_the_system_badge(self):
        wide = read('TGWide')
        self.assertIn('.badge(tab == .chats ? unread : 0)', wide)
        self.assertEqual(wide.count('.accessibilityValue(count(tab) ?? "")'), 2)
        for flag in ['true', 'false']:
            self.assertIn('counter(count, modern: ' + flag + ')', wide)
        counter = section(wide, '@ViewBuilder private func counter(', 'private func tap(_ tab:')
        self.assertIn('case .auto where !modern:', counter)
        self.assertIn('case .auto, .capsule:', counter)
        self.assertIn('case .square, .rounded:', counter)
        self.assertNotIn('.background', section(counter, 'case .number:', 'case .auto where'))
        theme = read('TGTheme')
        for key in ['tab_badge_color', 'tab_badge_text_color']:
            self.assertIn('style("p:' + key + '"', theme)
            self.assertIn('colour("' + key + '"', read('TGSettings'))
        self.assertIn('if !digitsOnly', read('TGSettings'))

    @unittest.skipUnless(sys.platform == 'darwin' and shutil.which('swiftc'), 'SwiftUI required')
    def test_real_presentation_parser_and_counts(self):
        theme = read('TGTheme')
        program = '''
import Foundation
import struct SwiftUI.LongPressGesture
import enum SwiftUI.TextAlignment
import struct SwiftUI.Alignment
import struct SwiftUI.HorizontalAlignment
import enum SwiftUI.LayoutDirection
import AppKit
public struct Color: Sendable, Equatable { let hex: String }
''' + section(read('../TGClient'), 'public enum JSONValue:', 'public enum TGClientError') + section(
            read('TGSettings'), 'public struct TGSettingOption:', '/// This choice belongs') + section(
            read('TGMessageTools'), 'struct TGTranslationTarget:', '/// A sheet raised') + section(
            theme, 'enum TGGestureSetting:', '@available(iOS') + section(
            theme, 'enum TGAlignedElement:', '@available(iOS') + '''
enum TGTab { case chats, news, calls }
struct Bar {
    let unread: Int
''' + section(read('TGWide'), 'private func count(_ tab:', '@ViewBuilder private func counter(') + '''
    func check(_ expected: String?) {
        precondition(count(.chats) == expected)
        precondition(count(.news) == nil && count(.calls) == nil)
    }
}
@main struct Tests {
    static func main() {
        let baseline = TGPresentation()
        precondition(baseline.tabBadgeShape == .auto && baseline.tabBadgeColor == nil)
        precondition(TGPresentation(["tab_badge_shape": "unknown"]).tabBadgeShape == .auto)
        for shape in TGPresentation.TabBadgeShape.allCases {
            let state = TGPresentation(["tab_badge_shape": .string(shape.rawValue),
                "tab_badge_color":"#B42490", "tab_badge_text_color":"#FFFF11", "badge_color":"#2188CC"])
            precondition(state.tabBadgeColor?.hex == "#B42490")
            precondition(state.tabBadgeTextColor?.hex == "#FFFF11")
            precondition(state.badgeColor?.hex == "#2188CC")
            precondition(state.tabBadgeShape == shape)
        }
        Bar(unread: -1).check(nil)
        Bar(unread: 0).check(nil)
        Bar(unread: 1).check("1")
        Bar(unread: 99).check("99")
        Bar(unread: 100).check("99+")
    }
}
'''
        with tempfile.TemporaryDirectory() as work:
            source = Path(work) / 'Badge.swift'
            binary = Path(work) / 'badge'
            source.write_text(program, encoding='utf-8')
            subprocess.run(['swiftc', '-parse-as-library', '-swift-version', '6', source, '-o', binary],
                           check=True, timeout=90)
            subprocess.run([binary], check=True, timeout=10)
