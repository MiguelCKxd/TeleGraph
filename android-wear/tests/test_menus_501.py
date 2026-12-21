"""5.0.1: menus in Moderno follow Material 3 on Android and the HIG on iOS; Clásico keeps its own marks."""
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
ANDROID = ROOT / 'native/android/App'
IOS = ROOT / 'native/ios/App'


def read(path):
    return path.read_text(encoding='utf-8')


class AndroidMenus(unittest.TestCase):
    def test_disabled_rows_are_dimmed_through_material_item_colours(self):
        item = read(ANDROID / 'TGModernChatList.kt')
        item = item[item.index('fun TGModernMenuItem('):item.index('fun TGModernMaterial(')]
        self.assertIn('MenuDefaults.itemColors(', item)
        self.assertIn('disabledTextColor = theme.text.copy(alpha = 0.38f)', item)

    def test_dividers_and_icons_reach_every_dropdown(self):
        popup = read(ANDROID / 'TGModernChatView.kt')
        self.assertIn('if (item.dividerBefore && index > 0) HorizontalDivider', popup)
        plain = read(ANDROID / 'TGSystemMenus.kt')
        plain = plain[plain.index('fun BoxScope.TGPlainDropdown('):]
        self.assertIn('if (option.dividerBefore && index > 0) HorizontalDivider', plain)
        self.assertIn('if (theme.modern) TGModernMaterial(menu) else menu()', plain)

    def test_message_menu_keeps_the_5_0_order(self):
        # Miguel preferred the 5.0 order: «Eliminar» among the tools, before Select.
        menu = read(ANDROID / 'TGModernChatView.kt')
        self.assertLess(menu.index('item(store.t("Eliminar"), Icons.Filled.Delete, danger = true) {'),
                        menu.index('item(store.t("Select"), Icons.Filled.CheckCircle'))
        # 5.0.1.1: and as compact as 5.0, with no line before Select.
        self.assertNotIn('item(store.t("Select"), Icons.Filled.CheckCircle, dividerBefore = true)', menu)

    def test_tab_bar_mirrors_in_rtl_and_offers_its_menu_to_talkback(self):
        tabs = read(ANDROID / 'TGTabs.kt')
        self.assertIn('tabs[if (rtl) tabs.size - 1 - slot else slot]', tabs)
        self.assertIn('onLongClick(store.t("More options")) { hold(tab); true }', tabs)

    def test_classic_keeps_its_text_marks(self):
        devices = read(ANDROID / 'TGDevicesViews.kt')
        self.assertIn('(if (on && !modern) "✓ " else "")', devices)
        self.assertIn('trailingIcon = if (on && modern)', devices)


class IOSMenus(unittest.TestCase):
    def test_message_menu_keeps_the_5_0_order(self):
        menu = read(IOS / 'TGMessageMenu.swift')
        self.assertIn('else if item.separate { selection.append(action) } else { commands.append(action) }', menu)
        self.assertNotIn('destructive.append(action)', menu)

    def test_a_press_released_before_the_menu_leaves_nothing_lifted(self):
        menu = read(IOS / 'TGMessageMenu.swift')
        self.assertIn('guard let self, let menu, self.native === menu, !menu.displayed else { return }', menu)
        self.assertIn('menu.displayed = true', menu)

    def test_mute_durations_are_a_submenu_where_menus_can_nest(self):
        modern = read(IOS / 'TGModern.swift')
        self.assertIn('if nested && !chat.muted {', modern)
        overlay = modern.split('TGChatPeekOverlay(store:', 1)[1].split('.confirmationDialog', 1)[0]
        self.assertIn('menu(chat, nested: true)', overlay)
        self.assertIn('Menu { muteDurations(chat) } label:', modern)

    def test_modern_tab_bar_offers_the_tab_actions_before_ios_26(self):
        wide = read(IOS / 'TGWide.swift')
        bar = wide[wide.index('private var modernBar: some View'):wide.index('private func drop(dragging')]
        self.assertIn('.confirmationDialog(held.map', bar)
        self.assertIn('.accessibilityAction(named: store.t("More options")) { open(tab) }', wide)


if __name__ == '__main__':
    unittest.main()
