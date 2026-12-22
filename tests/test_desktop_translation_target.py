"""Desktop translation policy, exercised with synthetic UI and Telegram responses."""
import asyncio
import gc
from pathlib import Path
from tempfile import TemporaryDirectory
import tkinter as tk
from tkinter import ttk
from types import SimpleNamespace as NS
from unittest import TestCase
from unittest.mock import AsyncMock, Mock

from telethon import types as t

from tg_ascii.app_dialogs import Choice
from tg_ascii.backend import Chat, Message
from tg_ascii.desktop_news import translation_controls
from tg_ascii.desktop_settings import translation_settings
from tg_ascii.desktop_tools import DesktopTools, configured_target
from tg_ascii.i18n import LANGUAGES, tr
from tg_ascii.message_translation import watch_language
from tg_ascii.preferences import Preferences
from tg_ascii.translation_queue import SUPPORTED_LANGUAGES


def tearDownModule():
    gc.collect()


def widgets(frame, cls):
    for child in frame.winfo_children():
        if isinstance(child, cls):
            yield child
        yield from widgets(child, cls)


class TranslationPreferences(TestCase):
    def test_invalid_or_missing_choice_never_enables_a_translation(self):
        for bad in (None, {}, [], 'css', '/en', True):
            invalid = Preferences.validated(dict(translation_mode='fixed', translation_language=bad))
            self.assertEqual(invalid['translation_mode'], 'ask')
            self.assertEqual(invalid['translation_language'], '')
            self.assertIsNone(configured_target(invalid))
            self.assertEqual(Preferences.validated(dict(translation_mode=bad))['translation_mode'], 'ask')

    def test_roundtrip_preserves_fixed_language_when_app_language_changes(self):
        with TemporaryDirectory() as path:
            prefs = Preferences(root=path)
            self.assertEqual(prefs.values['translation_mode'], 'ask')
            prefs.save(dict(language='it', translation_mode='fixed', translation_language='es-419'))
            prefs.save(dict(language='fr'))
            values = Preferences(root=path).values
            self.assertEqual(configured_target(values), 'es-419')
            prefs.save(dict(translation_mode='auto'))
            self.assertEqual(configured_target(prefs.values), 'fr')
            self.assertEqual(prefs.values['translation_language'], 'es-419')
            self.assertFalse(prefs.values['advanced_features']['chat_translation'])
            self.assertFalse((Path(path)/'translations.json').exists())
            for code in LANGUAGES:
                self.assertIn(watch_language(code), SUPPORTED_LANGUAGES)


class TargetForms(TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        self.addCleanup(self.root.destroy)
        self.values = dict(language='es-419', translation_mode='ask', translation_language='ja',
                           advanced_features={'chat_translation': True})
        self.backend = NS(translate_messages=AsyncMock(return_value={}), compose_ai=AsyncMock(),
                          account_profile=NS(premium=True))
        self.app = app = DesktopTools()
        app.preferences = NS(values=self.values)
        app.ui_account, app.active, app.demo, app.busy = 'a', 8, False, False
        app.service = NS(backend=self.backend)
        app.chats = [Chat(8, 'Test', kind='user', entity=t.User(8))]
        app.chat_translations = {'b:8': 'it'}
        app.translation_failed = set()
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        app.translation_path = Path(folder.name)/'synthetic.json'
        app.render_messages = Mock()
        app.complex_settings = Mock()
        app.result_dialog = Mock()
        app.editor = Mock()
        app.editor.get.return_value = 'Draft'
        app.snapshot_formats = lambda: ()
        app.snapshot_custom = lambda: ()
        def dialog(*args):
            self.frame = tk.Toplevel(self.root)
            return self.frame, self.frame
        app.dialog = dialog
        app.call = lambda operation, done, status: done(asyncio.run(operation))

    def submit(self, label):
        next(b for b in widgets(self.frame, ttk.Button) if b.cget('text') == tr(label)).invoke()

    def test_picker_is_deferred_and_shows_fixed_destination_only_for_fixed_mode(self):
        read = translation_settings(self.root, self.values)
        mode, fixed, scope = widgets(self.root, Choice)
        self.assertEqual(scope.current(), 0)
        scope.current(2)
        self.assertFalse(fixed.master.winfo_manager())
        mode.current(2)
        mode.event_generate('<<ComboboxSelected>>')
        self.root.update()
        self.assertEqual(fixed.master.winfo_manager(), 'pack')
        fixed.current(list(LANGUAGES).index('ru'))
        self.assertEqual(read(), dict(translation_mode='fixed', translation_language='ru', translation_scope='received'))
        self.assertEqual(self.values['translation_mode'], 'ask')
        mode.current(1)
        mode.event_generate('<<ComboboxSelected>>')
        self.root.update()
        self.assertFalse(fixed.master.winfo_manager())
        self.assertEqual(read()['translation_mode'], 'auto')

    def test_every_request_asks_again_and_does_not_overwrite_fixed_language(self):
        for code in ('uk', 'ca-valencia', 'an', 'zh-Hans'):
            parent = ttk.Frame(self.root)
            read = self.app.language_target(parent)
            picker, = widgets(parent, Choice)
            picker.current(list(LANGUAGES).index(code))
            self.assertEqual(read(), watch_language(code))
            parent.destroy()
        self.assertEqual(self.values['translation_language'], 'ja')

    def test_single_message_available_without_premium_and_ai_use_same_target(self):
        self.backend.account_profile.premium = False
        message = Message(10, 'Synthetic', 'Hello', '12:00')
        for mode, expected in (('ask', 'ru'), ('auto', 'es'), ('fixed', 'ja')):
            self.values['translation_mode'] = mode
            for action in (lambda: self.app.message_actions(message), self.app.ai_dialog):
                action()
                pickers = list(widgets(self.frame, Choice))
                if mode == 'ask':
                    pickers[0].current(list(LANGUAGES).index('ru'))
                else:
                    self.assertFalse(pickers)
                self.submit('Translation')
            self.backend.translate_messages.assert_awaited_with(8, [10], expected)
            self.backend.compose_ai.assert_awaited_with('Draft', (), (), 'translate', expected)

    def test_switch_account_before_action_does_not_issue_a_request(self):
        self.app.ai_dialog()
        self.app.ui_account = 'b'
        self.submit('Translation')
        self.backend.compose_ai.assert_not_called()

    def test_premium_chat_opt_in_and_opt_out_are_explicit_and_account_scoped(self):
        self.values['translation_mode'] = 'fixed'
        self.app.translation_dialog()
        self.assertEqual(self.app.chat_translations, {'b:8': 'it'})
        self.assertFalse(list(widgets(self.frame, Choice)))
        next(widgets(self.frame, ttk.Checkbutton)).invoke()
        self.submit('Guardar ajustes')
        self.assertEqual(self.app.chat_translations, {'a:8': 'ja', 'b:8': 'it'})
        self.values['translation_mode'] = 'ask'
        self.app.translation_dialog()
        self.assertEqual(next(widgets(self.frame, Choice)).get(), LANGUAGES['ja'])
        next(widgets(self.frame, ttk.Checkbutton)).invoke()
        self.submit('Guardar ajustes')
        self.assertEqual(self.app.chat_translations, {'b:8': 'it'})

    def test_premium_revocation_and_disabled_feature_prevent_chat_translation(self):
        self.app.translation_dialog()
        self.backend.account_profile.premium = False
        next(widgets(self.frame, ttk.Checkbutton)).invoke()
        self.submit('Guardar ajustes')
        self.assertFalse(self.app.translation_path.exists())
        self.backend.account_profile.premium = True
        self.values['advanced_features']['chat_translation'] = False
        self.app.translation_dialog()
        self.app.complex_settings.assert_called_once()

    def test_news_off_never_writes_by_default_and_preserves_manual_language_codes(self):
        for mode, code in (('ask', 'de'), ('auto', 'es'), ('fixed', 'ja')):
            self.values['translation_mode'] = mode
            self.frame = ttk.Frame(self.root)
            change = Mock()
            translation_controls(self.frame, self.values, '', change)
            self.submit('Guardar')
            change.assert_not_called()
            next(widgets(self.frame, ttk.Checkbutton)).invoke()
            choices = list(widgets(self.frame, ttk.Combobox))
            if mode == 'ask':
                choices[0].set('de')
            else:
                self.assertFalse(choices)
            self.submit('Guardar')
            change.assert_called_once_with({'translate_to': code})
            self.frame.destroy()

    def test_news_turn_off_is_available_for_fixed_and_auto_too(self):
        for mode in ('ask', 'auto', 'fixed'):
            self.values['translation_mode'] = mode
            self.frame = ttk.Frame(self.root)
            change = Mock()
            translation_controls(self.frame, self.values, 'fr', change)
            change.assert_not_called()
            next(widgets(self.frame, ttk.Checkbutton)).invoke()
            self.submit('Guardar')
            change.assert_called_once_with({'translate_to': ''})
            self.frame.destroy()
