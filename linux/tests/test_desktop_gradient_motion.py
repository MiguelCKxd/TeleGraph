"""Private Tk fixtures. Exercise both master and per-gradient motion controls."""
import gc
import tkinter as tk
from pathlib import Path
from tempfile import TemporaryDirectory
from tkinter import ttk
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

from PIL import Image

from tg_ascii.appearance import _animate_surfaces, app_palette, configure_shapes, gradient_surface
from tg_ascii.chat_separators import configure_chat_separators, rule_image
from tg_ascii.color_gradients import MOTION_ROLES, moving, moving_line
from tg_ascii.contact_appearance import save_contact_preferences
from tg_ascii.gradient_controls import GradientControls, GradientMotionDraft
from tg_ascii.gradient_motion import _Clock, _paint_bands, reset_canvas
from tg_ascii.incoming_layer import IncomingLayer, _animate_incoming
from tg_ascii.interface_store import appearance
from tg_ascii.preferences import Preferences
from tg_ascii.scrolling import FlowFrame
from tg_ascii.visual_effects import canvas_text


def tearDownModule():
    gc.collect()


COLORS = ('#ee0000', '#0000ee', '#bbbb00', '#117722')


class MotionTests(TestCase):
    def setUp(self):
        self.home = TemporaryDirectory()
        self.addCleanup(self.home.cleanup)
        self.prefs = Preferences(Path(self.home.name))

    def test_roundtrip_defaults_exceptions_reduction_and_clear(self):
        prefs = self.prefs
        self.assertFalse(any(moving(prefs.values, role) for role in MOTION_ROLES))
        prefs.save({role + '_end_color': COLORS[0] for role in MOTION_ROLES})
        for global_switch in (True, False):
            prefs.save({'animate_color_stops': global_switch})
            self.assertEqual(prefs.values['color_motion_exceptions'], '')
            prefs.save({'color_motion_exceptions': 'p:separator_color,s:bubble_out_color,p:separator_color,invalid'})
            restored = appearance(Preferences(Path(self.home.name)).values)
            self.assertEqual(restored['color_motion_exceptions'], 'p:separator_color,s:bubble_out_color')
            for role in MOTION_ROLES:
                self.assertEqual(moving(restored, role), global_switch != (role in ('separator', 'bubble_out')))
                self.assertFalse(moving(dict(restored, reduce_animations=True), role))
        prefs.save({'bubble_out_end_color': ''})
        self.assertEqual(prefs.values['color_motion_exceptions'], 'p:separator_color')
        for bad in (None, {}, False, 'x' * 4097, 's:accent_color,../../..'):
            prefs.save({'color_motion_exceptions': bad})
            self.assertFalse(moving(prefs.values, 'bubble_in'))

    def test_contact_window_cannot_mutate_another_role(self):
        self.prefs.save({'panel_end_color': COLORS[0], 'color_motion_exceptions': 'p:panel_color'})
        save_contact_preferences(SimpleNamespace(preferences=self.prefs),
                                 {'contact_background_end_color': COLORS[1],
                                  'color_motion_exceptions': 'c:contact_background,p:divider_color'})
        self.assertEqual(self.prefs.values['color_motion_exceptions'], 'c:contact_background,p:panel_color')
        save_contact_preferences(SimpleNamespace(preferences=self.prefs), {})
        self.assertEqual(self.prefs.values['color_motion_exceptions'], 'p:panel_color')

    def test_mirror_cycle_and_dots_leave_gaps_and_alpha_stable(self):
        row = moving_line(COLORS, 301, 0)
        self.assertEqual(moving_line(COLORS, 301, 1).tobytes(), row.tobytes())
        self.assertEqual(moving_line(COLORS, 301, .5).getpixel((0, 0)), row.getpixel((300, 0)))
        values = dict(separator_color=COLORS[0], separator_end_color=COLORS[-1], separator_inset=4)
        start, end = [rule_image(values, '#aaaaaa', phase=p) for p in (0, .5)]
        self.assertEqual(start.getchannel('A').tobytes(), end.getchannel('A').tobytes())
        self.assertNotEqual(start.getpixel((4, 0)), end.getpixel((4, 0)))

    def test_one_timer_skips_inactive_windows_and_respects_the_os(self):
        root, paint = Mock(), Mock()
        clock = _Clock(root)
        clock.change(root, 'first', paint)
        clock.change(root, 'second', paint)
        self.assertEqual(root.after.call_count, 1)
        with patch('tg_ascii.transitions.system_reduces_motion', return_value=True):
            clock.tick()
            paint.assert_not_called()
        with patch('tg_ascii.transitions.system_reduces_motion', return_value=False):
            root.tk.call.return_value = ''
            clock.tick()
            paint.assert_not_called()
            root.tk.call.return_value = '.'
            clock.tick()
            self.assertEqual(paint.call_count, 2)
        clock.change(root, 'first', None)
        clock.change(root, 'second', None)
        self.assertIsNone(clock.timer)


class NativeMotionTests(TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        self.addCleanup(self.root.destroy)

    def test_draft_switches_reset_and_do_not_discard_contact_changes(self):
        values = {'color_motion_exceptions': 's:bubble_in_color', 'bubble_in_end_color': COLORS[0]}
        draft = GradientMotionDraft(self.root, values)
        picker = GradientControls(FlowFrame(self.root), {}, values, 'bubble_in', lambda: COLORS[1], motion=draft)
        self.assertTrue(picker.animated.get())
        self.assertFalse(picker.animate.flow_hidden)
        picker.animate.invoke()
        self.assertFalse(picker.animated.get())
        self.assertEqual(draft.read({'color_motion_exceptions': 'c:contact_background'})['color_motion_exceptions'],
                         'c:contact_background')
        draft.global_switch.set(True)
        draft.apply_to_all()
        self.assertTrue(picker.animated.get())
        picker.animate.invoke()
        self.assertEqual(draft.read(values)['color_motion_exceptions'], 's:bubble_in_color')
        picker.clear.invoke()
        self.assertTrue(picker.animate.flow_hidden)
        self.assertEqual(draft.read(values)['color_motion_exceptions'], '')

    def test_clock_reuses_button_photos_and_stops_cleanly(self):
        root = self.root
        style = ttk.Style(root)
        style.theme_use('clam')
        values = dict(button_radius=9, button_border_width=3, button_shadow_size=2,
                      accent_color=COLORS[0], accent_end_color=COLORS[-1],
                      button_border_end_color=COLORS[2], button_shadow_end_color=COLORS[3],
                      separator_end_color=COLORS[2])
        for active in (False, True, False):
            values['animate_color_stops'] = active
            configure_shapes(root, style, values, app_palette(values))
            configure_chat_separators(root, style, values, '#000000')
            photo = root._shape_photos['button', 'accent', 'normal', False]
            pixel = root.tk.call(str(photo), 'get', 65, 65)
            if active:
                self.assertEqual(set(root._tg_ramp_clock.jobs[root]), {'shapes', 'separator'})
                _animate_surfaces(root, .5)
                self.assertEqual(photo, same)
                self.assertNotEqual(root.tk.call(str(photo), 'get', 65, 65), original)
            elif hasattr(root, '_tg_ramp_clock'):
                self.assertEqual(pixel, original)
                self.assertIsNone(root._tg_ramp_clock.timer)
            else:
                same, original = photo, pixel

    def test_no_geometry_tag_or_offscreen_changes_on_a_real_canvas(self):
        view = tk.Canvas(self.root, width=320, height=160)
        view.winfo_width = lambda: 320
        view.winfo_height = lambda: 160
        self.root._shape_values = dict(text_underline_size=2, text_underline_color=COLORS[0],
                                       text_underline_end_color=COLORS[1], animate_color_stops=True)
        for y in (0, 800):
            gradient_surface(view, 8, y+5, 210, 80, {'stops': COLORS}, 12, 'msg', 1, animate=True)
            canvas_text(view, 30, y+30, text='Example', tags='msg')
        items = view.find_all()
        geometry = [(view.coords(it), view.gettags(it)) for it in items]
        before = {it: view.itemcget(it, 'fill') for it in items}
        _paint_bands(view, .5)
        self.assertEqual(geometry, [(view.coords(it), view.gettags(it)) for it in view.find_all()])
        changed = [it for it in items if before[it] != view.itemcget(it, 'fill')]
        self.assertTrue(changed)
        self.assertTrue(any(view.type(it) == 'line' for it in changed))
        self.assertTrue(all(view.bbox(it)[1] < 160 for it in changed))
        view.delete('all')
        view._tg_ramp_check = 0
        self.assertIs(_paint_bands(view, .2), False)

    def test_reset_a_hidden_preview_cancels_even_the_last_timer(self):
        canvas = tk.Canvas(self.root)
        gradient_surface(canvas, 0, 0, 320, 128, {'stops': COLORS}, animate=True)
        self.assertIsNotNone(self.root._tg_ramp_clock.timer)
        reset_canvas(canvas)
        self.assertFalse(canvas._tg_ramp_items)
        self.assertIsNone(self.root._tg_ramp_clock.timer)

    def test_adaptive_bubbles_reuse_tiles_without_fetching_the_wallpaper(self):
        view = tk.Canvas(self.root, width=320, height=160)
        layer = view._incoming = IncomingLayer()
        view.app = SimpleNamespace(preferences=SimpleNamespace(values={'animate_color_stops': True}))
        view._wallpaper_key = ('chat', 'fake', 0, 320, 160)
        item = view.create_image(0, 0, anchor='nw')
        layer.source = Image.new('RGB', (32, 16), 'black'), (32, 16)
        layer.radius = 12
        layer.rows = [(80, item, 0, 0, 150, 80, COLORS, False, False)]
        layer.draw(view, view._wallpaper_key)
        photo = layer.photos[item]
        before = view.tk.call(str(photo), 'get', 16, 20)
        _animate_incoming(view, .5)
        self.assertIs(layer.photos[item], photo)
        self.assertNotEqual(before, view.tk.call(str(photo), 'get', 16, 20))
        view.app.preferences.values['reduce_animations'] = True
        self.assertIs(_animate_incoming(view, .6), False)
