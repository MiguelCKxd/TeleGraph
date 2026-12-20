"""List regressions specific to SwiftUI, including UIKit's detached search item."""
import pathlib
import unittest

APP = pathlib.Path(__file__).resolve().parents[1] / 'native' / 'ios' / 'App'


def source(name):
    return (APP / (name + '.swift')).read_text(encoding='utf-8')


class AppleList521(unittest.TestCase):
    def test_attachment_size_is_the_tag_font_size_in_both_designs(self):
        tags = source('TGChatListView').split('struct TGFolderTags:', 1)[1].split('struct TGFolderCount:', 1)[0]
        self.assertIn('modern ? (11 * theme.listText).rounded() : theme.em * 0.75', tags)
        self.assertIn('.font(.system(size: points, weight: .semibold))', tags)
        self.assertEqual(tags.count('emoji: folder.emoji, glyphSize: points'), 2)
        self.assertIn('glyphSize: glyphSize', source('TGInlineEmoji'))
        self.assertIn(r'.environment(\.defaultMinListRowHeight, 1)', source('TGModern'))
        self.assertIn('if merged["list_avatar_size"] != nil { merged["avatar_size"] = .number(0) }', source('TGSettings'))

    def test_the_first_row_and_search_share_the_same_scroll_coordinates(self):
        modern = source('TGModern')
        self.assertIn('List {\n            if !searchPresented {\n                TGListSearchRow', modern)
        self.assertIn('.listSectionSpacing(0)', modern)
        self.assertIn('TGListSearchField(prompt: store.t("Buscar")', modern)
        for file in ('TGModern', 'TGChatListView'):
            view = source(file)
            self.assertIn('TGPinUnderlay(edge: pinEdge.start)', view)
            self.assertEqual(view.count('TGPinStartMarker(edge: pinEdge.start)'), 2)  # archive or first pin
        edge = source('TGListSurface')
        self.assertIn('proxy.frame(in: .named(TGPinMarker.space)).minY', edge)
        self.assertIn('guard top != nil || current == id', edge)

    def test_overflow_offers_a_native_more_tab_or_the_existing_editor(self):
        settings = source('TGSettings')
        for action in ('custom', 'more', 'choose'):
            self.assertIn(f'TGSettingOption(value: "{action}"', settings)
        self.assertIn('option.value == "choose" { show(.tabOrder)', settings)
        self.assertIn('show(.choose(overflowChoices(warning: true)))', settings)
        self.assertIn('if overflows { warning = true } else { save() }', source('TGSettingsViews'))
        self.assertIn('if systemSearch { openListSearch() }', source('TGWide'))

    def test_optional_header_actions_are_saved_together(self):
        editor = source('TGListHeader')
        self.assertIn('TGHeaderAction.parse(store.listOptions.headerRight, excluding: first)', editor)
        self.assertIn('left = []; right = []', editor)
        for side in ('left', 'right'):
            self.assertIn(f'"header_{side}": .string({side}.map(', editor)
        for file in ('TGModern', 'TGChatListView'):
            self.assertEqual(source(file).count('TGHeaderButtons(header: header'), 2)
        self.assertIn('await stories.stage(file)', editor)
        self.assertNotIn('publishStory(', editor)
