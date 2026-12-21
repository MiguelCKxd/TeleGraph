"""Desktop incoming surfaces use the viewport wallpaper without changing message geometry."""
import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory
import tkinter as tk
from types import SimpleNamespace as NS
from unittest import TestCase
from unittest.mock import Mock

from PIL import Image
from tg_ascii.backend import Message
from tg_ascii.bubbles import BubbleView
from tg_ascii.incoming_controls import _set, choice, enabled, switch
from tg_ascii.incoming_field import load_field, save_fill, source_fill, wallpaper_fill
from tg_ascii.incoming_layer import IncomingLayer, visible_tile
from tg_ascii.interface_background import canvas_background, pin_canvas_background
from tg_ascii.preferences import Preferences


class DesktopIncomingTests(TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.addCleanup(load_field.cache_clear)
        self.folder = Path(directory.name)
        self.app = NS(preferences=Preferences(self.folder), ui_account='a', active=1, demo=False,
                      render_messages=Mock(), service=Mock(), wallpapers={})
        self.app.preferences.save({'bubbles': True, 'animated_emoji': False})
        self.app._active_chat_theme = (('a', 1), dict(emoticon='🍀'))

    def test_inheritance_is_local_and_isolated_for_each_account(self):
        app = self.app
        self.assertFalse(enabled(app))
        _set(app, 'theme', '🍀', True)
        self.assertTrue(enabled(app))
        _set(app, 'chat', 1, False)
        del app._chat_theme_overrides
        self.assertFalse(enabled(app))
        _set(app, 'chat', 1, None)
        self.assertTrue(enabled(app))
        app.ui_account = 'b'
        app._active_chat_theme = (('b', 1), dict(emoticon='🍀'))
        self.assertFalse(enabled(app))
        app.preferences.save({'adaptive_incoming': True})
        app.preferences = Preferences(self.folder)
        self.assertTrue(enabled(app))
        app.preferences.save({'theme': 'light'})
        self.assertFalse(enabled(app))
        app.preferences.save({'theme': 'dark', 'bubbles': False})
        self.assertFalse(enabled(app))
        self.assertFalse(app.service.mock_calls)

    def test_local_wallpaper_retains_its_underlying_stops_only(self):
        app = self.app
        fill = wallpaper_fill(NS(pattern=True, settings=NS(background_color=0xff0000,
            second_background_color=0x44aa33, intensity=-100, rotation=45)))
        path = self.folder / 'example.jpg'
        Image.new('RGB', (90, 120), 'black').save(path)
        unchanged = path.read_bytes()
        app.wallpapers['a:1'] = str(path)
        save_fill(app.wallpapers, 'a:1', fill)
        stops = source_fill(app, {}, str(path))
        field, extent = load_field(path, 1, stops)
        self.assertEqual(extent, (90, 120))
        self.assertGreater(field.getpixel((99, 0))[0], 245)
        self.assertEqual(unchanged, path.read_bytes())
        save_fill(app.wallpapers, 'a:1', None)
        self.assertIsNone(source_fill(app, {}, str(path)))
        self.assertIsNone(wallpaper_fill(NS(document=True, pattern=False)))

    def test_long_rows_never_allocate_more_than_the_viewport(self):
        field = Image.new('RGB', (64, 64), 'red')
        rect = (20, -50000, 330, 100000)
        tile = visible_tile(field, (0, 0, 600, 450, 450), rect, ('#000000', '#0000ff'), 10)
        self.assertEqual(tile.size, (330, 450))
        self.assertEqual(tile.getpixel((0, 123))[:3], (25, 0, 0))
        self.assertGreater(tile.getpixel((329, 123))[2], 225)
        self.assertEqual(tile.getpixel((0, 0))[3], 255)

    def test_late_field_is_discarded_on_window_close_or_account_or_chat_change(self):
        app = self.app
        app.wallpaper_path = self.folder / 'example.jpg'
        pending = []
        def delayed(operation, ready, failed):
            operation.close()
            pending.append(ready)
        app.worker = NS(submit=delayed)
        for key, value in (('ui_account', 'b'), ('active', 42), ('closed', True)):
            app.ui_account, app.active, app.closed = 'a', 1, False
            layer = IncomingLayer()
            layer.rows = [object()]
            layer.draw = Mock()
            canvas = NS(app=app, _incoming=layer, _wallpaper_key=('chat', str(app.wallpaper_path), 1, 200, 300),
                        winfo_exists=lambda: True, find_withtag=lambda _: (5,))
            layer.update(canvas)
            setattr(app, key, value)
            pending.pop()((Image.new('RGB', (1, 1), 'red'), (3, 4)))
            layer.draw.assert_not_called()
            self.assertIsNone(layer.source)

    def root(self):
        root = tk.Tk()
        root.withdraw()
        self.addCleanup(root.destroy)
        return root

    def test_controls_restore_inheritance_without_changing_global(self):
        root = self.root()
        app = self.app
        control = switch(app, root, deferred=True)
        self.assertFalse(control.get())
        chat = choice(app, root, 'chat', 1)
        for index, expected in ((1, True), (2, False), (0, False)):
            chat.current(index)
            chat.event_generate('<<ComboboxSelected>>')
            root.update()
            self.assertEqual(enabled(app), expected)
        self.assertFalse(app.preferences.values['adaptive_incoming'])
        self.assertFalse(app.service.mock_calls)

    def test_real_canvas_scrolling_reuses_field_and_skips_outgoing(self):
        root = self.root()
        app = self.app
        app.preferences.save({'adaptive_incoming': True, 'bubble_radius': 8, 'bubble_in_color': '#000000'})
        app.font_family, app.reply_cache = 'Arial', {}
        app.quick_react, app.message_actions, app.reply_message = Mock(), Mock(), Mock()
        app.message_accent = lambda m: ('#123abc',)
        app.text_display = lambda text, *args: text
        app.worker = NS(submit=Mock(side_effect=lambda work, ready, failed: ready(asyncio.run(work))))
        app.wallpaper_path = self.folder / 'wall.jpg'
        source = Image.new('RGB', (400, 400), 'red')
        source.paste('blue', (0, 200, 400, 400))
        source.save(app.wallpaper_path)
        key = ('chat', str(app.wallpaper_path), 1, 400, 400)
        app.draw_bubble_wallpaper = lambda view: canvas_background(view, source, root, key)
        view = BubbleView(root, app, width=400, height=400)
        view.winfo_width = view.winfo_height = lambda: 400
        view.configure(yscrollcommand=lambda *_: pin_canvas_background(view))
        messages = [Message(i, 'Example', 'sample', '12:00', outgoing=i == 1) for i in range(1, 201)]
        view.render(messages, False)
        view.yview_moveto(0)
        pin_canvas_background(view)
        root.update_idletasks()
        self.assertNotIn('incoming', view._nodes[1])
        self.assertTrue(view._incoming.photos)
        self.assertLess(len(view._incoming.photos), 10)
        old = set(view._incoming.photos)
        view.yview_moveto(.1)
        pin_canvas_background(view)
        self.assertTrue(view._incoming.photos)
        self.assertTrue(old.isdisjoint(view._incoming.photos))
        root.update_idletasks()
        self.assertEqual(app.worker.submit.call_count, 1)
        self.assertLess(len(view._incoming.photos), 10)
        before = dict(view.locations)
        view.render(messages, False)
        self.assertEqual(view.locations, before)
        self.assertEqual(app.worker.submit.call_count, 1)
        app.preferences.save({'theme': 'light'})
        view.render(messages, False)
        self.assertIsNone(view._incoming)
        self.assertNotIn('incoming', view._nodes[2])
        self.assertEqual(view.locations, before)
        app.preferences.save({'theme': 'dark'})
        app.wallpaper_path = None
        app.draw_bubble_wallpaper = Mock()
        view.render(messages, False)
        self.assertIsNone(view._incoming)
        self.assertEqual(view.locations, before)
        self.assertEqual(app.worker.submit.call_count, 1)

    def test_source_has_own_precedence_and_is_account_scoped(self):
        from tg_ascii.incoming_controls import _save_source, source_for
        app = self.app
        self.assertEqual(source_for(app), 'auto')
        _save_source(app, 'theme', '🍀', 'telegram')
        _set(app, 'chat', 1, True)
        self.assertEqual(source_for(app), 'telegram')
        _save_source(app, 'chat', 1, 'telegraph')
        _set(app, 'chat', 1, None)
        self.assertEqual(source_for(app), 'telegraph')
        self.assertFalse(enabled(app))
        del app._chat_theme_overrides
        self.assertEqual(source_for(app), 'telegraph')
        _save_source(app, 'chat', 1, None)
        self.assertEqual(source_for(app), 'telegram')
        app.ui_account = 'b'
        app._active_chat_theme = (('b', 1), dict(emoticon='🍀'))
        self.assertEqual(source_for(app), 'auto')
        self.assertFalse(app.service.mock_calls)

    def test_all_three_modes_keep_manual_colors_and_originals_are_not_stored(self):
        from tg_ascii.incoming_controls import incoming_style
        app = self.app
        self.assertEqual(Preferences.validated({'incoming_source': []})['incoming_source'], 'auto')
        app.preferences.save({'adaptive_incoming': True})
        self.assertEqual(incoming_style(app, '#0e1b13'), ('#1d1d1d', True))
        app.preferences.save({'incoming_source': 'telegraph'})
        self.assertEqual(incoming_style(app, '#0e1b13'), ('#0e1b13', False))
        app.preferences.save({'bubble_in_color': '#8c8278', 'bubble_in_end_color': '#ff5544'})
        for source in ('auto', 'telegram', 'telegraph'):
            app.preferences.save({'incoming_source': source})
            self.assertEqual(incoming_style(app, '#0e1b13'),
                             ('#1d1d1d', True) if source == 'telegram' else ('#8c8278', False))
            saved = Preferences(self.folder).values
            self.assertEqual((saved['bubble_in_color'], saved['bubble_in_end_color']), ('#8c8278', '#ff5544'))

    def test_tinted_night_theme_reloads_without_overwriting_incoming_color(self):
        from telethon import types as t
        from tg_ascii.customization_sync import apply_chat_theme, overrides
        from tg_ascii.incoming_controls import incoming_style, original_color
        app = self.app
        sample = t.Theme(9, 23, 'sample', 'Sample', emoticon='🍀', settings=[
            t.ThemeSettings(t.BaseThemeTinted(), 0x0088ff, message_colors=[0xff0000])])
        asyncio.run(apply_chat_theme(app.service, overrides(app), 'a', 1, sample, self.folder,
                                     synchronize=False, dark=True))
        del app._chat_theme_overrides
        self.assertEqual(incoming_style(app, '#0e1b13'), ('#213040', True))
        self.assertEqual(original_color({'tinted_accent': '#2ea6ff'}), '#213040')
        self.assertEqual(original_color({'tinted_accent': '#000000'}), '#0b0b0b')
        self.assertEqual(original_color({'tinted_accent': '#ff0000'}), '#401a1a')
        self.assertEqual(app.preferences.values['bubble_in_color'], '')
        self.assertFalse(app.service.mock_calls)

    def test_source_pickers_toggle_without_resetting_independent_choices(self):
        from tg_ascii.incoming_controls import source_for
        from tg_ascii.app_dialogs import Choice
        root = self.root()
        app = self.app
        selected = switch(app, root, deferred=True)
        group, = root.winfo_children()
        row = group.winfo_children()[-1]
        self.assertFalse(row.winfo_manager())
        selected.set(True)
        self.assertEqual(row.winfo_manager(), 'pack')
        box = next(item for item in row.winfo_children() if isinstance(item, Choice))
        box.current(2)
        box.event_generate('<<ComboboxSelected>>')
        root.update()
        self.assertEqual(selected.source.get(), 'telegram')
        selected.set(False)
        self.assertFalse(row.winfo_manager())
        self.assertEqual(selected.source.get(), 'telegram')
        self.assertEqual(source_for(app), 'auto')
        source_area = tk.Frame(root)
        chat = choice(app, root, 'chat', 1, source_parent=source_area)
        row, = source_area.winfo_children()
        box = next(item for item in row.winfo_children() if isinstance(item, Choice))
        for index, value in ((1, 'telegraph'), (3, 'telegram'), (2, 'auto'), (0, 'auto')):
            box.current(index)
            box.event_generate('<<ComboboxSelected>>')
            root.update()
            self.assertEqual(source_for(app), value)
        chat.current(2)
        chat.event_generate('<<ComboboxSelected>>')
        root.update()
        self.assertFalse(row.winfo_manager())
        self.assertFalse(app.service.mock_calls)

    def test_rendered_original_excludes_gradient_and_preserves_outgoing(self):
        from tg_ascii.incoming_controls import _save_source
        root = self.root()
        app = self.app
        app.preferences.save({'adaptive_incoming': True, 'bubble_in_color': '#ffffff',
                              'bubble_in_end_color': '#ffff00', 'bubble_out_color': '#123456'})
        app.font_family, app.reply_cache = 'Arial', {}
        app.quick_react, app.message_actions, app.reply_message = Mock(), Mock(), Mock()
        app.message_accent = lambda m: ('#123abc',)
        app.text_display = lambda text, *args: text
        app.draw_bubble_wallpaper = Mock()
        view = BubbleView(root, app)
        view.winfo_width = view.winfo_height = lambda: 400
        messages = [Message(i, 'Example', 'sample', '12:00', outgoing=i == 2) for i in (1, 2)]
        def fills(ident):
            return [view.itemcget(item, 'fill') for item in view.find_withtag(f'message:{ident}')
                    if view.type(item) == 'rectangle']
        view.render(messages)
        initial = fills(1)
        self.assertGreater(len(initial), 2)
        _save_source(app, 'chat', 1, 'telegram')
        view.render(messages)
        self.assertEqual(fills(1), ['#1b1c1b'])
        self.assertEqual(fills(2), ['#123456'])
        self.assertIn('#ffffff', [view.itemcget(item, 'fill') for item in view.find_withtag('message:1')
                                   if view.type(item) == 'text'])
        _save_source(app, 'chat', 1, None)
        view.render(messages)
        self.assertEqual(fills(1), initial)
