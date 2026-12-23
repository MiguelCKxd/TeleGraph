"""Delay the actual chat-open callback until after local changes."""
from types import SimpleNamespace as NS
from unittest import TestCase
from unittest.mock import AsyncMock, Mock, patch

from tg_ascii.backend import Chat, Message
from tg_ascii.desktop import Desktop
from tg_ascii.desktop_list_preview import ChatPeek
from tg_ascii.offline_store import snapshot


def msg(ident, text):
    return Message(ident, 'Synthetic', text, '')


class HistoryTests(TestCase):
    def setUp(self):
        app = self.app = object.__new__(Desktop)
        app.demo, app.stage = True, 'ready'
        app.closed = app.closing = app.busy = False
        app.ui_account, app.active, app.messages = 'a', None, []
        app.chats = [Chat(7, 'Synthetic')]
        app.drafts, app.attachment = {}, None
        app.root, app.chat_list, app.editor = Mock(), Mock(), Mock()
        app.root.focus_get.return_value = app.chat_list
        app.chat_list.selection.return_value = ('7',)
        app.preferences = NS(values={'bubbles': False, 'ascii_text': False})
        app.history = Mock()
        app.history.yview.return_value = (0, 1)
        app.service = NS(entries={'a': {}, 'b': {}}, backend=NS(history=AsyncMock()))
        app._history_cache = {('a', 7): [msg(9, 'Saved'), msg(10, 'Deleted offline')],
                              ('b', 7): [msg(10, 'Other account')]}
        for name in ('render_chats', 'render_messages', 'adapt_chat_layout', 'restore_draft',
                     'show_error', 'status', 'save_custom_draft', 'request_message_render',
                     'request_chat_list_render', 'advanced_media_changed'):
            setattr(app, name, Mock())
        def capture(operation, success, status, failure, **kwargs):
            operation.close()
            self.loaded = success
            self.failed = failure
        app.call = capture

    def test_authoritative_empty_history_removes_cached_messages_even_from_next_save(self):
        self.app.choose_chat()
        self.assertEqual(len(self.app.messages), 2)
        self.loaded([])
        self.assertFalse(self.app.messages)
        self.assertFalse(snapshot(self.app)[3].get(7))
        self.assertEqual(self.app._history_cache['b', 7][0].text, 'Other account')

    def test_keep_only_fresh_response_and_live_messages_including_out_of_order_push(self):
        app = self.app
        app.choose_chat()
        app.incoming((7, msg(12, 'Live')))
        app.incoming((7, msg(8, 'Delayed live')))
        app._history_changes = [('edit', (7, msg(12, 'Edited')))]
        self.loaded([msg(9, 'Replacement')])
        self.assertEqual([(m.id, m.text) for m in app.messages],
                         [(8, 'Delayed live'), (9, 'Replacement'), (12, 'Edited')])

    def test_network_failure_keeps_loaded_copy_and_focus(self):
        self.app.choose_chat()
        self.failed(ConnectionError('fixture'))
        self.assertEqual(len(self.app.messages), 2)
        self.app.editor.focus_set.assert_not_called()

    def test_delayed_response_does_not_redirect_typing_from_search(self):
        self.app.choose_chat()
        self.app.root.focus_get.return_value = NS(name='search')
        self.loaded([msg(9, 'Welcome')])
        self.app.editor.focus_set.assert_not_called()

    def test_keyboard_focus_still_moves_from_same_list(self):
        self.app.choose_chat()
        self.loaded([msg(9, 'Welcome')])
        self.app.editor.focus_set.assert_called_once()

    def test_edit_and_delete_change_inactive_chat_peek_and_offline_copy(self):
        app = self.app
        app.account_change(('a', 'edit', (7, msg(9, 'Corrected'))))
        app.account_change(('a', 'delete', (7, [10])))
        self.assertEqual(ChatPeek(app, app.chats[0]).lines, ['Corrected'])
        self.assertEqual([m.text for m in snapshot(app)[3][7]], ['Corrected'])
        self.assertEqual(app._history_cache['b', 7][0].text, 'Other account')

    def test_peerless_delete_skips_channels_and_other_accounts(self):
        app = self.app
        channel = -1000000000007
        app._history_cache['a', channel] = [msg(10, 'Keep')]
        app.account_change(('a', 'delete', (None, [10])))
        self.assertEqual([m.id for m in app._history_cache['a', 7]], [9])
        self.assertEqual(app._history_cache['a', channel][0].text, 'Keep')
        self.assertEqual(app._history_cache['b', 7][0].text, 'Other account')

    def test_outbox_refresh_of_previous_visit_cannot_overwrite_reopened_chat(self):
        app = self.app
        app.active, app._history_request_token = 7, object()
        app.worker = Mock()
        with patch('tg_ascii.desktop.asyncio.wait_for', new=lambda op, _: op):
            app.refresh_open_history('a', 7)
        operation, loaded, _ = app.worker.submit.call_args.args
        operation.close()
        app._history_request_token = object()
        app.messages = [msg(9, 'Latest edit')]
        loaded([msg(9, 'Old')])
        self.assertEqual(app.messages[0].text, 'Latest edit')
        app.request_message_render.assert_not_called()

    def test_deleting_latest_live_message_removes_its_independent_list_preview(self):
        app = self.app
        app.remember_chat_preview(7, msg(10, 'Deleted offline'))
        app.account_change(('a', 'delete', (7, [10])))
        self.assertNotIn('Deleted offline', ChatPeek(app, app.chats[0]).lines)
        self.assertNotIn(7, app.service.backend.chat_previews)

    def test_edited_dialog_preview_uses_message_identity_not_old_text(self):
        import asyncio
        from collections import OrderedDict
        from tg_ascii.backend import TelegramBackend
        app = self.app
        backend = app.service.backend = object.__new__(TelegramBackend)
        backend.names = OrderedDict()
        async def dialogs(limit):
            yield NS(id=7, name='Synthetic', dialog=NS(), message=NS(id=10, message='From dialog'),
                     pinned=False, unread_count=0, entity=NS(), is_group=False, is_channel=False, archived=False)
        backend.client = NS(iter_dialogs=dialogs)
        app.chats = asyncio.run(backend.chats())
        app.account_change(('a', 'edit', (7, msg(9, 'Unrelated'))))
        self.assertEqual(backend.chat_previews[7], 'From dialog')
        app.account_change(('a', 'edit', (7, msg(10, 'Updated'))))
        self.assertEqual(backend.chat_previews[7], 'Updated')

    def dialog_backend(self, sequence):
        from collections import OrderedDict
        from tg_ascii.backend import TelegramBackend
        backend = self.app.service.backend = object.__new__(TelegramBackend)
        backend.names = OrderedDict()
        backend.client = NS(iter_dialogs=sequence)
        return backend

    @staticmethod
    def dialog(peer=7, text='Before'):
        return NS(id=peer, name='Synthetic', dialog=NS(), message=NS(id=10, message=text),
                  pinned=False, unread_count=0, entity=NS(), is_group=False, is_channel=False, archived=False)

    def test_slow_page_cannot_resurrect_a_deletion_or_overwrite_a_live_preview(self):
        import asyncio
        app = self.app
        async def dialogs(limit):
            yield self.dialog()
            yield self.dialog(8)
            app.account_change(('a', 'delete', (7, [10])))
            app.remember_chat_preview(8, msg(11, 'New'))
        backend = self.dialog_backend(dialogs)
        app.remember_chat_preview(7, msg(10, 'Before'))
        asyncio.run(backend.chats())
        self.assertNotIn(7, backend.chat_previews)
        self.assertEqual(backend.chat_previews[8], 'New')

    def test_concurrent_newer_dialog_query_keeps_its_preview(self):
        import asyncio
        async def dialogs(limit):
            yield self.dialog()
            backend.client.iter_dialogs = latest
            await backend.chats()
        async def latest(limit):
            yield self.dialog(text='After')
        backend = self.dialog_backend(dialogs)
        asyncio.run(backend.chats())
        self.assertEqual(backend.chat_previews[7], 'After')
