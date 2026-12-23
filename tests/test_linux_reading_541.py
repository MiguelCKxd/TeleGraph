"""One chat visit with synthetic network callbacks and pixel geometry."""
import asyncio
from types import SimpleNamespace as NS
from unittest import TestCase
from unittest.mock import Mock, AsyncMock, patch

from tg_ascii.bubbles import BubbleView
from tg_ascii.desktop import Desktop
from tg_ascii.desktop_modern import DesktopModern, _keep_end_on_resize
from tg_ascii.desktop_plus import DesktopPlus
from tg_ascii.offline_store import snapshot
from tg_ascii.scrolling import near_bottom


class OpeningTests(TestCase):
    def opening(self):
        app = object.__new__(Desktop)
        app.ui_account = 'a'
        app.busy = app.closed = app.closing = False
        app.active, app.attachment, app.drafts = None, None, {}
        app.chats, app.messages = [], []
        app._history_cache = {('a', 2): [NS(id=20), NS(id=21)], ('b', 2): [NS(id=88)]}
        app.chat_list, app.editor, app.status = Mock(), Mock(), Mock()
        app.chat_list.selection.return_value = ('2',)
        app.service = NS(backend=NS(history=AsyncMock()))
        app.restore_draft, app.render_messages, app.show_error = Mock(), Mock(), Mock()
        def schedule(operation, done, status, failed, **kwargs):
            operation.close()
            app.done, app.failed = done, failed
        app.call = schedule
        app.choose_chat()
        self.assertEqual([x.id for x in app.messages], [20, 21])
        return app

    def test_empty_snapshot_clears_cached_history_including_offline_copy(self):
        app = self.opening()
        with patch('tg_ascii.desktop_greeting.sync_greeting'):
            app.done([])
        self.assertEqual(app.messages, [])
        self.assertFalse(snapshot(app)[3].get(2))
        self.assertEqual(app._history_cache['b', 2][0].id, 88)

    def test_deleted_tail_does_not_return_with_live_or_edited_messages(self):
        app = self.opening()
        live = NS(id=22)
        app.messages.append(live)
        latest = NS(id=19)
        app._history_changes = [('edit', (2, latest))]
        app.done([NS(id=19)])
        self.assertEqual(app.messages, [latest, live])
        self.assertEqual(app._history_cache['a', 2], [latest, live])

    def test_failed_network_keeps_both_messages(self):
        app = self.opening()
        app.failed(ConnectionError('offline'))
        self.assertEqual([x.id for x in app.messages], [20, 21])
        self.assertEqual([x.id for x in snapshot(app)[3][2]], [20, 21])

    def test_late_answer_after_service_replacement_cannot_display_old_session(self):
        app = self.opening()
        app.service.backend = object()
        app.messages = [NS(id=90)]
        app.done([NS(id=99)])
        self.assertEqual([x.id for x in app.messages], [90])


class ReadingTests(TestCase):
    def test_visible_receipt_excludes_last_four_offscreen_messages(self):
        backend = NS(mark_read=AsyncMock())
        view = NS(yview=lambda: (.990, .996), winfo_height=lambda: 600)
        app = NS(active=7, ui_account='a', stage='ready', demo=False,
                 messages=[NS(id=i) for i in range(1, 10)], chat_visible=lambda: True,
                 service=NS(backend=backend), preferences=NS(values={'bubbles': False}),
                 history=view, worker=NS(submit=lambda coro, *_: asyncio.run(coro)))
        with patch('tg_ascii.read_visibility.visible_message_ids', return_value=[4,5]):
            DesktopPlus.acknowledge_visible(app)
        backend.mark_read.assert_awaited_once_with(7, 5)

    def test_arrow_stays_reachable_two_screens_away(self):
        app = NS(history_bar=Mock(), down_button=Mock(), history=NS(
            yview=lambda: (.982, .988), winfo_height=lambda: 600))
        DesktopModern.scroll_position(app, .982, .988)
        app.down_button.place.assert_called_once()

    def test_long_view_does_not_snap_to_end_when_new_messages_arrive(self):
        view = NS(yview=lambda: (.9985, .9995), winfo_height=lambda: 600,
                  locations={90:599060}, canvasy=lambda y: 599100)
        self.assertFalse(near_bottom(view))
        self.assertEqual(BubbleView.reading_anchor(view), (90, 40))

    def test_resize_job_cannot_scroll_another_visit(self):
        view = NS(winfo_height=lambda: 480, winfo_exists=lambda: True, yview_moveto=Mock(),
                  _end_state=(600, True))
        app = NS(history=view, root=Mock(), _history_request_token=object())
        _keep_end_on_resize(app, .92)
        app._history_request_token = object()
        app.root.after_idle.call_args.args[0]()
        view.yview_moveto.assert_not_called()

    def test_late_inline_photo_does_not_scroll_past_unread_text(self):
        history = Mock()
        history.mark_names.return_value = ('preview_9',)
        history.yview.return_value = (.981, .987)
        history.winfo_height.return_value = 600
        def photo(path, size, loaded, **kwargs):
            if kwargs['valid']():
                loaded('bitmap')
        app = NS(history=history, preview_generation=4, preview_images={},
                 request_photo=photo, link_inline_preview=Mock())
        DesktopPlus.insert_preview(app, (4, 'preview_9', 'fixture'))
        history.image_create.assert_called_once()
        history.see.assert_not_called()


class InactiveHistoryTests(TestCase):
    def model(self):
        return NS(ui_account='a', active=1, stage='ready', busy=False, demo=False,
                  closed=False, closing=False, service=NS(entries={'a':{}, 'b':{}}, backend=Mock()),
                  root=Mock(), chats=[NS(id=2,name='synthetic')], reply_cache={}, messages=[],
                  _history_cache={('a',2): [NS(id=20), NS(id=21)], ('b',2): [NS(id=20)],
                                  ('a',-1000000000123): [NS(id=20)]},
                  request_message_render=Mock(), call=Mock(), refresh=Mock())

    def test_inactive_edits_and_unscoped_deletes_do_not_leak_between_chats(self):
        app = self.model()
        edited = NS(id=21,text='new')
        DesktopPlus.account_change(app, ('a','edit',(2, edited)))
        DesktopPlus.account_change(app, ('a','delete',(None, [20])))
        self.assertEqual(snapshot(app)[3][2], [edited])
        self.assertEqual(app._history_cache['b',2][0].id, 20)
        self.assertEqual(app._history_cache['a',-1000000000123][0].id, 20)

    def test_successful_clear_invalidates_cache_through_boundary_only(self):
        app = self.model()
        with patch('tg_ascii.app_dialogs.popup_menu') as popup, \
                patch('tg_ascii.desktop_modern.messagebox.askyesno', return_value=True):
            DesktopModern.chat_history_action(app, 2, clear=True)
            app.call.call_args.args[1]({'person':True,'clear_self':True,'clear_all':False})
            popup.call_args.args[1][0][1]()
            app.call.call_args.args[1](20)
        self.assertEqual([x.id for x in snapshot(app)[3][2]], [21])
        self.assertEqual(app._history_cache['b',2][0].id, 20)

    def test_queued_preload_does_not_restore_confirmed_empty_history(self):
        from tg_ascii.preload import Preloader
        app = self.model()
        preload = Preloader(app)
        app._history_cache['a',2] = []
        preload.cache_history((2, [NS(id=20)]))
        self.assertFalse(app._history_cache['a',2])

    def test_empty_server_clear_does_not_drop_live_arrivals_or_keep_old_rows(self):
        app = self.model()
        app.active, app.messages, app.render_messages = 2, [NS(id=20)], Mock()
        with patch('tg_ascii.app_dialogs.popup_menu') as popup, \
                patch('tg_ascii.desktop_modern.messagebox.askyesno', return_value=True):
            DesktopModern.chat_history_action(app, 2, clear=True)
            app.call.call_args.args[1]({'person':True,'clear_self':True,'clear_all':False})
            popup.call_args.args[1][0][1]()
            app.messages.append(NS(id=25))
            app.call.call_args.args[1](0)
        self.assertEqual([x.id for x in app.messages], [25])
