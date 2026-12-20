"""Desktop list and pattern regression tests. No account or network is used."""
import gzip
from pathlib import Path
import tempfile
import tkinter as tk
from tkinter import ttk
from types import SimpleNamespace as NS
import unittest
from unittest.mock import Mock, patch

from PIL import Image

from tg_ascii import default_avatar
from tg_ascii.pattern_editor import PatternEditor, variant
from tg_ascii.preferences import Preferences
from tg_ascii.row_emoji import RowEmoji, paint_pins
from tg_ascii.wallpaper_render import render_wallpaper


class ListAppearance(unittest.TestCase):
    def test_bookmark_is_decoupled_from_the_user_photo(self):
        image = default_avatar.render(7, 'A', 80, saved=True)
        self.assertEqual(image.getpixel((40, 35)), (255, 255, 255, 255))
        self.assertEqual(image.getpixel((0, 0))[3], 0)
        self.assertLess(image.getpixel((40, 54))[0], 128)
        self.assertEqual(image.tobytes(), default_avatar.render(143, 'B', 80, 2, saved=True).tobytes())

    def test_new_switches_are_independent_and_persistent(self):
        with tempfile.TemporaryDirectory() as folder:
            prefs = Preferences(folder)
            self.assertTrue(prefs.values['peer_colors'])
            self.assertFalse(prefs.values['pinned_background'])
            prefs.save({'peer_colors': False, 'pinned_background': True})
            restored = Preferences(folder).values
            self.assertFalse(restored['peer_colors'])
            self.assertTrue(restored['pinned_background'])

    def test_pins_preserve_the_other_tags_and_bot_button_stays_in_its_account(self):
        root = tk.Tk()
        self.addCleanup(root.destroy)
        root.withdraw()
        tree = ttk.Treeview(root, show='tree')
        tree.insert('', 'end', iid='1', text='A', tags=('other',))
        tree.insert('', 'end', iid='2', text='B')
        paint_pins(tree, {'1'}, {'theme': 'dark'})
        self.assertEqual(tree.item('1', 'tags'), ('tg_pinned', 'other'))
        paint_pins(tree, {'2'}, {'theme': 'light'})
        self.assertEqual(tree.item('1', 'tags'), ('other',))
        self.assertEqual(tree.item('2', 'tags'), ('tg_pinned',))
        app, entity = NS(ui_account='a'), NS(bot=True, bot_has_main_app=True, username='bot')
        overlay = RowEmoji(app, tree)
        self.assertGreater(overlay.set_apps({'2': entity}, 205), 30)
        overlay.place_app('2', (0, 60, 220, 60))
        open_app = Mock()
        with patch.dict('sys.modules', {'tg_ascii.bot_apps': NS(open_bot_app=open_app)}):
            overlay.buttons['2'].invoke()
            app.ui_account = 'b'
            overlay.buttons['2'].invoke()
            open_app.assert_called_once_with(app, entity)

    def test_editor_leaves_the_catalogue_intact_and_releases_a_pending_draw(self):
        root = tk.Tk()
        self.addCleanup(root.destroy)
        root.withdraw()
        window = tk.Toplevel(root)
        window.withdraw()
        record = NS(settings=NS(background_color=0xff0000, intensity=20, rotation=45))
        app = NS(ui_account='a', service=NS(backend=object()))
        editor = PatternEditor(app, window, window, ttk.Label(window), ttk.Button(window), record, '', Mock())
        editor.colored.set(True)
        editor.invert()
        self.assertEqual(editor.intensity.get(), -20)
        editor.resize(True)
        self.assertEqual(len(editor.colors), 2)
        self.assertEqual(str(editor.apply.cget('state')), 'disabled')
        window.destroy()
        self.assertTrue(editor.jobs.closed)
        self.assertEqual(record.settings.intensity, 20)
        self.assertFalse(hasattr(record.settings, 'second_background_color'))

    def test_svg_and_bitmap_patterns_have_a_black_background_and_tinted_cutout(self):
        from importlib.util import find_spec
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            mask = Image.new('RGBA', (120, 120), (0, 0, 0, 0))
            mask.paste('black', (60, 0, 120, 120))
            mask.save(folder / 'mask.png')
            forms = [('mask.png', 'image/png')]
            if find_spec('resvg_py'):
                path = b'<svg xmlns="http://www.w3.org/2000/svg" width="120" height="120"><path d="M60 0 H120 V120 H60 Z"/></svg>'
                (folder / 'mask.tgv').write_bytes(gzip.compress(path))
                forms.append(('mask.tgv', 'application/x-tgwallpattern'))
            for filename, mime in forms:
                source = NS(document=NS(mime_type=mime), pattern=True, settings=None)
                edited = variant(source, [0x00d058], 0, -50)
                target = render_wallpaper(edited, folder / filename, folder / 'output.jpg', (120, 120))
                self.assertIsNone(source.settings)
                with Image.open(target) as img:
                    self.assertEqual(img.getpixel((10, 60)), (0, 0, 0))
                    self.assertTrue(all(abs(a - b) <= 2 for a, b in zip(img.getpixel((100, 60)), (0, 104, 44))))
