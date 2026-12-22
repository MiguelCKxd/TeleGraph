"""Automatic chat translation. Synthetic UI state only, no accounts or network."""
import asyncio
from tempfile import TemporaryDirectory
from types import SimpleNamespace as NS
from unittest import TestCase
from unittest.mock import AsyncMock, Mock

from telethon import types
from tg_ascii.backend import Chat, Message
from tg_ascii.preferences import Preferences
from tg_ascii.translated_view import presentation, toggle_original
from tg_ascii.translation_queue import schedule, watch_scope


class ScopeTests(TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.preferences = Preferences(root=self.temp.name)
        self.preferences.save({'advanced_features': {'chat_translation': True}})
        self.owner = self.make_app(44)

    def make_app(self, peer):
        backend = NS(translate_messages=AsyncMock(return_value={}))
        app = NS(ui_account='a', active=peer, closed=False, closing=False, demo=False,
                 preferences=self.preferences, chat_translations={'a:'+str(peer): 'es'},
                 service=NS(entries={'a': {'premium': True}}, backend=backend), busy=False,
                 chats=[Chat(peer, 'Test', entity=types.User(peer))], worker=Mock(), render_messages=Mock(),
                 translated={}, translation_pending=set(), translation_failed=set(), root=Mock(),
                 messages=[Message(1, 'A', 'One', '12:00', outgoing=False),
                           Message(2, 'B', 'Two', '12:01', outgoing=True)])
        app.schedule_translations = lambda: schedule(app)
        return app

    def take(self, app, ids):
        operation, done, failed = app.worker.submit.call_args.args
        asyncio.run(operation)
        app.service.backend.translate_messages.assert_awaited_with(app.active, ids, 'es', premium=True)
        return done, failed

    def test_persistence_invalid_values_and_no_implicit_enabling(self):
        for value in (None, '', 'sent_all', True, [], {}):
            self.assertEqual(Preferences.validated({'translation_scope': value})['translation_scope'], 'all')
        owner = self.owner
        owner.chat_translations.clear()
        watch_scope(owner)
        self.preferences.save(dict(translation_scope='sent'))
        self.assertEqual(Preferences(root=self.temp.name).values['translation_scope'], 'sent')
        owner.worker.submit.assert_not_called()
        self.assertFalse(owner.chat_translations)

    def test_live_change_filters_threads_and_late_results_after_return_to_all(self):
        app, thread = self.owner, self.make_app(55)
        thread.thread, thread.request_render = 8, Mock()
        app._chat_windows = [thread]
        watch_scope(app)
        schedule(app)
        old = app._translation_job
        old_done, _ = self.take(app, [2, 1])
        self.preferences.save(dict(translation_scope='sent'))
        old.cancel.assert_called_once()
        thread.request_render.assert_called_once()
        old_done({1: types.TextWithEntities('obsolete', [])})
        self.assertFalse(app.translated)
        callbacks = [self.take(view, [2]) for view in (app, thread)]
        self.preferences.save(dict(translation_scope='all'))
        for view, (_, failed) in zip((app, thread), callbacks):
            failed(ValueError())
            self.assertFalse(view.translation_failed)
            done, _ = self.take(view, [2, 1])
            done({1: types.TextWithEntities('Uno', []), 2: types.TextWithEntities('Dos', [])})
            self.assertEqual(len(view.translated), 2)
        self.preferences.save(dict(translation_scope='received'))
        for view in (app, thread):
            self.assertEqual([k[2] for k in view.translated], [1])
            self.assertEqual(presentation(view, view.messages[0])[0].text, 'Uno')
            self.assertEqual(presentation(view, view.messages[1])[1], None)
            self.assertEqual(view.worker.submit.call_count, 3 if view is app else 2)

    def test_original_toggle_and_late_callbacks_across_direction_switch(self):
        app = self.owner
        app.preferences.save(dict(translation_scope='received'))
        schedule(app)
        done, _ = self.take(app, [1])
        done({1: types.TextWithEntities('Uno', [])})
        _, key, _ = presentation(app, app.messages[0])
        toggle_original(app, key)
        app.preferences.save(dict(translation_scope='sent'))
        self.assertEqual(presentation(app, app.messages[0]), (app.messages[0], None, ''))
        schedule(app)
        done, _ = self.take(app, [2])
        app.preferences.save(dict(translation_scope='received'))
        done({2: types.TextWithEntities('incorrect', [])})
        self.assertFalse(app.translated)
        self.assertFalse(app._translation_originals)
