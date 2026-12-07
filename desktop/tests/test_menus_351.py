"""3.5.1 (point 12): app menus follow the screen size."""
import unittest

from tg_ascii.app_dialogs import menu_limits, menu_position


class MenuSize351Tests(unittest.TestCase):
    def test_limits_grow_with_the_screen_within_bounds(self):
        small, laptop, monitor = menu_limits(1024, 640), menu_limits(1440, 900), menu_limits(3840, 2160)
        self.assertEqual(small, (348, 460))
        self.assertLess(small[1], laptop[1])
        self.assertEqual(monitor, (640, 960))
        self.assertEqual(menu_limits(600, 300), (300, 320))

    def test_menu_opens_upwards_when_the_control_is_near_the_bottom(self):
        # Control at y 820–850 on a 900 px screen: a 300 px menu does not fit below it.
        self.assertEqual(menu_position(100, 850, 320, 300, 1440, 900, anchor_top=820), (100, 520))
        # Enough room below: unchanged.
        self.assertEqual(menu_position(100, 300, 320, 300, 1440, 900, anchor_top=270), (100, 300))

    def test_menu_stays_on_screen(self):
        self.assertEqual(menu_position(1400, 880, 320, 300, 1440, 900), (1120, 600))
        self.assertEqual(menu_position(-5, -5, 320, 300, 1440, 900), (0, 0))
        # Taller than the space above the control: kept on screen instead.
        self.assertEqual(menu_position(10, 500, 320, 800, 1440, 900, anchor_top=470), (10, 100))


if __name__ == '__main__':
    unittest.main()
