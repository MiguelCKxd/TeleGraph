"""One real Aqua Treeview, synthetic data and a deterministic scheduler."""
import tkinter as tk
from tkinter import ttk
from types import SimpleNamespace as NS
from unittest import TestCase
from unittest.mock import Mock, patch

from tg_ascii.backend import Chat, Message
from tg_ascii.desktop import Desktop
from tg_ascii.row_emoji import RowEmoji


class ChatListTests(TestCase):
    def setUp(self):
        app = self.app = object.__new__(Desktop)
        root = app.root = tk.Tk()
        self.addCleanup(root.destroy)
        root.withdraw()
        if root.tk.call('tk', 'windowingsystem') == 'aqua':
            root.attributes('-alpha', 0)
        root.geometry('320x380+0+0')
        app.chat_list = ttk.Treeview(root, show='tree')
        app.chat_list.pack(fill='both', expand=True)
        app.ui_account, app.active, app.stage = 'a', None, 'ready'
        app.demo, app.closed, app.closing = True, False, False
        app.service = NS(backend=NS(chat_previews={}))
        app.preferences = NS(values={'ascii_text': False, 'list_size': 100, 'list_avatar_size': 100})
        app.drafts = {}
        app.search = tk.StringVar(root)
        app.local_pins = NS(values={})
        app.local_pin_ids = lambda: set()
        app.folder_picker = NS(current=lambda: 0)
        app.prepare_folder_tags = lambda: None
        app.chat_selection_prefix = lambda peer: ''
        app.chats = [Chat(i, 'Synthetic row ' + str(i)) for i in range(1, 41)]
        root.deiconify()
        root.update()
        app.render_chats()
        root.update_idletasks()

    def burst(self, count):
        for i in range(count):
            self.app.incoming((7, Message(i+1, 'Synthetic', 'Preview ' + str(i+1), '')))

    def test_burst_merges_badges_and_previews_without_repainting_every_row_eagerly(self):
        app = self.app
        jobs = {}
        def schedule(delay, callback):
            jobs[len(jobs)] = callback
            return len(jobs)-1
        with patch.object(app.root, 'after', side_effect=schedule), patch.object(
                app, 'render_chats', wraps=app.render_chats) as render:
            self.burst(24)
            self.assertEqual(app.chats[6].unread, 24)
            self.assertEqual(app.service.backend.chat_previews[7], 'Preview 24')
            for fn in list(jobs.values()):
                fn()
            self.assertEqual(render.call_count, 1)
            self.assertIn('[24]', app.chat_list.item('7', 'text'))
            self.assertIn('Preview 24', app.chat_list.item('7', 'text'))

    def test_photo_arriving_beyond_first_twelve_does_not_clip_counter(self):
        app = self.app
        app.demo = False
        app.chats[-1].emoji_status_id = 11
        app.preferences.values.update(list_size=150, list_avatar_size=150)
        app.chats[-1].unread = 123456
        app.chats[-1].name = 'a' * 4096
        app.render_chats()
        tree = app.chat_list
        photo = tk.PhotoImage(master=app.root, width=tree._avatar_px+26, height=tree._avatar_px)
        tree.item('40', image=photo)
        app.root.update_idletasks()
        tree.see('40')
        app.root.update_idletasks()
        label = tree.item('40', 'text').splitlines()[0]
        self.assertIn('[123456]', label)
        _, y, width, height = tree.bbox('40')
        start = next(x for x in range(width)
                     if str(tree.identify_element(x, y+height//2)).endswith('text'))
        self.assertLessEqual(start + tree._fit_cache['font'].measure(label), width)

    def test_reused_status_widget_does_not_show_previous_emoji_while_new_one_loads(self):
        tree = self.app.chat_list
        overlay = RowEmoji(self.app, tree)
        label = tk.Label(tree)
        photo = tk.PhotoImage(master=tree, width=8, height=8)
        overlay.photos['a', 1, 8] = photo
        overlay.paint(label, 1, 8)
        self.assertTrue(label.cget('image'))
        overlay.paint(label, 2, 8)
        self.assertFalse(label.cget('image'))
        self.assertIsNone(label.image)

    def prepare_overlay(self):
        from tg_ascii.row_emoji import PLACEHOLDER
        app = self.app
        tree = app.chat_list
        app.chat_page = ttk.Frame(app.root)
        app.chat_actions = Mock()
        app.history, app.bubble_view = tk.Text(app.root), tk.Canvas(app.root)
        app.setup_interactions()
        tree.item('2', text=PLACEHOLDER+' Synthetic\n\n')
        overlay = RowEmoji(app, tree)
        overlay.docs = {'2': [15]}
        overlay.place()
        app.root.update_idletasks()
        return overlay.labels['2', 0]

    def test_primary_click_on_overlay_has_a_release_and_no_lingering_hold(self):
        label = self.prepare_overlay()
        label.event_generate('<ButtonPress-1>', x=3, y=3)
        label.event_generate('<ButtonRelease-1>', x=3, y=3)
        self.assertIsNone(self.app.chat_gesture.timer)
        self.assertEqual(self.app.chat_list.selection(), ('2',))
        self.app.chat_actions.assert_not_called()

    def test_control_click_on_overlay_opens_context_without_selecting(self):
        if self.app.root.tk.call('tk', 'windowingsystem') != 'aqua':
            self.skipTest('macOS Control-click')
        label = self.prepare_overlay()
        label.event_generate('<Control-ButtonPress-1>', x=3, y=3)
        label.event_generate('<Control-ButtonRelease-1>', x=3, y=3)
        self.app.chat_actions.assert_called_once_with(2)
        self.assertFalse(self.app.chat_list.selection())

    def test_keyboard_navigation_after_click_starts_at_clicked_row(self):
        self.prepare_overlay()
        tree = self.app.chat_list
        tree.focus('1')
        _, y, _, h = tree.bbox('3')
        tree.event_generate('<ButtonPress-1>', x=140, y=y+h//2)
        tree.event_generate('<ButtonRelease-1>', x=140, y=y+h//2)
        self.assertEqual(tree.selection(), ('3',))
        self.assertEqual(tree.focus(), '3')


def tearDownModule():
    # Destroy interpreter cycles on the Tk thread before later I/O tests
    # create workers that can trigger the cyclic collector.
    import gc
    gc.collect()
