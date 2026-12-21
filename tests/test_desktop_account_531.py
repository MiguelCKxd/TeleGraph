"""Desktop 5.3.1 integration with synthetic account, topic and audio data only."""
import asyncio
import gc
from pathlib import Path
import tempfile
import tkinter as tk
from tkinter import ttk
from types import SimpleNamespace as NS
import unittest
from unittest.mock import ANY, AsyncMock, Mock, patch

from tg_ascii import account_tools as api, desktop_business as business, desktop_discovery as discovery
from tg_ascii import desktop_ringtones as sounds, desktop_topic_drafts as topics
from tg_ascii.desktop_poll_votes import PollNavigator
from tg_ascii.drafts import DraftManager, DraftStore
from tg_ascii.i18n import tr

CHAT = -1001234567100


def tearDownModule():
    # Let the owner thread reclaim callbacks retaining the synthetic Tk windows.
    gc.collect()


class Worker:
    @staticmethod
    def submit(request, done, failed):
        try:
            result = asyncio.run(request)
        except Exception as error:
            failed(error)
        else:
            done(result)


class DraftTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.store = DraftStore(directory.name)
        self.backend = NS(save_draft=AsyncMock(), fetch_drafts=AsyncMock(), _draft_versions={})
        service = NS(backend=self.backend, entries={'a': True}, services={'a': NS(backend=self.backend)})
        self.app = NS(service=service, worker=Worker(), demo=False, ui_account='a', active=None, stage='ready',
                      drafts={}, rich_drafts={}, format_drafts={}, show_error=Mock())
        self.manager = DraftManager(self.app, self.store)
        self.manager.failed = Mock()

    def test_topic_temporary_attachments_survive_removing_the_source(self):
        self.app.media_temps = []
        window = NS(app=self.app, account='a', draft_store=self.store, peer=CHAT, topic_id=2,
                    draft_account='topic:a:2')
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'paste.jpg'
            path.write_bytes(b'local clipboard attachment')
            self.app.media_temps.append(NS(name=folder))
            topics.persist(window, None, dict(files=[str(path)]), capture_only=True)
            self.store.flush()
        reopened = DraftStore(self.store.path.parent).get(window.draft_account, CHAT)
        self.assertEqual(Path(reopened['files'][0]).read_bytes(), b'local clipboard attachment')
        self.assertFalse(reopened['pending'])

    def test_scoped_snapshot_then_clear_preserves_parent_and_local_files(self):
        self.backend.fetch_drafts.return_value = {CHAT: dict(text='chat'),
            (CHAT, 2): dict(text='test', reply=98, formats=[(0, 1, 'pre', 'c'), (1, 3, 'date', '12:0')]),
            (CHAT, 3): dict(text='sibling')}
        self.manager.pull()
        self.assertEqual(self.app.drafts[CHAT], ('chat', None))
        self.assertEqual(self.store.get('topic:a:2', CHAT)['reply'], 98)
        self.assertEqual(len(self.store.get('topic:a:2', CHAT)['formats']), 2)
        old = self.store.get('topic:a:2', CHAT)
        old['files'] = ['sample']
        self.store.put('topic:a:2', CHAT, old)
        self.backend.fetch_drafts.return_value.pop((CHAT, 2))
        self.manager.pull(force=True)
        self.assertEqual(self.store.get('topic:a:2', CHAT)['text'], '')
        self.assertEqual(self.store.get('topic:a:2', CHAT)['files'], ['sample'])
        self.assertEqual(self.store.get('topic:a:3', CHAT)['text'], 'sibling')
        self.assertEqual(self.store.get('a', CHAT)['text'], 'chat')
        self.backend.save_draft.assert_not_called()

    def test_push_beats_late_snapshot_and_pending_text_beats_push(self):
        async def late():
            self.backend._draft_versions[(CHAT, 7)] = 1
            return {(CHAT, 7): dict(text='stale')}
        self.backend.fetch_drafts.side_effect = late
        self.manager.pull()
        self.assertIsNone(self.store.get('topic:a:7', CHAT))
        topics.apply_remote(self.manager, 'a', CHAT, 7, dict(text='new'))
        self.assertEqual(self.store.get('topic:a:7', CHAT)['text'], 'new')
        self.store.put('topic:a:7', CHAT, dict(text='mine', topic_sync=True), pending=True)
        topics.apply_remote(self.manager, 'a', CHAT, 7, dict(text='other'))
        self.assertEqual(self.store.get('topic:a:7', CHAT)['text'], 'mine')
        topics.apply_remote(self.manager, 'b', CHAT, 7, dict(text='unknown'))
        self.assertIsNone(self.store.get('topic:b:7', CHAT))

    def test_legacy_or_duplicate_slots_not_uploaded_and_exact_logout(self):
        for owner in ('topic:a:1', 'topic:a:1:2', 'thread:a:12', 'topic:aa:1', 'topic:a:1:2:3'):
            self.store.put(owner, CHAT, dict(text='legacy'), pending=True)
        blank = topics.edited_record(None, dict(text=''))
        self.assertFalse(blank['pending'])
        legacy = self.store.get('topic:a:1', CHAT)
        unchanged = topics.edited_record(legacy, dict(text='legacy'))
        self.assertFalse(unchanged.get('topic_sync'))
        self.assertFalse(topics.edited_record(legacy, dict(text=''))['pending'])
        asyncio.run(self.manager.sync_pending())
        self.backend.save_draft.assert_not_called()
        self.store.remove_account('a')
        self.assertEqual(set(self.store.records), {'topic:aa:1', 'topic:a:1:2:3'})

    def test_offline_retry_preserves_rich_draft_and_clears_exact_topic(self):
        record = topics.edited_record(None, dict(text='draft', reply=23, formats=[(0, 3, 'pre', 'swift')]))
        self.store.put('topic:a:8', CHAT, record)
        self.store.put('topic:a:9', CHAT, dict(text='other', topic_sync=True, unsupported=True), pending=True)
        self.backend.save_draft.side_effect = OSError()
        with self.assertRaises(OSError):
            asyncio.run(self.manager.sync_pending('a'))
        self.store.flush()
        self.manager.store = self.store = DraftStore(self.store.path.parent)
        self.assertTrue(self.store.get('topic:a:8', CHAT)['pending'])
        self.backend.save_draft.side_effect = None
        asyncio.run(self.manager.sync_pending('a'))
        self.backend.save_draft.assert_awaited_with(CHAT, 'draft', [(0, 3, 'pre', 'swift')], [], 23, topic_id=8)
        self.assertFalse(self.store.get('topic:a:8', CHAT)['pending'])
        self.assertTrue(self.store.get('topic:a:9', CHAT)['pending'])
        clear = topics.edited_record(self.store.get('topic:a:8', CHAT), dict(text=''))
        self.store.put('topic:a:8', CHAT, clear)
        asyncio.run(self.manager.sync_pending('a'))
        self.backend.save_draft.assert_awaited_with(CHAT, '', [], [], None, topic_id=8)
        self.assertEqual(self.backend.save_draft.await_count, 3)


class ValidationTests(unittest.TestCase):
    def test_poll_worker_stops_before_marking_or_fetching_more_after_context_change(self):
        from telethon import types
        # Simulate the message loop and the RPC boundary, independent of Tk.
        # The worker must not reach for a widget to validate the context.
        for change in ('account', 'topic', 'backend', 'logout', 'switch', 'closed'):
            with self.subTest(change=change):
                client = AsyncMock()
                backend = NS(client=client, _poll_offsets={(CHAT, 4): 24})
                app = NS(ui_account='a', active=CHAT, worker=Mock(), service=NS(backend=backend),
                         status=Mock(), topic_id=4, topic=dict(unread_poll_votes=3), busy=False,
                         messages=[NS(unread_poll_votes=True)], _logging_out_accounts=set())
                nav = PollNavigator.__new__(PollNavigator)
                nav.view, nav.focused = app, lambda: True
                nav.key, nav.count = ('a', CHAT, 4, backend), 3
                nav.busy = nav.timer = nav.expiry = None

                async def resolve(_):
                    if change == 'account':
                        app.ui_account = 'b'
                    if change == 'backend':
                        app.service.backend = NS()
                    if change == 'logout':
                        app._logging_out_accounts.add('a')
                    if change == 'switch':
                        app._switching_account = True
                    return types.InputPeerChannel(1234567100, 0)

                async def page(_):
                    if change == 'topic':
                        app.topic_id = 5
                    if change == 'closed':
                        app.closed = True
                    return NS(offset=1 if client.await_count == 1 else 0)

                client.get_input_entity.side_effect = resolve
                client.side_effect = page
                nav.request('all')
                operation, _, failed = app.worker.submit.call_args.args
                with self.assertRaises(ValueError) as error:
                    asyncio.run(operation)
                failed(error.exception)
                self.assertIsNone(nav.busy)
                self.assertEqual(client.await_count, int(change in ('topic', 'closed')))
                self.assertEqual(backend._poll_offsets, {(CHAT, 4): 24})
                self.assertEqual(app.topic['unread_poll_votes'], 3)
                self.assertTrue(app.messages[0].unread_poll_votes)
                app.status.set.assert_not_called()

    def test_pinned_topic_checks_session_without_recreating_it_on_logout(self):
        backend = NS()
        services = {'a': NS(backend=backend)}
        owner = NS(ui_account='b', service=NS(current='b', services=services))
        topic = NS(app=owner, ui_account='a', service=NS(backend=backend))
        sounds.validate_account(topic, 'a', backend)
        services['a'] = NS(backend=NS())
        with self.assertRaises(ValueError):
            sounds.validate_account(topic, 'a', backend)
        services.clear()
        with self.assertRaises(ValueError):
            sounds.validate_account(topic, 'a', backend)
        self.assertEqual(services, {})

    def test_business_shifts_roundtrip_cross_midnight_and_week(self):
        days = ['09:00-14:00, 16:00-20:00', '', '00:00-24:00', '', '', '', '23:30-00:45']
        hours = business.parse_hours(days)
        self.assertEqual(hours, [[540, 840], [960, 1200], [2880, 4320], [10050, 10125]])
        restored = business.parse_hours(business.format_hours(hours))
        self.assertEqual(api.intervals(restored), api.intervals(hours))
        self.assertEqual(business.format_hours([]), [''] * 7)
        for text in ('25:00-04:00', '03:30-02:67', '08:00-08:00', '08:00-24:01', 'bad'):
            with self.assertRaises(ValueError):
                business.parse_hours([text] + [''] * 6)

    def test_location_optional_pair_zero_comma_and_invalid(self):
        self.assertEqual(business.parse_location('A', '0', '-0,5'), ('A', 0., -.5))
        self.assertEqual(business.parse_location('', '', ''), ('', None, None))
        for values in (('A', '1', ''), ('', '1', '2'), ('A', '1', 'nan'), ('A', '95', '0'), ('x'*97, '', '')):
            with self.assertRaises(ValueError):
                business.parse_location(*values)

    def test_date_range_validates_and_includes_end_of_day(self):
        self.assertEqual(discovery.date_range('', ''), (0, 0))
        first, last = discovery.date_range('2026-07-26', '2026-07-26')
        self.assertEqual(last - first, 86399)
        for values in [('2026-02-29', ''), ('2026-05-01', '2026-04-30'), ('', '2100-01-02')]:
            with self.assertRaises(ValueError):
                discovery.date_range(*values)

    def test_read_sound_limits(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / 'short.ogg'
            path.write_bytes(b'1234')
            self.assertEqual(sounds.read_sound(path, 4), 'MTIzNA==')
            with self.assertRaises(ValueError):
                sounds.read_sound(path, 3)

    def test_incoming_tone_playback_and_fallback_on_failure(self):
        backend = object()
        app = NS(root=Mock(), closed=False, closing=False, worker=Worker(),
                 service=NS(entries={'a': {}}, service=lambda _: NS(backend=backend)),
                 preferences=NS(values=dict(notify_sound=True, notifications=True)))
        playback = NS(stop=Mock(), done=NS(is_set=lambda: True), error=None)
        with patch.object(api, 'tone_preview', AsyncMock(return_value=dict(base64='MTIzNA=='))) as fetch, \
                patch.object(sounds, 'play', return_value=playback) as play:
            sounds.notice(app, app, 'a', backend, 'ringtone:1')
            play.assert_called_once_with(app, b'1234')
            app.root.bell.assert_not_called()
            fetch.side_effect = OSError()
            sounds.notice(app, app, 'a', backend, 'ringtone:1')
            app.root.bell.assert_called_once()
            self.assertIsNone(app._notice_tone)
            app.service.entries.clear()
            sounds.notice(app, app, 'a', backend, 'ringtone:1')
            app.root.bell.assert_called_once()
            self.assertEqual(play.call_count, 1)

    def test_audio_uses_in_memory_stream(self):
        from tg_ascii.audio_engine import AudioJob
        import io
        sf, sd = unittest.mock.MagicMock(), unittest.mock.MagicMock()
        stream = sf.SoundFile.return_value.__enter__.return_value
        stream.samplerate, stream.channels, stream.frames = 48000, 1, 9600
        stream.buffer_read.side_effect = [bytes(100), b'']
        with patch('tg_ascii.audio_engine.libraries', return_value=(sd, sf)):
            job = AudioJob().play(b'sample')
            self.assertTrue(job.done.wait(2))
            self.assertIsNone(job.error)
            self.assertIsInstance(sf.SoundFile.call_args.args[0], io.BytesIO)
            sd.RawOutputStream.return_value.__enter__.return_value.write.assert_called_once_with(bytes(100))

    def test_tone_from_message_not_protected_or_expiring(self):
        app = NS(ui_account='a', service=NS(backend=object()), busy=False,
                 status=Mock(), call=lambda op, done, _: Worker.submit(op, done, self.fail))
        sound = NS(id=45, media_kind='audio', protected=True)
        options = []
        sounds.message_option(app, sound, CHAT, options, lambda: True)
        self.assertFalse(options)
        sound.protected = False
        sound.ttl_seconds = 3
        sounds.message_option(app, sound, CHAT, options, lambda: True)
        self.assertFalse(options)
        sound.ttl_seconds = None
        sounds.message_option(app, sound, CHAT, options, lambda: True)
        self.assertEqual(len(options), 1)
        with patch.object(api, 'tone_change', AsyncMock()) as change:
            options[0][1]()
            change.assert_awaited_once_with(app.service.backend, 'save', peer=CHAT, message_id=45, validate=ANY)
            app.ui_account = 'b'
            options[0][1]()
            self.assertEqual(change.await_count, 1)

    def test_tone_from_message_not_saved_after_waiting_for_another_account(self):
        async def run():
            backend = NS(_tone_lock=asyncio.Lock())
            app = NS(ui_account='a', service=NS(backend=backend), busy=False, call=Mock())
            options = []
            sounds.message_option(app, NS(id=45, media_kind='audio'), CHAT, options, lambda: True)
            async with backend._tone_lock:
                options[0][1]()
                delayed = asyncio.create_task(app.call.call_args.args[0])
                await asyncio.sleep(0)
                self.assertFalse(delayed.done())
                app.ui_account = 'b'
            with self.assertRaises(ValueError):
                await delayed
        with patch.object(api, 'tone_library', AsyncMock(return_value=dict(items=[], max_count=1))) as load:
            asyncio.run(run())
            load.assert_not_awaited()


def children(widget):
    for child in widget.winfo_children():
        yield child
        yield from children(child)


class WidgetTests(unittest.TestCase):
    def setUp(self):
        # Release prior synthetic interpreters on their owner thread.
        gc.collect()
        try:
            self.root = tk.Tk()
        except tk.TclError:
            self.skipTest('no display')
        self.errors = []
        self.root.report_callback_exception = lambda cls, exc, tb: self.errors.append(exc)
        self.addCleanup(self.close)
        self.root.geometry('390x290')
        self.backend = NS()
        self.app = NS(ui_account='a', active=CHAT, worker=Worker(), root=self.root, demo=False, busy=False,
                      service=NS(backend=self.backend), closed=False, closing=False,
                      show_error=self.errors.append, dialog=self.dialog, field=self.field, chats=[],
                      status=tk.StringVar(master=self.root))
        self.fields = {}
        self.root.update()

    def close(self):
        for timer in self.root.tk.call('after', 'info'):
            self.root.after_cancel(timer)
        self.root.destroy()
        # Drop the fake application and its bound methods on the Tk thread.
        self.fields.clear()
        self.app.status = None
        self.app.search = None
        self.app = None
        self.root.report_callback_exception = None
        if self.errors:
            raise self.errors[0]

    def dialog(self, title, size):
        self.window = tk.Toplevel(self.root)
        self.window.geometry(size)
        body = ttk.Frame(self.window)
        body.pack(fill='both', expand=True)
        return self.window, body

    def field(self, parent, label, value='', emoji=False):
        result = self.fields[label] = tk.StringVar(master=parent, value=value)
        result.entry = ttk.Entry(parent, textvariable=result)
        result.entry.pack(fill='x')
        return result

    def click(self, title):
        button = next(widget for widget in children(self.window)
                      if isinstance(widget, ttk.Button) and widget.cget('text') == tr(title))
        button.invoke()
        self.root.update()

    def test_business_separate_actions_and_logout(self):
        info = dict(allowed=True, address='Site', lat=0, lon=-1, timezone='Zone', hours=[],
                    zones=[dict(id='Zone', name='Z', offset=0)])
        with patch.object(api, 'business_info', AsyncMock(return_value=info)), \
                patch.object(api, 'business_hours', AsyncMock()) as hours, \
                patch.object(api, 'business_location', AsyncMock()) as location:
            business.business_dialog(self.app)
            self.root.update()
            self.fields['Monday'].set('09:00-14:00')
            self.click('Save opening hours')
            hours.assert_awaited_once_with(self.backend, 'Zone', [[540, 840]])
            location.assert_not_called()
            self.click('Save location')
            location.assert_awaited_once_with(self.backend, 'Site', 0, -1)
            self.app.ui_account = 'b'
            self.click('Save location')
            self.assertEqual(location.await_count, 1)

    def test_business_denied_keeps_editor_closed(self):
        with patch.object(api, 'business_info', AsyncMock(return_value=dict(allowed=False))):
            business.business_dialog(self.app)
            self.root.update()
            self.assertFalse(self.fields)

    def test_business_lock_fields_during_save_and_recover_after_error(self):
        info = dict(allowed=True, address='Site', lat=0, lon=-1, timezone='Zone', hours=[],
                    zones=[dict(id='Zone', name='Z', offset=0)])
        with patch.object(api, 'business_info', AsyncMock(return_value=info)), \
                patch.object(api, 'business_hours', AsyncMock(side_effect=OSError('offline'))):
            business.business_dialog(self.app)
            self.root.update()
            field = self.fields['Monday']
            field.set('09:00-14:00')
            pending = []
            self.app.worker = NS(submit=lambda *args: pending.append(args))
            self.click('Save opening hours')
            request = pending.pop()
            try:
                self.assertTrue(field.entry.instate(['disabled']))
                zone = next(w for w in children(self.window) if isinstance(w, ttk.Combobox))
                self.assertTrue(zone.instate(['disabled']))
            finally:
                Worker.submit(*request)
            self.assertFalse(field.entry.instate(['disabled']))
            self.assertTrue(zone.instate(['readonly', '!disabled']))
            self.assertEqual(field.get(), '09:00-14:00')

    def search_ui(self):
        from tg_ascii.desktop import Desktop
        app = self.app
        app.search = tk.StringVar(master=self.root)
        app.search.entry = ttk.Entry(self.root, textvariable=app.search)
        app.search.entry.pack()
        app.run_global_search = lambda more=False: Desktop.run_global_search(app, more)
        app.cancel_global_search = lambda: Desktop.cancel_global_search(app)
        app.global_results = ttk.Treeview(self.root)
        app.search_more = ttk.Button(self.root, command=lambda: app.run_global_search(app.search_offset is not None))
        app.search_offset = None
        discovery.install_filters(app)
        self.backend.search_public = AsyncMock()
        return app

    def test_search_filters_page_dedup_without_public_lookup(self):
        app = self.search_ui()
        row = CHAT, 'A', NS(id=5, text='one', raw_text='')
        self.backend.global_messages = AsyncMock(side_effect=[([row], ('cursor',)), ([row], None)])
        app.search_filter_button.invoke()
        self.root.update()
        media, scope = [widget for widget in children(self.window) if isinstance(widget, ttk.Combobox)]
        media.current(list(discovery.KINDS).index('polls'))
        scope.current(2)
        self.click('Apply')
        self.backend.global_messages.assert_awaited_with('', None, kind='polls', scope='groups')
        app.run_global_search(True)
        self.backend.global_messages.assert_awaited_with('', ('cursor',), kind='polls', scope='groups')
        self.assertEqual(len(app.global_results.get_children()), 1)
        self.backend.search_public.assert_not_called()

    def test_retry_resets_rejected_offset_but_keeps_filters_and_transient_page(self):
        from telethon import errors
        app = self.search_ui()
        app.search_filters = dict(kind='polls', scope='groups', archived=True)
        app.search.set('term')
        row = lambda ident: (CHAT, 'A', NS(id=ident, text='one', raw_text=''))
        self.backend.global_messages = AsyncMock(side_effect=[
            ([row(10)], ('page',)), OSError('offline'), errors.OffsetPeerIdInvalidError(None),
            ([row(20)], ('new',)), ([row(21)], None)])
        app.run_global_search()
        app.search_more.invoke()
        self.assertEqual(app.search_more.cget('text'), tr('Retry'))
        self.assertEqual(app.search_offset, ('page',))
        app.search_more.invoke()
        self.assertIsNone(app.search_offset)
        self.assertEqual(app.global_results.get_children(), (f'm{CHAT}:10',))
        app.search_more.invoke()
        self.backend.global_messages.assert_awaited_with('term', None, **app.search_filters)
        self.assertEqual(app.search_more.cget('text'), tr('More'))
        self.assertEqual(app.global_results.get_children(), (f'm{CHAT}:20',))
        app.search_more.invoke()
        self.assertEqual(app.global_results.get_children(), (f'm{CHAT}:20', f'm{CHAT}:21'))
        self.assertFalse(app.search_more.winfo_manager())
        self.assertFalse(app.status.get())
        self.backend.search_public.assert_not_called()

    def test_search_result_keeps_forum_topic_and_message(self):
        from tg_ascii.desktop import Desktop
        app = self.search_ui()
        app.search_filters = dict(kind='polls')
        row = CHAT, 'A', NS(id=71, text='poll', raw_text='', topic_id=9)
        self.backend.global_messages = AsyncMock(return_value=([row], None))
        app.run_global_search()
        app.global_results.selection_set(f'm{CHAT}:71')
        with patch('tg_ascii.desktop_forums.reveal_in_context') as reveal:
            Desktop.open_search_result(app)
        reveal.assert_called_once_with(app, CHAT, 71, 9)

    def test_birthdays_lightweight_and_card_opens_from_list(self):
        data = [dict(id=11, day=3, month=4, when=1, name='B'), dict(id=14, day=2, month=4, when=0, name='A')]
        row = ttk.Frame(self.root)
        row.pack(fill='x')
        with patch.object(api, 'birthdays', AsyncMock(return_value=data)) as fetch, \
                patch('tg_ascii.contact_tools.open_contact_cards') as cards:
            discovery.install_birthdays(self.app, self.root, row)
            row.winfo_children()[-1].invoke()
            self.root.update()
            self.click('Contact card')
            cards.assert_called_once_with(self.app, [14])
            fetch.assert_awaited_once_with(self.backend)

    def test_tone_select_preview_upload_and_delete(self):
        data = dict(items=[dict(id='ringtone:1', title='Short')], max_count=8, max_duration=5, max_size=100)
        playback = NS(stop=Mock(), done=NS(is_set=lambda: True), error=None)
        with patch.object(api, 'tone_library', AsyncMock(return_value=data)), \
                patch.object(api, 'tone_settings', AsyncMock(return_value='default')) as select, \
                patch.object(api, 'tone_preview', AsyncMock(return_value=dict(base64='MTIzNA=='))), \
                patch.object(api, 'tone_change', AsyncMock()) as change, patch.object(sounds, 'play', return_value=playback) as play:
            sounds.library(self.app, target=CHAT)
            self.root.update()
            editor = self.app._tones_editor
            editor.listing.selection_set('ringtone:1')
            self.root.update()
            editor.listen()
            play.assert_called_once_with(self.app, b'1234')
            editor.select()
            self.assertIn(unittest.mock.call(self.backend, CHAT, 'ringtone:1'), select.await_args_list)
            with tempfile.TemporaryDirectory() as root:
                path = Path(root) / 'file.ogg'
                path.write_bytes(b'1234')
                with patch.object(sounds.filedialog, 'askopenfilename', return_value=str(path)):
                    editor.upload()
            change.assert_awaited_with(self.backend, 'upload', filename='file.ogg', data='MTIzNA==', validate=ANY)
            validate = change.await_args.kwargs['validate']
            validate()
            self.app._switching_account = True
            with self.assertRaises(ValueError):
                validate()
            self.app._switching_account = False
            editor.listing.selection_set('ringtone:1')
            with patch.object(sounds.messagebox, 'askyesno', return_value=True):
                editor.delete()
            change.assert_awaited_with(self.backend, 'remove', tone='ringtone:1', validate=ANY)
            validate = change.await_args.kwargs['validate']
            self.window.destroy()
            validate()  # Closing the dialog alone must not undo an explicit save.
            self.app.service.backend = NS()
            with self.assertRaises(ValueError):
                validate()
            self.assertIsNone(self.app._tones_editor)

    def test_tone_category_mute_live_update_and_dismissal(self):
        data = dict(items=[], max_count=8, max_duration=5, max_size=100)
        with patch.object(api, 'tone_library', AsyncMock(return_value=data)), \
                patch.object(api, 'tone_settings', AsyncMock(return_value='default')) as select:
            applied = Mock()
            sounds.library(self.app, target='users', applied=applied)
            editor = self.app._tones_editor
            editor.scope.current(1)
            editor.scope.event_generate('<<ComboboxSelected>>')
            self.root.update()
            select.assert_awaited_with(self.backend, 'groups')
            editor.listing.selection_set('none')
            editor.select()
            self.assertIn(unittest.mock.call(self.backend, 'groups', 'none'), select.await_args_list)
            applied.assert_called_once_with('groups', 'none')
            sounds.changed(self.app, 'other')
            self.assertIsNone(editor.refresh)
            sounds.changed(self.app, 'a')
            task = editor.refresh
            self.assertIsNotNone(task)
            sounds.changed(self.app, 'a')
            self.assertEqual(task, editor.refresh)
            self.window.destroy()
            self.assertIsNone(editor.refresh)

    def test_tone_save_failure_restores_only_valid_actions(self):
        data = dict(items=[], max_count=0, max_duration=5, max_size=100)
        with patch.object(api, 'tone_library', AsyncMock(return_value=data)), \
                patch.object(api, 'tone_settings', AsyncMock(side_effect=['default', OSError('offline')])):
            sounds.library(self.app)
            self.root.update()
            editor = self.app._tones_editor
            editor.listing.selection_set('none')
            self.root.update()
            editor.select()
            self.root.update()
            self.assertTrue(editor.use.instate(['!disabled']))
            self.assertTrue(all(b.instate(['disabled']) for b in (editor.preview, editor.remove, editor.add)))
            self.assertTrue(editor.scope.instate(['readonly', '!disabled']))

    def test_tone_scope_change_does_not_send_old_selection_to_new_target(self):
        data = dict(items=[], max_count=8, max_duration=5, max_size=100)
        with patch.object(api, 'tone_library', AsyncMock(return_value=data)), \
                patch.object(api, 'tone_settings', AsyncMock(return_value='default')) as select:
            sounds.library(self.app)
            editor = self.app._tones_editor
            editor.listing.selection_set('none')
            editor.scope.current(1)
            editor.scope.event_generate('<<ComboboxSelected>>')
            editor.select()  # Choice emits the actual callback after idle.
            self.root.update()
            self.assertFalse([c for c in select.await_args_list if len(c.args) > 2])
            self.assertEqual(editor.target, 'groups')

    def test_tone_preview_stops_on_account_change_and_dismissal_cancels_timer(self):
        data = dict(items=[dict(id='ringtone:1', title='Short')], max_count=8, max_duration=5, max_size=100)
        playback = NS(stop=Mock(), done=NS(is_set=lambda: False), error=None)
        with patch.object(api, 'tone_library', AsyncMock(return_value=data)), \
                patch.object(api, 'tone_settings', AsyncMock(return_value='ringtone:1')), \
                patch.object(api, 'tone_preview', AsyncMock(return_value=dict(base64='MTIzNA=='))), \
                patch.object(sounds, 'play', return_value=playback):
            sounds.library(self.app)
            self.root.update()
            editor = self.app._tones_editor
            with patch.object(editor.window, 'after') as schedule:
                editor.listen()
                self.app.ui_account = 'other'
                schedule.call_args.args[1]()
                playback.stop.assert_called_once()
            self.app.ui_account = 'a'
            before = set(self.root.tk.call('after', 'info'))
            editor.listen()
            timers = set(self.root.tk.call('after', 'info')) - before
            self.assertTrue(timers)
            editor.window.destroy()
            self.assertFalse(timers.intersection(self.root.tk.call('after', 'info')))

    def test_notification_save_does_not_apply_to_replaced_account(self):
        from telethon import types
        from tg_ascii.desktop_plus import DesktopPlus
        app = self.app
        app.complex_settings = app.configure_push_notifications = Mock()
        app.notification_error = ''
        app.preferences = NS(values=dict(notifications=True, notify_preview=True, notify_sound=True,
                                         notify_active=False), save=Mock())
        app.call = lambda operation, done, _: app.worker.submit(operation, done, app.show_error)
        self.backend.notification_settings = AsyncMock(return_value={
            name: types.PeerNotifySettings() for name in ('private', 'groups', 'channels')})
        DesktopPlus.notification_dialog(app)
        pending = []
        app.call = lambda operation, done, _: pending.append((operation, done, app.show_error))
        self.click('Guardar ajustes')
        app.ui_account = 'other'
        self.window.destroy()
        Worker.submit(*pending[0])
        app.preferences.save.assert_not_called()
        app.configure_push_notifications.assert_not_called()

    def test_tone_scroll_keeps_selected_sound_visible(self):
        data = dict(items=[dict(id=f'ringtone:{i}', title=str(i)) for i in range(1, 41)],
                    max_count=50, max_duration=5, max_size=100)
        with patch.object(api, 'tone_library', AsyncMock(return_value=data)), \
                patch.object(api, 'tone_settings', AsyncMock(return_value='ringtone:40')):
            sounds.library(self.app)
            self.root.update()
            editor = self.app._tones_editor
            self.assertEqual(editor.selected, 'ringtone:40')
            self.assertTrue(editor.listing.bbox('ringtone:40'))
            self.assertGreater(editor.listing.yview()[0], 0)
            editor.listing.yview_moveto(0)
            self.root.update()
            self.assertTrue(editor.listing.bbox('none'))
            self.assertEqual(editor.selected, 'ringtone:40')

    def test_tone_updates_category_sound_check_without_overwriting_it_on_save(self):
        from telethon import types
        from tg_ascii.desktop_plus import DesktopPlus
        app = self.app
        app.complex_settings = app.configure_push_notifications = Mock()
        app.notification_error = ''
        app.preferences = NS(values=dict(notifications=True, notify_preview=True, notify_sound=True,
                                         notify_active=False), save=Mock())
        app.call = lambda operation, done, _: app.worker.submit(operation, done, app.show_error)
        self.backend.notification_settings = AsyncMock(return_value={
            name: types.PeerNotifySettings() for name in ('private', 'groups', 'channels')})
        self.backend.save_notification_settings = AsyncMock()
        with patch.object(sounds, 'library') as open_tones:
            DesktopPlus.notification_dialog(app)
            self.click('Notification sounds')
            applied = open_tones.call_args.kwargs['applied']
            toggles = [w for w in children(self.window)
                       if isinstance(w, ttk.Checkbutton) and w.cget('text') == tr('Sound')]
            applied('users', 'none')
            self.assertEqual([w.instate(['selected']) for w in toggles], [False, True, True])
            applied('users', 'ringtone:8')
            applied('channels', 'none')
            self.assertEqual([w.instate(['selected']) for w in toggles], [True, True, False])
            self.click('Guardar ajustes')
        self.backend.save_notification_settings.assert_not_awaited()

    def test_last_poll_requires_successful_jump_and_explicit_confirmation(self):
        app = self.app
        chat = NS(id=CHAT, unread_poll_votes=2)
        app.chats = [chat]
        app.messages = [NS(unread_poll_votes=True)]
        app.jump_message = Mock()
        app.preferences = NS(values={})
        nav = PollNavigator(app, self.root)
        nav.focused = lambda: True
        nav.sync()
        final = dict(id=14, count=2, last=True)
        replies = [dict(id=12, count=2, last=False), final, final, final, dict(count=0)]
        with patch('tg_ascii.unread_poll_votes.action', AsyncMock(side_effect=replies)) as action, \
                patch('tg_ascii.app_dialogs.messagebox.askyesno', side_effect=[False, True]) as confirm:
            nav.request('next')
            nav.revealed(12)
            self.root.update()
            confirm.assert_not_called()
            nav.request('next')
            nav.revealed(13)
            self.root.update()
            confirm.assert_not_called()
            nav.cancel('expiry')
            nav.expire()
            nav.revealed(14)
            self.root.update()
            confirm.assert_not_called()
            nav.request('next')
            nav.revealed(14)
            self.root.update()
            self.assertEqual(confirm.call_count, 1)
            self.assertEqual(action.await_count, 3)
            self.assertTrue(app.messages[0].unread_poll_votes)
            nav.request('next')
            nav.revealed(14)
            self.root.update()
            self.assertEqual(confirm.call_count, 2)
            action.assert_awaited_with(self.backend, CHAT, action='all', topic_id=None, count=2, validate=ANY)
            self.assertEqual(chat.unread_poll_votes, 0)
            self.assertFalse(app.messages[0].unread_poll_votes)

    def test_poll_confirmation_invalidated_by_account_change(self):
        app = self.app
        app.chats = [NS(id=CHAT, unread_poll_votes=1)]
        app.messages, app.jump_message = [], Mock()
        app.preferences = NS(values={})
        nav = PollNavigator(app, self.root)
        nav.focused = lambda: True
        nav.sync()
        with patch('tg_ascii.unread_poll_votes.action', AsyncMock(return_value=dict(id=14, count=1, last=True))) as perform, \
                patch('tg_ascii.app_dialogs.messagebox.askyesno', return_value=True) as confirm:
            nav.request('next')
            nav.revealed(14)
            app.ui_account = 'b'
            self.root.update()
            confirm.assert_not_called()
            self.assertEqual(perform.await_count, 1)

    def test_poll_counter_position_explicit_mark_and_topic_only(self):
        app = self.app
        chat = NS(id=CHAT, unread_poll_votes=9)
        app.chats = [chat]
        app.messages = [NS(unread_poll_votes=True)]
        app.topic_id = 4
        app.topic = dict(unread_poll_votes=3)
        app.jump_message = Mock()
        app.reaction_nav = NS(count=1)
        app.preferences = NS(values={})
        nav = PollNavigator(app, self.root)
        nav.focused = lambda: True
        nav.sync()
        self.root.update()
        self.assertTrue(nav.button.winfo_manager())
        self.assertLess(int(nav.button.place_info()['y']), -54)
        with patch('tg_ascii.unread_poll_votes.action', AsyncMock(side_effect=[dict(id=14, count=3), dict(count=0)])) as action:
            nav.request('next')
            app.jump_message.assert_called_once_with(14, CHAT)
            self.assertTrue(app.messages[0].unread_poll_votes)
            self.assertEqual(chat.unread_poll_votes, 9)
            nav.request('all')
            action.assert_awaited_with(self.backend, CHAT, action='all', topic_id=4, count=3, validate=ANY)
            self.assertFalse(nav.button.winfo_manager())
            self.assertFalse(app.messages[0].unread_poll_votes)
            self.assertEqual(chat.unread_poll_votes, 6)
