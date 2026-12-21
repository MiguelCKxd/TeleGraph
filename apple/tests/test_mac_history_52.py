"""Regressions for Mac window navigation and reading across a prepended page."""
from pathlib import Path
import unittest

APP = Path(__file__).resolve().parents[1] / 'native' / 'ios' / 'App'


def source(name):
    return (APP / (name + '.swift')).read_text(encoding='utf-8')


class MacNavigation(unittest.TestCase):
    def test_pins_change_the_toolbar_without_replacing_the_list(self):
        surface = source('TGListSurface').split('struct TGListNavigationSurface:', 1)[1].split('struct TGFolderPill:', 1)[0]
        self.assertIn('.toolbarBackground(visibility, for: .navigationBar)', surface)
        self.assertEqual(surface.split('func body(content:', 1)[1].count('content'), 1)
        self.assertIn('pins || theme.presentation.telegramBlur', surface)
        self.assertNotIn('presentation.topGradient', surface)

    def test_mac_keeps_the_tab_controller_when_search_moves_out(self):
        stacks = source('TGWide')
        host = stacks.split('private var systemHost: Bool {', 1)[1].split('}', 1)[0]
        self.assertNotIn('tabSearch', host)
        self.assertIn('tabs.count <= TGTab.systemRoom', host)
        self.assertIn('systemTabs && store.listOptions.tabSearch', stacks)
        self.assertIn('if !systemTabs { ZStack(alignment: .bottom)', stacks)
        self.assertIn('if #available(iOS 26.0, *), systemHost {', stacks)
        self.assertIn('!systemTabs || barHidden || !router.atRoot', stacks)

    def test_old_response_cannot_restore_an_anchor_after_a_jump_or_account_change(self):
        page = source('TGConversation').split('func older(beforeInsert:', 1)[1].split('public func newer()', 1)[0]
        pause = page.index('await beforeInsert()')
        check = page.index('guard current(peer, account, place: location), session == composeSession, revision == focusRevision', pause)
        capture = page.index('willPrepend(first, earliest)', check)
        install = page.index('messages = Self.merge(page, messages)', capture)
        self.assertIn('earliest < first, messages.first?.id == first', page[check:capture])
        self.assertNotIn('await ', page[check:install])

    def test_restore_occurs_after_changing_indices_and_only_on_mac_at_rest(self):
        chat = source('TGChatView')
        change = chat.split('.onChange(of: conversation.messages.first?.id)', 1)[1].split('.onChange(of: lines.last?.id)', 1)[0]
        self.assertIn('if TGMac.running, let anchor = motion.anchor', change)
        self.assertIn('anchor.first == previous, anchor.earliest == current', change)
        self.assertIn('!motion.scrolling, !going, !atBottom', change)
        self.assertIn('proxy.scrollTo(conversation.rows.rowID(anchor.visible), anchor: anchor.point)', change)
        self.assertLess(change.index('motion.anchor = nil'), change.index('proxy.scrollTo('))
        self.assertIn('guard #unavailable(iOS 18.0)', change)
        self.assertIn('!motion.scrolling, !going, !atBottom, let top = visible.ids.min()', chat)

    def test_partially_visible_video_does_not_push_the_page_down(self):
        chat = source('TGChatView')
        menu = source('TGMessageMenu')
        self.assertIn('menuHost.readingAnchor(visible.ids)', chat)
        self.assertIn('target?.id ?? top, target?.point ?? .top', chat)
        self.assertIn('frame.minY >= viewport.minY, frame.maxY <= viewport.maxY', menu)
        self.assertIn('(frame.minY - viewport.minY) / (viewport.height - frame.height)', menu)
        self.assertIn('viewport.height > frame.height', menu)
