"""Late histories, actual visibility and scroll decisions on very long chats."""
import asyncio
from types import SimpleNamespace as NS
from unittest import TestCase
from unittest.mock import AsyncMock, Mock, patch

from tg_ascii.bubbles import BubbleView
from tg_ascii.desktop import Desktop
from tg_ascii.desktop_modern import DesktopModern
from tg_ascii.interface_windows import LinkedChatWindow
from tg_ascii.offline_store import snapshot
from tg_ascii.scrolling import near_bottom


def canvas(first=.990, last=.996):
    # 600px visible in a 100,000px conversation, 400px still below it.
    return NS(yview=lambda: (first, last), winfo_height=lambda: 600, winfo_width=lambda: 400,
              winfo_ismapped=lambda: True, canvasy=lambda y: 99000 + y,
              find_overlapping=lambda *args: [1], gettags=lambda item: ('message:11',),
              locations={11: 99000, 12: 99800})


class ReadingTests(TestCase):
    def setUp(self):
        app = self.app = object.__new__(Desktop)
        app.ui_account, app.active, app.stage = 'a', 8, 'ready'
        app.closed = app.closing = app.demo = app.busy = False
        app.messages = [NS(id=i, outgoing=False) for i in (11, 12)]
        app.chats = [NS(id=8, unread=1)]
        app.preferences = NS(values={'bubbles': True})
        app.bubble_view, app._canvas_chat_view = canvas(), True
        app.history, app.root, app.down_button, app.history_bar = Mock(), Mock(), Mock(), Mock()
        app.chat_visible = lambda: True
        app.service = NS(backend=NS(mark_read=AsyncMock(), history=AsyncMock()), entries={'a': {}})
        app.worker = NS(submit=lambda coro, *_: asyncio.run(coro))

    def test_only_visible_message_is_acknowledged_on_last_half_percent(self):
        self.app.acknowledge_visible()
        self.app.service.backend.mark_read.assert_awaited_once_with(8, 11)

    def test_linked_view_uses_its_own_visible_ids(self):
        app = self.app
        app.valid = app.visible = lambda: True
        app.window = NS(focus_displayof=lambda: app.window, winfo_toplevel=lambda: app.window)
        app.peer, app.backend, app.app = app.active, app.service.backend, NS(demo=False)
        app.thread_id = app.topic_id = None
        app.read_pending, app.read_max = False, 0
        app.call = lambda coro, *_: asyncio.run(coro)
        LinkedChatWindow.acknowledge(app)
        app.backend.mark_read.assert_awaited_once_with(8, 11)

    def test_last_thousandth_is_not_an_end_anchor_or_a_follow_request(self):
        view = canvas(.9989, .9995)
        self.assertFalse(near_bottom(view))
        self.assertEqual(BubbleView.reading_anchor(view), (11, 0))

    def test_reader_can_still_jump_to_latest_on_last_three_percent(self):
        with patch('tg_ascii.interface_background.pin_canvas_background'):
            DesktopModern.scroll_position(self.app, .99, .996)
        self.app.down_button.place.assert_called_once()

    def test_late_inline_preview_does_not_scroll_a_long_transcript(self):
        app = self.app
        app.preview_generation, app.preview_images = 1, {}
        app.history.mark_names.return_value = ['preview']
        app.history.yview.return_value = (.99, .996)
        app.history.winfo_height.return_value = 600
        app.request_photo = lambda path, size, done, **kw: done(object())
        app.link_inline_preview = Mock()
        app.insert_preview((1, 'preview', 'photo'))
        app.history.image_create.assert_called_once()
        app.history.see.assert_not_called()

    def test_linked_window_follows_the_displayed_canvas_not_hidden_text(self):
        app = self.app
        app.account, app.peer, app.loading = 'a', 8, False
        app.history.yview.return_value = (0, 1)
        app.belongs = lambda _: True
        app.request_render, app.schedule_translations = Mock(), Mock()
        LinkedChatWindow.receive(app, 'a', 8, NS(id=13, outgoing=False))
        app.request_render.assert_called_once_with(follow=False)

    def test_waiting_resize_does_not_jump_in_another_chat(self):
        from tg_ascii.desktop_modern import _keep_end_on_resize
        app = self.app
        app.bubble_view._end_state = (800, True)
        app.bubble_view.winfo_exists = lambda: True
        app.bubble_view.yview_moveto = Mock()
        _keep_end_on_resize(app, .996)
        app.active = 9
        app.root.after_idle.call_args.args[0]()
        app.bubble_view.yview_moveto.assert_not_called()

    def open_cached(self):
        app = self.app
        app._history_cache = {('a', 7): [NS(id=21), NS(id=22)], ('b', 7): [NS(id=22)]}
        app.drafts, app.attachment = {}, None
        app.chat_list, app.editor, app.status = Mock(), Mock(), Mock()
        app.chat_list.selection.return_value = ('7',)
        app.editor.get.return_value = ''
        app.render_messages, app.restore_draft, app.adapt_chat_layout = Mock(), Mock(), Mock()
        app._canvas_chat_view = False
        app.call = Mock()
        app.choose_chat()
        coro, done, _, failed = app.call.call_args.args
        coro.close()
        self.assertEqual([m.id for m in app.messages], [21, 22])
        return done, failed

    def test_cache_does_not_resurrect_a_deleted_tail_but_keeps_live_arrivals(self):
        done, _ = self.open_cached()
        self.app.messages.append(NS(id=23))
        done([NS(id=21)])
        self.assertEqual([m.id for m in self.app.messages], [21, 23])
        self.assertEqual(self.app._history_cache['b', 7][0].id, 22)

    def test_confirmed_empty_chat_stays_empty_in_offline_snapshot(self):
        done, _ = self.open_cached()
        done([])
        self.assertFalse(self.app.messages)
        self.assertFalse(snapshot(self.app)[-1].get(7))

    def test_lost_network_keeps_saved_messages(self):
        _, failed = self.open_cached()
        failed(ConnectionError('offline'))
        self.assertEqual([m.id for m in self.app.messages], [21, 22])

    def test_delete_received_in_other_chat_updates_only_matching_account(self):
        app = self.app
        app._history_cache = {(key, 7): [NS(id=21)] for key in ('a', 'b')}
        with patch('tg_ascii.desktop_saved.changed'):
            app.account_change(('a', 'delete', (7, [21])))
        self.assertEqual(app._history_cache['b', 7][0].id, 21)
        self.assertFalse(snapshot(app)[-1].get(7))
