"""Desktop 5.4.1 hot paths. No Telegram sessions or live network access."""
import asyncio
import queue
from pathlib import Path
from tempfile import TemporaryDirectory
import tkinter as tk
from types import SimpleNamespace as NS
from unittest import TestCase
from unittest.mock import Mock, patch

from tg_ascii import tree_fit
from tg_ascii.bubbles import BubbleView
from tg_ascii.desktop_modern import DesktopModern
from tg_ascii.preload import Preloader
from tg_ascii.transitions import slide_in


class FitTests(TestCase):
    def test_long_word_is_clipped_in_bounded_work(self):
        measure = Mock(side_effect=len)
        tree = NS(_fit_cache={'font': NS(measure=measure)})
        text = 'a' * 4096
        clipped = tree_fit.preview_lines(tree, text, 30, 2)
        self.assertEqual(clipped, 'a' * 30 + '\n' + 'a' * 29 + '…')
        self.assertLess(measure.call_count, 60)

    def test_truncation_respects_cluster_and_counter(self):
        tree = NS(_fit_cache={'font': NS(measure=len)})
        suffix = ' [42]'
        for glyph in ('👩‍💻', 'a\u0301', '🇪🇸', '🤚🏽'):
            text = 'a' * 14 + glyph + 'b' * 20
            title = tree_fit.wrap_label(tree, text + suffix, 21, 1, keep=suffix)
            self.assertEqual(title, 'a' * 14 + '…' + suffix)
            self.assertEqual(tree_fit.preview_lines(tree, text, 16, 1), 'a' * 14 + '…')
            raw = 'a' * 46 + glyph + 'footer'
            self.assertEqual(tree_fit.preview_lines(tree, raw, None), 'a' * 46 + '…')


class AnimationTests(TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        self.addCleanup(self.root.destroy)
        self.canvas = tk.Canvas(self.root)
        self.canvas.app = NS(preferences=NS(values={}))

    def test_rapid_entry_keeps_the_corners_and_wallpaper_fixed(self):
        corner = self.canvas.create_image(1, 1, tags='_tgas_corners')
        wall = self.canvas.create_image(0, 0, tags='wallpaper')
        item = self.canvas.create_text(18, 30, text='Hi')
        with patch('tg_ascii.transitions.motion_allowed',return_value=True):
            for _ in range(3):
                tween = slide_in(self.canvas.app, self.canvas)
                self.assertEqual(self.canvas.coords(corner), [1, 1])
                self.assertEqual(self.canvas.coords(wall), [0, 0])
            tween.cancel()
            tween.finish()
        self.assertEqual(self.canvas.coords(item), [18, 30])

    def test_new_swipe_restores_old_row_before_moving_the_next(self):
        canvas = self.canvas
        canvas.generation = 1
        canvas._swipe_offset = 0
        canvas._text_fonts = ('TkDefaultFont',)
        items = [canvas.create_text(15, i * 30, text='a', tags=f'message:{i}') for i in [1, 2]]
        with patch('tg_ascii.motion.motion_event', return_value=dict(enabled=True, duration_ms=150, easing='linear')), \
                patch('tg_ascii.motion.indicator_photo', return_value=None):
            BubbleView.swipe_feedback(canvas, NS(id=1), -5, False)
            BubbleView.swipe_feedback(canvas, NS(id=1), -5, True)
            BubbleView.swipe_feedback(canvas, NS(id=2), -8, False)
            self.assertEqual([canvas.coords(i)[0] for i in items], [15, 7])


class LoadTests(TestCase):
    def test_preload_prioritizes_hot_chats_and_skips_foreground_work(self):
        order = []
        async def avatar(peer, *args, **kwargs):
            order.append(('avatar', peer))
        async def history(peer):
            order.append(('history', peer))
            return [NS(id=88)]
        with TemporaryDirectory() as temp, patch('tg_ascii.preload.SPACING', 0):
            backend = NS(avatar=avatar, history=history)
            app = NS(ui_account='a', service=NS(backend=backend), closed=False, closing=False,
                     preview_dir=Path(temp), active=2, preferences=NS(values={}),
                     _avatar_pending={('a', 2, 'avatar')}, _history_cache={('a', 3): [NS(id=77)]},
                     preview_cache={}, worker=NS(events=queue.SimpleQueue()))
            preloader = Preloader(app)
            asyncio.run(preloader.run([NS(id=i,entity=None) for i in (1, 2, 3)]))
            app._history_cache['a', 1] = [NS(id=99)]
            while not app.worker.events.empty():
                callback, value = app.worker.events.get()
                callback(value)
            self.assertEqual(order, [('avatar', 1), ('history', 1), ('avatar', 3)])
            self.assertEqual(app._history_cache['a', 1][0].id, 99)

    def test_local_wallpaper_beats_late_server_result(self):
        with TemporaryDirectory() as temp, patch('tg_ascii.telegram_wallpapers.selected_default', return_value=None), \
                patch('tg_ascii.customization_sync.local_theme_wallpaper', return_value=(False, None)):
            callbacks = []
            def submit(coro, success, failure):
                coro.close()
                callbacks.append(success)
            app = NS(ui_account='acct', active=1, preferences=NS(values={}), history_canvas=Mock(),
                     bubble_view=Mock(), render_messages=Mock(), demo=False, wallpapers={},
                     service=NS(backend=object()), worker=NS(submit=submit))
            DesktopModern.refresh_wallpaper(app, opening=True)
            selected = Path(temp, 'wall.jpg')
            selected.touch()
            app.wallpapers['acct:1'] = selected
            DesktopModern.refresh_wallpaper(app)
            callbacks[0]({'wallpaper': None})
            self.assertEqual(app.wallpaper_path, selected)
            app.render_messages.assert_called_once_with(False)

    def test_warm_wallpaper_reused_only_for_same_session(self):
        with TemporaryDirectory() as temp, patch('tg_ascii.telegram_wallpapers.selected_default', return_value=None), \
                patch('tg_ascii.customization_sync.local_theme_wallpaper', return_value=(False, None)):
            callbacks = []
            def submit(coro, success, failure):
                coro.close()
                callbacks.append(success)
            app = NS(ui_account='acct', active=1, preferences=NS(values={}), history_canvas=Mock(),
                     bubble_view=Mock(), render_messages=Mock(), demo=False, wallpapers={},
                     service=NS(backend=object()), worker=NS(submit=submit))
            selected = Path(temp, 'wall.jpg')
            selected.touch()
            DesktopModern.refresh_wallpaper(app, opening=True)
            callbacks[0]({'wallpaper': selected})
            app.active = 2
            DesktopModern.refresh_wallpaper(app, opening=True)
            self.assertIsNone(app.wallpaper_path)
            app.active = 1
            DesktopModern.refresh_wallpaper(app, opening=True)
            self.assertEqual(app.wallpaper_path, selected)
            app.ui_account = 'other'
            DesktopModern.refresh_wallpaper(app, opening=True)
            self.assertIsNone(app.wallpaper_path)


def tearDownModule():
    # Destroy interpreter cycles on the Tk thread before later I/O tests
    # create workers that can trigger the cyclic collector.
    import gc
    gc.collect()
