"""3.5: a forum's topics and conversations live in the main window.

Drives the real desktop window with the demo account and a simulated forum
(the published forum contract only). Data goes to a temporary folder.
"""
import gc
import os
import tempfile
import time
import tkinter as tk
import unittest
from unittest import mock

from tg_ascii.backend import Chat, Message
from tg_ascii.peer_tools import HistoryPage

FORUM = -1009


def topics():
    rows = [dict(id=1, title='General', pinned=True), dict(id=2, title='Avisos'), dict(id=3, title='Fotos')]
    for row in rows:
        row.update(closed=False, hidden=False, unread_count=0, can_send=True, can_edit=False,
                   can_pin=False, can_delete=False, can_hide=False)
    return rows


class ForumPaneWindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = tempfile.TemporaryDirectory()
        cls.env = mock.patch.dict(os.environ, {'TG_ASCII_DATA_DIR': cls.data.name})
        cls.env.start()

    @classmethod
    def tearDownClass(cls):
        gc.collect()
        cls.env.stop()
        cls.data.cleanup()

    def setUp(self):
        # Drop prior demo interpreters on their owner thread before starting a worker.
        gc.collect()
        try:
            self.root = tk.Tk()
        except tk.TclError:
            self.skipTest('no display')
        self.root.geometry('1100x760')
        from tg_ascii.desktop import Desktop
        self.app = Desktop(self.root, demo=True)
        self.errors = []
        self.wait(lambda: getattr(self.app, 'stage', None) == 'ready' and hasattr(self.app, 'chat_list'), 20)
        self.install_forum()

    def tearDown(self):
        try:
            self.app.closing = True
            from tg_ascii.interface_windows import close_chat_windows
            close_chat_windows(self.app)
            self.app.worker.stop() if hasattr(self.app.worker, 'stop') else None
        finally:
            for job in self.root.tk.call('after', 'info'):
                self.root.after_cancel(job)
            try:
                self.root.destroy()
            except tk.TclError:
                # Another suite may have released a Tcl command first; the window still goes.
                self.root.tk.call('destroy', '.')

    def wait(self, condition, seconds=15.0):
        # Generous for slow (emulated) test machines; returns as soon as it holds.
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            self.root.update()
            if condition():
                return True
            time.sleep(0.02)
        self.fail('timed out')

    def settle(self, seconds=0.4):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            self.root.update()
            time.sleep(0.02)

    def install_forum(self):
        backend = self.app.service.backend
        base = type(backend)

        class Simulated(base):
            # Demo data lacks some network features; they answer "nothing".
            def __getattr__(self, name):
                if name.startswith('_'):
                    raise AttributeError(name)

                async def nothing(*_, **__):
                    return None
                return nothing
        backend.__class__ = Simulated
        rows = topics()
        backend.messages[FORUM] = [Message(100 + i, 'Ana', f'tema {t} mensaje {i}', '12:%02d' % i, topic_id=t)
                                   for i, t in enumerate([1, 2, 3] * 12)]
        self.calls = calls = []

        async def forum_topics(peer, query='', cursor=None, limit=50):
            calls.append(('topics', peer))
            return {'topics': [dict(r) for r in rows if query.lower() in r['title'].lower()],
                    'next_cursor': None, 'can_create': False}

        async def forum_topic(peer, topic_id):
            return dict(next(r for r in rows if r['id'] == topic_id))

        async def forum_history(peer, topic_id, before=0, limit=80, *, around=None):
            calls.append(('history', peer, topic_id, around))
            return HistoryPage([m for m in backend.messages[peer] if (m.topic_id or 1) == topic_id])

        async def forum_mark_read(peer, topic_id, max_id):
            return True

        async def message_context(peer, ident):
            return list(backend.messages[peer])
        for function in (forum_topics, forum_topic, forum_history, forum_mark_read, message_context):
            setattr(backend, function.__name__, function)
        self.app.show_error = self.errors.append
        self.chat = Chat(FORUM, 'Club', kind='group', forum=True)
        self.app.chats.append(self.chat)
        self.app.demo = False  # forums are not part of the demo; the backend stays local
        self.app.render_chats()

    def toplevels(self):
        return [w for w in self.root.winfo_children() if isinstance(w, tk.Toplevel) and w.winfo_viewable()]

    def open_topic(self, ident):
        pane = self.app._forum_pane
        self.wait(lambda: pane.browser is not None and pane.browser.tree.exists(str(ident)))
        pane.browser.tree.selection_set(str(ident))
        pane.browser.open_selected()
        self.wait(lambda: pane.view is not None and pane.view.topic_id == ident and pane.view.messages)
        self.settle(0.2)
        return pane.view

    def test_topics_and_conversations_stay_in_the_main_window(self):
        windows = len(self.toplevels())
        self.app.open_resolved(self.chat)
        pane = self.app._forum_pane
        self.wait(lambda: pane.browser is not None and pane.browser.tree.get_children() == ('1', '2', '3'))
        self.assertTrue(pane.shown())
        from tg_ascii.read_visibility import visible_message_ids
        self.assertEqual(visible_message_ids(self.app), [])  # the covered forum history is not "seen"
        view = self.open_topic(2)
        self.assertTrue(view.embedded)
        self.assertIs(view.window.winfo_toplevel(), self.root)
        self.assertTrue(all((m.topic_id or 1) == 2 for m in view.messages))
        self.assertTrue(view.editor.winfo_ismapped() and view.send_button.winfo_ismapped())
        self.assertEqual(pane.heading.get(), 'Club › Avisos')
        self.assertEqual(len(self.toplevels()), windows)

    def test_drafts_and_positions_per_topic_survive_switching(self):
        self.app.open_resolved(self.chat)
        view = self.open_topic(2)
        view.editor.insert('1.0', 'borrador 2')
        view.editor.edit_modified(True)
        view.editor.event_generate('<<Modified>>')
        view.scroll_messages('moveto', 0)
        self.settle(0.2)
        top, bottom = view.view_position()
        self.app._forum_pane.back()
        other = self.open_topic(3)
        self.assertEqual(other.editor.get('1.0', 'end-1c'), '')
        self.app._forum_pane.back()
        again = self.open_topic(2)
        self.assertEqual(again.editor.get('1.0', 'end-1c'), 'borrador 2')
        if not bottom:  # only when the page is taller than the area
            self.assertAlmostEqual(again.view_position()[0], top, places=2)

    def test_heading_released_when_pane_destroyed(self):
        self.app.open_resolved(self.chat)
        pane = self.app._forum_pane
        self.wait(lambda: pane.browser is not None and pane.browser.rows)
        name = str(pane.heading)
        pane.frame.destroy()
        self.assertIsNone(pane.heading._tk)
        self.assertFalse(self.root.getboolean(self.root.tk.call('info', 'exists', name)))

    def test_topic_cloud_push_live_editor_and_concurrent_local_typing(self):
        backend, account = self.app.service.backend, self.app.ui_account
        backend.save_draft = mock.AsyncMock(return_value=True)
        backend.chat_header = mock.AsyncMock(return_value=dict(status='', mini=False, commands=[], emoji=None))
        self.app.open_resolved(self.chat)
        view = self.open_topic(2)
        def receive(topic, text):
            self.app.account_change((account, 'topic_draft', (FORUM, topic, dict(text=text))))
        receive(2, 'server')
        self.assertEqual(view.editor.get('1.0', 'end-1c'), 'server')
        self.assertIn('server', self.app._forum_pane.browser.tree.item('2', 'text'))
        receive(3, 'other')
        self.assertEqual(view.editor.get('1.0', 'end-1c'), 'server')
        view.editor.insert('end-1c', ' local')
        view.editor.edit_modified(True)
        receive(2, 'stale')
        self.assertEqual(view.editor.get('1.0', 'end-1c'), 'server local')
        self.wait(lambda: backend.save_draft.await_count)
        backend.save_draft.assert_awaited_once_with(FORUM, 'server local', [], [], None, topic_id=2)
        self.app._forum_pane.back()
        other = self.open_topic(3)
        self.assertEqual(other.editor.get('1.0', 'end-1c'), 'other')
        receive(3, '')
        self.assertEqual(other.editor.get('1.0', 'end-1c'), '')
        self.assertIsNone(self.app.draft_manager.store.get(account, FORUM))
        self.assertEqual(backend.save_draft.await_count, 1)
        self.assertFalse(self.errors)

    def start_send(self):
        backend, account = self.app.service.backend, self.app.ui_account
        backend.chat_header = mock.AsyncMock(return_value=dict(status='', mini=False, commands=[], emoji=None))
        backend.save_draft = mock.AsyncMock(return_value=True)
        self.app.open_resolved(self.chat)
        view = self.open_topic(2)
        view.editor.insert('1.0', 'outgoing')
        view.persist_draft()
        self.wait(lambda: backend.save_draft.await_count == 1)
        backend.save_draft.reset_mock()
        requests = []
        def capture(operation, success, failure, **_):
            operation.close()
            requests.append((success, failure))
        with mock.patch.object(view, 'call', capture):
            view.send()
        self.assertTrue(view.busy)
        return view, requests[0]

    def test_topic_send_does_not_clear_new_remote_draft(self):
        view, (sent, _) = self.start_send()
        account = self.app.ui_account
        def receive(text):
            self.app.account_change((account, 'topic_draft', (FORUM, 2, dict(text=text, reply=34))))
        receive('first')
        receive('newer')
        self.assertEqual(view.editor.get('1.0', 'end-1c'), 'outgoing')
        with mock.patch.object(self.app, 'account_event'):
            sent(Message(220, 'You', 'outgoing', '11:02', topic_id=2))
        self.assertEqual(view.editor.get('1.0', 'end-1c'), 'newer')
        self.assertEqual(view.reply_to, 34)
        self.settle(0.7)
        record = self.app.draft_manager.store.get(f'topic:{account}:2', FORUM)
        self.assertEqual(record['text'], 'newer')
        self.assertFalse(record['pending'])
        self.app.service.backend.save_draft.assert_not_called()

    def test_topic_send_failure_keeps_local_text_and_remote_protection(self):
        view, (_, failed) = self.start_send()
        account = self.app.ui_account
        self.app.account_change((account, 'topic_draft', (FORUM, 2, dict(unsupported=True))))
        failed(ConnectionError('offline'))
        self.assertEqual(view.editor.get('1.0', 'end-1c'), 'outgoing')
        self.app._forum_pane.back()
        record = self.app.draft_manager.store.get(f'topic:{account}:2', FORUM)
        self.assertTrue(record['unsupported'])
        self.assertEqual(record['text'], 'outgoing')
        self.app.service.backend.save_draft.assert_not_called()

    def test_nontext_draft_badges_and_protection_survive_topic_changes(self):
        from tg_ascii.i18n import tr
        backend, account = self.app.service.backend, self.app.ui_account
        backend.save_draft = mock.AsyncMock(return_value=True)
        store = self.app.draft_manager.store
        store.put(f'topic:{account}:1', FORUM, dict(files=['private-local-filename']), pending=False)
        self.app.open_resolved(self.chat)
        view = self.open_topic(2)
        pane = self.app._forum_pane
        label = lambda topic: pane.browser.tree.item(str(topic), 'text')
        def receive(topic, **data):
            self.app.account_change((account, 'topic_draft', (FORUM, topic, data)))
        self.assertIn(tr('Draft'), label(1))
        self.assertNotIn('private-local-filename', label(1))
        receive(3, reply=27)
        self.assertIn(tr('Draft'), label(3))
        receive(2, unsupported=True)
        self.assertIn(tr('Draft'), label(2))
        self.assertTrue(view._draft_warning.winfo_manager())
        pane.back()
        view = self.open_topic(2)
        self.assertTrue(view._draft_warning.winfo_ismapped())
        self.assertIn(tr('Draft'), label(2))
        receive(2)
        self.assertFalse(view._draft_warning.winfo_manager())
        self.assertNotIn(tr('Draft'), label(2))
        view.editor.insert('1.0', 'local')
        receive(2, text='rich', unsupported=True)
        self.assertTrue(view._draft_warning.winfo_manager())
        self.assertEqual(view.editor.get('1.0', 'end-1c'), 'local')
        record = store.get(f'topic:{account}:2', FORUM)
        self.assertTrue(record['unsupported'] and record['pending'])
        backend.save_draft.assert_not_called()

    def test_other_chat_or_account_closes_the_forum_views(self):
        self.app.open_resolved(self.chat)
        view = self.open_topic(2)
        self.app.chat_list.selection_set('1')
        self.wait(lambda: self.app.active == 1)
        pane = self.app._forum_pane
        self.assertFalse(pane.frame.winfo_manager())
        self.assertTrue(view.closed)
        self.app.chat_list.selection_set(str(FORUM))
        self.wait(lambda: pane.shown())
        self.open_topic(3)
        self.app.ui_account = 'someone-else'  # what a switch looks like before its rebuild
        self.app.render_messages(False)
        self.assertIsNone(pane.view)
        self.assertFalse(pane.frame.winfo_manager())

    def test_message_jump_and_narrow_window(self):
        self.app.open_resolved(self.chat)
        pane = self.app._forum_pane
        # Topic rows and the chat's known messages arrive independently.
        # A jump before history arrives would ask the demo for a live peer.
        self.wait(lambda: pane.browser is not None and pane.browser.rows
                  and any(m.id == 102 for m in self.app.messages))
        self.app.jump_message(102, FORUM)  # message 102 belongs to topic 3
        self.wait(lambda: pane.view is not None and pane.view.topic_id == 3 and pane.view.messages)
        self.assertIn(('history', FORUM, 3, 102), self.calls)
        self.root.geometry('560x700')
        self.settle(0.5)
        self.app.adapt_chat_layout()
        self.settle(0.3)
        self.assertTrue(pane.view.editor.winfo_ismapped() and pane.view.send_button.winfo_ismapped())
        pane.back()
        self.settle(0.2)
        self.assertLessEqual(pane.browser.tree.winfo_width(), self.root.winfo_width())

    def test_global_search_opens_the_matching_topic_from_another_chat(self):
        backend = self.app.service.backend
        message = next(m for m in backend.messages[FORUM] if m.id == 102)
        # The initial demo refresh may finish after install_forum and replace its chat list.
        self.wait(lambda: not self.app._refresh_pending)
        if self.chat not in self.app.chats:
            self.app.chats.append(self.chat)
        self.chat.archived = True
        self.app.render_chats()
        backend.chat_header = mock.AsyncMock(return_value=dict(status='', mini=False, commands=[], emoji=None))
        backend.global_messages = mock.AsyncMock(return_value=([(FORUM, 'Club', message)], None))
        self.app.search_filters = dict(scope='groups', archived=True)
        self.app.search.set('mensaje')
        self.app.run_global_search()
        key = f'm{FORUM}:102'
        self.wait(lambda: self.app.global_results.exists(key) and not self.app.busy)
        self.app.global_results.selection_set(key)
        self.app.open_search_result()
        self.wait(lambda: ('history', FORUM, 3, 102) in self.calls)
        self.assertEqual(self.app._forum_pane.view.topic_id, 3)
        self.assertNotIn(('history', FORUM, 3, None), self.calls)
        self.assertTrue(self.app.archive_view)
        self.assertFalse(self.errors)

    def test_view_as_messages_and_topics_button(self):
        self.app.open_resolved(self.chat)
        pane = self.app._forum_pane
        self.wait(lambda: pane.shown())
        pane.view_as_messages()
        self.settle(0.2)
        self.assertFalse(pane.frame.winfo_manager())
        self.assertTrue(self.app.history_canvas.winfo_ismapped())
        self.app.topics_button.invoke()
        self.assertTrue(pane.shown())

    def test_download_from_a_topic_keeps_running_after_going_back(self):
        backend = self.app.service.backend
        gate = {'open': False}
        target = os.path.join(self.data.name, 'informe.pdf')

        async def media_message(peer, ident):
            return next(m for m in backend.messages[peer] if m.id == ident)

        async def download_media(media, destination, progress=None):
            import asyncio
            if progress:
                progress(1, 4)
            while not gate['open']:
                await asyncio.sleep(0.02)
            with open(destination, 'wb') as stream:
                stream.write(b'pdf')
            return destination
        backend.media_message, backend.download_media = media_message, download_media
        message = backend.messages[FORUM][1]  # topic 2
        message.media, message.filename, message.media_kind = object(), 'informe.pdf', 'document'
        self.app.open_resolved(self.chat)
        view = self.open_topic(2)
        with mock.patch('tg_ascii.app_dialogs.filedialog.asksaveasfilename', return_value=target):
            view.save_media(next(m for m in view.messages if m.id == message.id))
        center = self.app._download_center
        self.wait(lambda: center.indicator is not None and center.indicator.winfo_manager() == 'pack')
        self.assertIn('informe.pdf', center.indicator.cget('text'))
        # The download callback retains the closed view. Its Tk variable must
        # already be gone before a worker drops the last reference to the view.
        status_name = str(view.status)
        self.assertTrue(self.root.getboolean(self.root.tk.call('info', 'exists', status_name)))
        self.app._forum_pane.back()  # keep navigating: the transfer is the window's, not the topic's
        self.assertFalse(self.root.getboolean(self.root.tk.call('info', 'exists', status_name)))
        late_request = mock.Mock()
        view.call(late_request, self.fail, 'Loading...')
        late_request.close.assert_called_once_with()
        self.settle(0.2)
        job = center.queue.jobs[-1]
        self.assertEqual(job.state, 'running')
        gate['open'] = True
        self.wait(lambda: job.state == 'done')
        self.assertTrue(os.path.isfile(target))
        self.assertEqual([name for name in os.listdir(self.data.name) if name.startswith('.tg-export-')], [])
        self.wait(lambda: center.indicator.winfo_manager() == '')

    def test_explicit_new_window_still_opens_one(self):
        from tg_ascii.desktop_forums import open_topic
        self.app.open_resolved(self.chat)
        pane = self.app._forum_pane
        self.wait(lambda: pane.browser is not None and pane.browser.rows)
        window = open_topic(self.app, self.app.ui_account, FORUM, pane.browser.row(2), window=True)
        try:
            self.assertFalse(window.embedded)
            self.assertIsInstance(window.window, tk.Toplevel)
            self.assertIsNone(pane.view)
        finally:
            window.close()


if __name__ == '__main__':
    unittest.main()
