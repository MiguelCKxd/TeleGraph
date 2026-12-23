"""Debounce, stale search results and navigation after a slow jump."""
import tkinter as tk
from types import SimpleNamespace as NS
from unittest import TestCase
from unittest.mock import AsyncMock, Mock, patch

from tg_ascii.backend import Chat, Message
from tg_ascii.desktop import Desktop
from tg_ascii.desktop_chat_search import install


class SearchTests(TestCase):
    def setUp(self):
        root = self.root = tk.Tk()
        self.addCleanup(root.destroy)
        root.withdraw()
        header = tk.Frame(root)
        header.pack()
        self.pending = []
        def submit(op, success, failure):
            op.close()
            handle = Mock()
            self.pending.append((success, handle))
            return handle
        app = NS(root=root, active=7, ui_account='a', editor=tk.Text(root),
                 worker=NS(submit=submit), service=NS(backend=NS(search_chat=AsyncMock())))
        bar = self.bar = install(app, root, header)
        self.addCleanup(bar.close, False)
        bar.open()
        bar.query.set('first')
        self.timer = bar._timer
        self.addCleanup(bar.frame.after_cancel, self.timer)
        bar.run()
        self.page = {'messages': [Message(i, 'Synthetic', 'first', '') for i in (9, 8)]}
        bar.jump = Mock()

    def test_change_during_request_invalidates_old_answer_before_next_debounce(self):
        callback, handle = self.pending[0]
        self.bar.query.set('second')
        callback(self.page)
        self.bar.jump.assert_not_called()
        handle.cancel.assert_called_once()
        self.assertFalse(self.bar.session.results)

    def test_return_during_debounce_searches_new_words_instead_of_jumping_in_old_results(self):
        self.pending[0][0](self.page)
        self.bar.jump.reset_mock()
        self.bar.query.set('second')
        self.bar.older()
        self.bar.jump.assert_not_called()
        self.assertEqual(self.bar.session.query, 'second')
        self.assertEqual(len(self.pending), 2)
        self.assertIsNone(self.bar._timer)

    def test_writing_still_searches_once_after_the_typing_pause(self):
        with patch('tg_ascii.desktop_chat_search.DEBOUNCE_MS', 1):
            self.bar.query.set('second')
            self.bar.query.set('third')
            self.root.after(25, self.root.quit)
            self.root.mainloop()
        self.assertEqual(len(self.pending), 2)
        self.assertEqual(self.bar.session.query, 'third')
        self.assertIsNone(self.bar._timer)

    def test_immediate_search_removes_the_pending_tcl_command(self):
        outstanding = self.root.tk.call('after', 'info')
        self.assertNotIn(self.timer, outstanding)


class JumpTests(TestCase):
    def test_late_context_cannot_replace_the_chat_opened_after_unlock(self):
        app = object.__new__(Desktop)
        app.demo = app.busy = app.closed = app.closing = False
        app.active, app.ui_account, app.service = 7, 'a', NS(backend=NS())
        app.chats = [Chat(7, 'One'), Chat(8, 'Two')]
        app.messages, app.drafts, app.attachment = [], {}, None
        app.root, app.editor = Mock(), Mock()
        app.jump_loaded = Mock(return_value=False)
        app.render_messages = app.save_custom_draft = app.restore_draft = app.adapt_chat_layout = Mock()
        app._history_request_token = object()
        results = []
        def call(op, callback, status):
            op.close()
            results.append(callback)
        app.call = call
        with patch('tg_ascii.desktop_forums.forum_jump', return_value=False), \
                patch('tg_ascii.desktop_saved.leave_browser'), patch('tg_ascii.desktop_saved.sync_browser'):
            app.jump_message(99, 7)
            app.active, app._history_request_token = 8, object()
            results[0](([Message(99, 'Synthetic', 'old', '')], 'One', NS()))
        self.assertEqual(app.active, 8)
        self.assertNotIn(8, app.drafts)
        app.render_messages.assert_not_called()


def tearDownModule():
    # Keep Tk interpreter cleanup on the UI thread.
    import gc
    gc.collect()
