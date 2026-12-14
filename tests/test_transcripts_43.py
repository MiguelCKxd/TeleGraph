"""4.3, point 11: transcriptions are asked for from the message, kept, and finished by Telegram's update."""
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock

from tg_ascii_mobile.transcripts import MobileTranscripts


class Fixture(MobileTranscripts):
    account = 'one'
    locked = False
    text = staticmethod(str)

    def __init__(self, root):
        self.root = root
        self.events = []
        self.backend = SimpleNamespace(client=None, transcribe_audio=AsyncMock())

    def emit(self, kind, data):
        self.events.append((kind, data))


class Transcripts(IsolatedAsyncioTestCase):
    def setUp(self):
        self.core = Fixture(Path(self.enterContext(tempfile.TemporaryDirectory())))

    async def test_done_text_is_kept_and_shown_again(self):
        self.core.backend.transcribe_audio.return_value = SimpleNamespace(text='hola', pending=False, transcription_id=5)
        self.assertEqual(await self.core.api_transcribe(-100, 7), {'text': 'hola', 'pending': False})
        self.assertEqual(self.core.events[-1], ('transcript', {'peer': -100, 'id': 7, 'text': 'hola', 'pending': False}))
        # Asked again: no second request.
        await self.core.api_transcribe(-100, 7)
        self.assertEqual(self.core.backend.transcribe_audio.await_count, 1)
        # A new start reads it from the account's file and adds it to the chat's rows.
        fresh = Fixture(self.core.root)
        rows = fresh.attach_transcripts(-100, [{'id': 7, 'voice': True}, {'id': 8, 'voice': True}, {'id': 7}])
        self.assertEqual(rows[0]['transcript'], 'hola')
        self.assertNotIn('transcript', rows[1])
        self.assertNotIn('transcript', rows[2])

    async def test_pending_text_is_finished_later_and_only_then_kept(self):
        self.core.backend.transcribe_audio.return_value = SimpleNamespace(text='ho', pending=True, transcription_id=5)
        self.assertEqual(await self.core.api_transcribe(1, 2), {'text': 'ho', 'pending': True})
        self.assertFalse(self.core._transcripts_path('one').exists())
        self.core._record_transcript('one', 1, 2, 'hola qué tal', False, 5)
        self.assertEqual(self.core.events[-1][1]['text'], 'hola qué tal')
        self.assertTrue(self.core._transcripts_path('one').exists())

    async def test_forgotten_with_the_account(self):
        self.core._record_transcript('one', 1, 2, 'x', False, 5)
        self.core.forget_transcripts('one')
        self.assertFalse(self.core._transcripts_path('one').exists())
        self.assertEqual(self.core.attach_transcripts(1, [{'id': 2, 'voice': True}])[0].get('transcript'), None)


class NativeTranscripts(IsolatedAsyncioTestCase):
    """Both apps show «→A» on voice messages, open the text under the player and take Telegram's later text."""
    root = Path(__file__).resolve().parents[1] / 'native'

    def source(self, name):
        return (self.root / name).read_text(encoding='utf-8')

    async def test_ios(self):
        conversation = self.source('ios/App/TGConversation.swift')
        self.assertIn('"reply_styles", "transcript"].contains(event.type)', conversation)
        self.assertIn('case "transcript":', conversation)
        self.assertIn('transcript = value["transcript"]?.string', conversation)
        chat = self.source('ios/App/TGChatView.swift')
        self.assertIn('if message.voice || message.round {', chat)
        self.assertIn('Text("→A")', chat)
        self.assertIn('TGTranscript(store: store, message: message, ink: ink ?? theme.text, modern: false)', chat)
        self.assertIn('TGTranscript(store: store, message: message, ink: theme.text, modern: true)',
                      self.source('ios/App/TGModernChatView.swift'))

    async def test_android(self):
        conversation = self.source('android/App/TGConversation.kt')
        self.assertIn('"transcript" -> if (mine) {', conversation)
        self.assertIn('transcriptPending = item.optBoolean("transcript_pending")', conversation)
        audio = self.source('android/App/TGChatAudio.kt')
        self.assertIn('TGTranscribeButton(store, message, ink, modern)', audio)
        self.assertIn('AnimatedVisibility(message.transcriptOpen) { TGTranscript(store, message, ink) }', audio)
        self.assertIn('if (message.transcriptOpen) TGTranscript(store, message, ink ?: theme.text)',
                      self.source('android/App/TGChatView.kt'))
