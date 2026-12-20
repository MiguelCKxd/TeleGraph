from datetime import datetime, timezone
from types import SimpleNamespace as NS
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock

from telethon import functions as f, types as t
from tg_ascii.peer_tools import PeerTools, profile_music_search, profile_music_source


def song(ident, voice=False, **kwargs):
    audio = t.DocumentAttributeAudio(90, voice=voice, performer='Test')
    doc = t.Document(ident, 1, b'ref', datetime.now(timezone.utc), 'audio/mpeg', 8, 1,
                     [t.DocumentAttributeFilename('Song.mp3'), audio])
    return NS(id=34, chat_id=81, chat=t.User(81), media=t.MessageMediaDocument(document=doc, **kwargs))


class ProfileMusicTests(IsolatedAsyncioTestCase):
    async def test_one_filtered_request_per_search_and_no_media_download(self):
        client = AsyncMock()
        protected = song(12)
        protected.chat.noforwards = True
        blocked = song(14)
        locked = song(21)
        locked.noforwards = True
        secret = song(15)
        secret.chat_id = -2_000_000_000_022
        expired = song(33)
        expired.ttl_period = 40
        client.get_messages.return_value = [song(2**60+1), song(2**60+1), song(5, True), protected, locked,
                                             blocked, secret, expired, song(45, ttl_seconds=4), song(46, spoiler=True)]
        rows = await profile_music_search(client, ' Test ', lambda msg, chat: 'No' if msg is blocked else None)
        self.assertEqual(rows, [dict(id=str(2**60+1), peer=81, message=34, title='Song.mp3',
                                     performer='Test', duration=90)])
        self.assertEqual(client.get_messages.await_count, 1)
        fields = client.get_messages.await_args.kwargs
        self.assertEqual((fields['search'], fields['limit']), ('Test', 50))
        self.assertIsInstance(fields['filter'], t.InputMessagesFilterMusic)
        client.download_media.assert_not_awaited()

    async def test_refresh_reference_and_recheck_restrictions_before_publish(self):
        backend = PeerTools()
        backend.client = AsyncMock(return_value=True)
        backend.checked_message = AsyncMock(return_value=song(9))
        with self.assertRaises(ValueError):
            await profile_music_source(backend, -2_000_000_000_022, 34)
        backend.checked_message.assert_not_awaited()
        with self.assertRaises(LookupError):
            await profile_music_source(backend, 81, 34, expected='8')
        with self.assertRaises(PermissionError):
            await profile_music_source(backend, 81, 34, restriction=lambda *args: 'No')
        doc = await profile_music_source(backend, 81, 34, expected='9')
        await backend.save_profile_music(doc)
        req = backend.client.await_args.args[0]
        self.assertIsInstance(req, f.account.SaveMusicRequest)
        self.assertEqual((req.id.id, req.id.file_reference, req.unsave), (9, b'ref', False))
        await backend.save_profile_music(doc, remove=True)
        self.assertTrue(backend.client.await_args.args[0].unsave)
