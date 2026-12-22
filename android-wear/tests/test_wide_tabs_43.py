"""4.3, point 20: the dual view uses the system Liquid Glass tab bar too."""
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
WIDE = (ROOT / 'native/ios/App/TGWide.swift').read_text(encoding='utf-8')


class DualViewUsesSystemTabs(unittest.TestCase):
    def test_list_column_uses_the_system_tab_view(self):
        self.assertIn('systemTabView(wide: router.wide)', WIDE)
        self.assertIn('private func systemTabView(wide: Bool = false)', WIDE)
        self.assertIn('wide ? $router.side : $router.path', WIDE)

    def test_column_bar_sits_at_the_foot(self):
        # A regular-width iPad would put the system tabs at the top as a pill.
        self.assertIn('TGTabBarMenus(count: min(TGTab.systemRoom, tabs.count + (systemSearch ? 1 : 0)), '
                      'compact: wide, badge: systemCounter)', ' '.join(WIDE.split()))
        self.assertIn('traitOverrides.horizontalSizeClass = .compact', WIDE)
        # Reading an override that was never set throws, so it is checked with contains.
        self.assertIn('traitOverrides.contains(UITraitHorizontalSizeClass.self)', WIDE)

    def test_column_keeps_the_status_bar_inset(self):
        self.assertIn('.safeAreaPadding(.top, router.wide ? tgWindowTop() : 0)', WIDE)
        self.assertIn('func tgWindowTop() -> CGFloat', WIDE)

    def test_old_floating_bar_only_without_system_tabs(self):
        self.assertIn('if #available(iOS 26.0, *), systemTabs { return false }', WIDE)


if __name__ == '__main__':
    unittest.main()
