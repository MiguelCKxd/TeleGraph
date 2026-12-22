"""Synthetic desktop gradients, with no network, clipboard or user data."""
import gc
from pathlib import Path
from tempfile import TemporaryDirectory
import tkinter as tk
from tkinter import ttk
from unittest import TestCase
from unittest.mock import Mock, patch

from PIL import Image, ImageColor

from tg_ascii.appearance import _bands, _surface_image, app_palette, configure_shapes
from tg_ascii.chat_separators import rule_image
from tg_ascii.color_gradients import (
    ROLES, SURFACES, _light, gradient_line, gradients, paint_colors, stop_keys, stops,
)
from tg_ascii.contact_appearance import CONTACT_DEFAULTS
from tg_ascii.custom_icon import icon_image
from tg_ascii.gradient_controls import GradientControls
from tg_ascii.incoming_layer import visible_tile
from tg_ascii.interface_store import appearance
from tg_ascii.preferences import Preferences
from tg_ascii.scrolling import FlowFrame
from tg_ascii.visual_effects import EffectSettings, canvas_text


COLORS = ('#ff0000', '#00ff00', '#0000ff', '#ffff00')


def values(role):
    return dict(zip((role + '_color', *stop_keys(role)), COLORS))


def tearDownModule():
    gc.collect()  # Release test Tk interpreters on their owning thread.


class ColorStops(TestCase):
    def test_prefs_and_design_roundtrip_including_legacy_and_invalid_stops(self):
        with TemporaryDirectory() as path:
            prefs = Preferences(root=Path(path))
            prefs.save({'accent_color': '#ff0000', 'accent_end_color': '#ffff00'})
            self.assertEqual(stops(prefs.values, 'accent', ''), (COLORS[0], COLORS[-1]))
            for role in (*ROLES, *SURFACES):
                prefs.save(values(role))
            saved = appearance(Preferences(root=path).values)
            for role in (*ROLES, *SURFACES):
                self.assertEqual(stops(saved, role, ''), COLORS)
                keys = stop_keys(role)
                self.assertFalse(stops({**saved, keys[-1]: ''}, role, '#ffffff'))
                for bad in (None, {}, [], '#fff', 'url(a)', '#123456;'):
                    self.assertFalse(Preferences.validated({keys[0]: bad})[keys[0]])
            self.assertTrue(set(stop_keys('contact_background')) <= CONTACT_DEFAULTS.keys())
            self.assertTrue(set(stop_keys('contact_accent')) <= CONTACT_DEFAULTS.keys())
            self.assertEqual(app_palette(saved)['strong'], COLORS[0])

    def test_one_contrasting_ink_along_all_three_segments(self):
        for role in ROLES:
            selected = values(role)
            paint = gradients(selected)[role]
            tinted = paint_colors(paint)
            self.assertEqual(len(tinted), 4)
            self.assertTrue(set(tinted) <= set(_bands(*tinted)))
            self.assertLessEqual(len(_bands(*tinted)), 32)
            line = gradient_line(tinted, 766)
            for x in range(line.width):
                brightness = _light(line.getpixel((x, 0))) + .05
                ratio = brightness / .05 if paint['ink'] == '#000000' else 1.05 / brightness
                self.assertGreaterEqual(ratio, 4.5)
            self.assertEqual(selected, values(role))

    def test_wallpaper_blending_includes_both_middle_stops_and_clips_to_viewport(self):
        field = Image.new('RGB', (32, 32), 'black')
        result = visible_tile(field, (0, 0, 301, 50, 50), (0, -1000, 301, 500000), COLORS, 0)
        self.assertEqual(result.size, (301, 50))
        for i, color in enumerate(COLORS):
            blended = tuple(int(c*.9) for c in ImageColor.getrgb(color))
            self.assertEqual(result.getpixel((i*100, 25)), blended)

    def test_chat_dots_preserve_alpha_inset_and_endpoint_across_widths(self):
        options = dict(values('separator'), separator_intensity=40, separator_inset=9)
        for width in (100, 280, 550):
            line = rule_image(options, '#000000', width)
            self.assertEqual(line.getpixel((8, 0))[-1], 0)
            for i, color in enumerate(COLORS):
                x = 9 + i*(width-10)//3
                self.assertEqual(line.getpixel((x, 0)), (*ImageColor.getrgb(color), 102))
                self.assertEqual(line.getpixel((x+1, 0))[-1], 0)

    def test_icon_follows_angle_and_keeps_all_four_stops(self):
        photo = Image.new('RGBA', (2, 2))
        for angle in (0, 90):
            with icon_image(photo, shape='square', size=256, fill='gradient', first=COLORS[0],
                            middle=COLORS[1:3], second=COLORS[3], angle=angle) as result:
                for i, color in enumerate(COLORS):
                    position = (i*85, 0) if not angle else (0, i*85)
                    self.assertEqual(result.getpixel(position), (*ImageColor.getrgb(color), 255))

    def test_control_fill_border_and_shadow_have_independent_pixels(self):
        result = _surface_image(3, 'black', 'black', 'black', 7, 9, 'black',
                                gradient=COLORS, border_stops=COLORS[::-1], shadow_stops=COLORS)
        self.assertGreater(result.getpixel((69, 100))[1], 240)
        self.assertGreater(result.getpixel((69, 4))[2], 240)
        self.assertGreater(result.getpixel((138, 202))[2], 80)


class GradientControlsTests(TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        self.addCleanup(self.root.destroy)

    def test_deferred_picker_add_edit_remove_clear_cancel_no_extra_stops(self):
        row = FlowFrame(self.root)
        fields, changed = {}, Mock()
        picker = GradientControls(row, fields, {}, 'bubble_in', lambda: COLORS[0], changed)
        with patch('tg_ascii.app_dialogs.colorchooser.askcolor', return_value=(None, None)):
            picker.choose.invoke()
            changed.assert_not_called()
        for i in range(1, 4):
            with patch('tg_ascii.app_dialogs.colorchooser.askcolor', return_value=(None, COLORS[i])):
                (picker.choose if i == 1 else picker.more).invoke()
            self.assertEqual(picker.colors(), list(COLORS[1:i+1]))
        self.assertTrue(picker.more.flow_hidden)
        with patch('tg_ascii.app_dialogs.colorchooser.askcolor', return_value=(None, '#123456')):
            picker.buttons[0].invoke()
        self.assertEqual(picker.colors(), ['#123456', COLORS[2], COLORS[3]])
        picker.less.invoke()
        self.assertEqual(picker.colors(), ['#123456', COLORS[2]])
        picker.clear.invoke()
        self.assertFalse(any(field.get() for field in fields.values()))
        self.assertTrue(all(b.flow_hidden for b in picker.buttons))
        self.assertEqual(changed.call_count, 6)

    def test_all_intermediate_changes_refresh_painted_pixels_without_new_elements(self):
        style = ttk.Style(self.root)
        style.theme_use('clam')
        prefs = {**values('panel'), **values('accent'), **values('background')}
        configure_shapes(self.root, style, prefs, app_palette(prefs))
        photos = dict(self.root._shape_photos)
        key = ('button', 'accent', 'normal', False)
        photo = photos[key]
        def pixel():
            return self.root.tk.call(str(photo), 'get', 70, 90)
        before = pixel()
        prefs['accent_mid_color'] = '#ff00ff'
        configure_shapes(self.root, style, prefs, app_palette(prefs))
        self.assertNotEqual(before, pixel())
        self.assertEqual(photos, self.root._shape_photos)

    def test_underline_uses_native_hit_targets_with_bounded_items(self):
        prefs = {**values('text_underline'), 'text_underline_size': 3}
        effects = EffectSettings(self.root, prefs)
        self.assertEqual(stops(effects.read_values(), 'text_underline', ''), COLORS)
        self.root._shape_values = prefs
        view = tk.Canvas(self.root)
        item = canvas_text(view, 8, 12, text='Example', tags='message')
        lines = [obj for obj in view.find_withtag('message') if view.type(obj) == 'line']
        self.assertIn(item, view.find_withtag('message'))
        self.assertTrue(4 <= len(lines) <= 10)
        self.assertTrue(set(COLORS) <= {view.itemcget(obj, 'fill') for obj in lines})
