"""3.6: voice messages recorded and sent from the Wear OS watch (synthetic core, no microphone)."""
import asyncio
from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase
from unittest.mock import Mock

from tg_ascii_watch.app import VOICE, TgAsciiWatch


class WearVoice(IsolatedAsyncioTestCase):
    def setUp(self):
        self.calls = []
        self.started = asyncio.Event()
        self.fail = {}

        async def call(method, **params):
            self.calls.append((method, params))
            if method in self.fail:
                raise self.fail[method]
            if method == 'voice_start':
                self.started.set()
                return {'recording': True}
            if method == 'voice_level':
                return {'recording': True, 'seconds': 3.2}
            if method == 'voice_stop':
                return {'key': 'voice-1.ogg', 'preview': 'voice-1.ogg', 'duration': 3.2}
            return {}

        self.tasks = []
        app = self.app = SimpleNamespace(
            navigation=0, open_peer=42, topic=None, active_account='a', screen='chat', voice=None,
            call=call, page=Mock(), label=lambda text, *a, **k: SimpleNamespace(text=text),
            button=lambda text, action, **k: (text, action), toast=Mock(), show_chat=Mock(), run=Mock(),
            loop=SimpleNamespace(create_task=lambda work: self.tasks.append(asyncio.ensure_future(work))))
        for name in ('start_voice', 'draw_voice', 'send_voice', 'cancel_voice', 'voice_failed', 'back_from_voice'):
            setattr(app, name, getattr(TgAsciiWatch, name).__get__(app))

    async def settle(self):
        for _ in range(5):
            await asyncio.sleep(0)

    async def test_record_and_send_to_the_open_chat(self):
        self.app.start_voice()
        await self.started.wait()
        await self.settle()
        self.assertTrue(self.app.voice['recording'])
        self.app.send_voice()
        await self.settle()
        self.assertEqual(self.calls[0], ('voice_start', {'capture': VOICE, 'account': 'a'}))
        self.assertIn(('voice_stop', {'capture': VOICE}), self.calls)
        self.assertIn(('send_voice', {'peer': 42, 'key': 'voice-1.ogg', 'duration': 3.2, 'preview': 'voice-1.ogg',
                                      'thread_root': None, 'topic_id': None, 'account': 'a'}), self.calls)
        self.app.toast.assert_called_once()
        self.app.show_chat.assert_called_once()
        self.assertIsNone(self.app.voice)
        for task in self.tasks:
            task.cancel()

    async def test_cancel_stops_the_microphone_and_sends_nothing(self):
        self.app.start_voice()
        await self.started.wait()
        self.app.cancel_voice()
        await self.settle()
        self.app.run.assert_called_once_with('voice_cancel', capture=VOICE)
        self.assertNotIn('send_voice', [method for method, _ in self.calls])
        self.app.show_chat.assert_called_once()

    async def test_denied_microphone_returns_to_the_chat_with_the_reason(self):
        self.fail['voice_start'] = ValueError('microphone')
        self.app.start_voice()
        await self.settle()
        self.app.toast.assert_called_once_with('microphone')
        self.app.show_chat.assert_called_once()
        self.assertIsNone(self.app.voice)

    async def test_another_chat_opened_meanwhile_is_not_replaced(self):
        self.app.start_voice()
        await self.started.wait()
        await self.settle()
        self.app.open_peer, self.app.screen = 7, 'chat'
        self.app.send_voice()
        await self.settle()
        sent = [params for method, params in self.calls if method == 'send_voice']
        self.assertEqual(sent[0]['peer'], 42)  # the chat it was recorded for
        self.app.show_chat.assert_not_called()
        for task in self.tasks:
            task.cancel()
