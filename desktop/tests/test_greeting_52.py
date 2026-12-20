"""Empty-chat greeting and Business introduction. No session or live sends."""
from concurrent.futures import Future
import tkinter as tk
from types import SimpleNamespace as NS
import unittest
from unittest.mock import AsyncMock, Mock, patch

from telethon import functions, types

from tg_ascii.desktop_features import DesktopFeatures
from tg_ascii.desktop_greeting import edit_intro, greeting, intro_input, sync_greeting, update_intro
from tg_ascii.i18n import tr


def sticker(ident):
    attr = types.DocumentAttributeSticker('👋', types.InputStickerSetEmpty())
    return types.Document(ident, 222, b'ref', None, 'image/webp', 24, 1, [attr])


class GreetingData(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.data = {'entity': types.User(1)}
        self.backend = NS(client=AsyncMock(return_value=NS(stickers=[sticker(11),sticker(12)])),
                          profile=AsyncMock(return_value=self.data))
        self.backend.client._self_id = 9

    async def test_random_stickers_avoid_immediate_repeats_and_reuse_the_pack(self):
        first = await greeting(self.backend, 1)
        second = await greeting(self.backend, 1)
        self.assertNotEqual(first[-1].id, second[-1].id)
        self.backend.client.assert_awaited_once()
        request = self.backend.client.await_args.args[0]
        self.assertIsInstance(request, functions.messages.GetStickersRequest)
        self.assertEqual(request.emoticon, '👋⭐️')

    async def test_custom_greeting_has_priority_and_a_text_only_intro_gets_a_random_sticker(self):
        art = sticker(32)
        self.data['business_intro'] = types.BusinessIntro('Welcome', 'Hello', art)
        self.assertEqual(await greeting(self.backend, 1), ('Welcome','Hello',art))
        self.backend.client.assert_not_awaited()
        self.data['business_intro'].sticker = None
        title, description, art = await greeting(self.backend, 1)
        self.assertEqual((title, description), ('Welcome', 'Hello'))
        self.assertIn(art.id, (11, 12))

    async def test_business_text_survives_a_failed_sticker_request(self):
        self.data['business_intro'] = types.BusinessIntro('Welcome', 'Hello', None)
        self.backend.client.side_effect = ConnectionError()
        self.assertEqual(await greeting(self.backend, 1), ('Welcome', 'Hello', None))

    def test_desktop_translations_and_legacy_aliases(self):
        from tg_ascii import i18n
        from tg_ascii.translations_v52_list import ALIASES, KEYS, ROWS
        self.addCleanup(i18n.set_language, i18n.get_language())
        for labels in ROWS.values():
            self.assertEqual(len(labels), len(KEYS))
        for lang in i18n.LANGUAGES:
            i18n.set_language(lang)
            for term in KEYS:
                self.assertTrue(tr(term).strip())
            for key, english in ALIASES.items():
                self.assertEqual(tr(key), tr(english))
                if lang == 'en':
                    self.assertEqual(tr(key), english)

    async def test_excluded_dialogs_never_load_any_sticker(self):
        for peer in (9, -1, 0):
            self.assertIsNone(await greeting(self.backend, peer))
        self.backend.profile.assert_not_awaited()
        for field in ('bot','scam','support','is_self','deleted','contact_require_premium','send_paid_messages_stars'):
            self.data['entity'] = types.User(1, **{field: True})
            self.assertIsNone(await greeting(self.backend, 1))
        self.data.update(entity=types.User(1), blocked=True)
        self.assertIsNone(await greeting(self.backend, 1))
        self.backend.client.assert_not_awaited()

    async def test_intro_limits_reset_and_telegram_input_document(self):
        self.assertIsNone(intro_input(' ', '', None))
        for title, description in (('a'*33, ''), ('', 'b'*71)):
            with self.assertRaises(ValueError):
                intro_input(title, description, None)
        with self.assertRaises(ValueError):
            intro_input('title', '', types.DocumentEmpty(2))
        value = intro_input('👨‍👩‍👧‍👦'*32, 'b'*70, sticker(42))
        self.assertIsInstance(value.sticker, types.InputDocument)
        self.assertEqual(value.sticker.id, 42)
        await update_intro(self.backend, value)
        self.assertIs(self.backend.client.await_args.args[0].intro, value)
        await update_intro(self.backend, None)
        self.assertIsNone(self.backend.client.await_args.args[0].intro)


def children(widget):
    for child in widget.winfo_children():
        yield child
        yield from children(child)


class GreetingWindows(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        self.addCleanup(self.root.destroy)
        self.backend = NS(client=NS(_self_id=9), profile=AsyncMock(), send_sticker=AsyncMock())
        self.jobs = []

        def capture(operation, done, failed):
            future = Future()
            future.add_done_callback(lambda _: operation.close())
            self.jobs.append((future,done,failed))
            return future

        def dialog(*args):
            window = tk.Toplevel(self.root)
            window.withdraw()
            self.window = window
            body = tk.Frame(window)
            body.pack(fill='both', expand=True)
            return window, body

        self.view = NS(root=self.root, ui_account='a', active=1, messages=[], demo=False, busy=False,
                       history_canvas=tk.Canvas(self.root), worker=NS(submit=capture), service=NS(backend=self.backend),
                       dialog=dialog, field=lambda *args:DesktopFeatures.field(self.view,*args),
                       call=Mock(),status=tk.StringVar())
        self.addCleanup(lambda: [entry[0].cancel() for entry in self.jobs])

    def test_only_confirmed_empty_visits_load_and_a_stale_response_is_ignored(self):
        sync_greeting(self.view)
        self.assertFalse(self.jobs)
        sync_greeting(self.view, confirmed=True)
        sync_greeting(self.view, confirmed=True)
        self.assertEqual(len(self.jobs), 1)
        self.view.active = 2
        sync_greeting(self.view)
        self.assertTrue(self.jobs[0][0].cancelled())
        self.jobs[0][1](('old','title',None))
        self.assertIsNone(self.view._greeting_card)
        self.view.messages = [NS(id=1)]
        sync_greeting(self.view, confirmed=True)
        self.assertEqual(len(self.jobs), 1)

    def test_switching_accounts_during_load_cannot_leak_the_previous_intro(self):
        sync_greeting(self.view, confirmed=True)
        self.view.ui_account = 'b'
        self.jobs[0][1](('old','title',None))
        sync_greeting(self.view)
        self.assertIsNone(self.view._greeting_card)
        self.assertEqual(list(children(self.view.history_canvas)), [])

    @patch('tg_ascii.sticker_picker.document_send_allowed', return_value=True)
    def test_one_click_sends_once_and_a_message_removes_the_card(self, _):
        sync_greeting(self.view, confirmed=True)
        art = sticker(45)
        self.jobs[0][1](('Hello','Welcome',art))
        button = next(w for w in children(self.view.history_canvas) if w.winfo_class() == 'TButton')
        self.view.call.assert_not_called()
        button.invoke()
        button.invoke()
        self.view.call.assert_called_once()
        self.view.call.call_args.args[0].close()
        self.backend.send_sticker.assert_called_once_with(1, art, reply_to=None)
        self.view.messages = [NS(id=1)]
        sync_greeting(self.view)
        self.assertIsNone(self.view._greeting_card)

    def test_linked_windows_exclude_topics_and_skip_late_replies(self):
        self.view.app = NS()
        self.view.thread_id = None
        self.view.valid = Mock(return_value=True)
        self.view.topic_id = 2
        sync_greeting(self.view, confirmed=True)
        self.assertFalse(self.jobs)
        self.view.topic_id = None
        sync_greeting(self.view, confirmed=True)
        self.view.valid.return_value = False
        self.jobs[0][1](('Hello','Welcome',None))
        self.assertIsNone(self.view._greeting_card)

    def test_editor_loads_original_and_requires_explicit_save_for_reset(self):
        profile = dict(is_self=True, premium=True, business_intro=types.BusinessIntro('Title', 'Text', sticker(78)))
        edit_intro(self.view, profile, 'a', self.backend)
        buttons = {w.cget('text'):w for w in children(self.window) if w.winfo_class() == 'TButton'}
        buttons[tr('Restore default')].invoke()
        self.view.call.assert_not_called()
        buttons[tr('Guardar')].invoke()
        self.view.call.assert_called_once()
        self.view.call.call_args.args[0].close()
        self.view.call.call_args.args[1](None)
        self.assertIsNone(profile['business_intro'])
        self.assertFalse(self.window.winfo_exists())
