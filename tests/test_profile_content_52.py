import asyncio
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace as NS
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock
from telethon import types
from tg_ascii_mobile.core import Core


def doc(ident, attr):
    return types.Document(ident, 1, b'file', datetime.now(timezone.utc), 'audio/mpeg', 4, 1, [attr])


class ProfileTests(IsolatedAsyncioTestCase):
    def setUp(self):
        self.core = Core.__new__(Core)
        self.core.root = Path(self.enterContext(TemporaryDirectory()))
        self.core.locked = False
        self.core.accounts = NS(current='qa', services={'qa': NS()})
        self.core.text = str
        self.core.restriction = lambda *a: None
        self.client = AsyncMock()
        self.client._self_id = 1
        self.backend = self.core.accounts.services['qa'].backend = NS(client=self.client, profile=AsyncMock(), save_profile_music=AsyncMock())
        self.user = types.User(20)
        self.stickers = [doc(i, types.DocumentAttributeSticker('👋', types.InputStickerSetEmpty())) for i in (5, 6)]
        self.song = doc(42, types.DocumentAttributeAudio(90, title='Song', performer='Group'))

    async def test_greeting_varies_and_business_has_priority(self):
        self.backend.profile.return_value = {'entity': self.user}
        self.client.return_value = NS(stickers=self.stickers)
        first = await self.core.api_greeting('qa', 20)
        second = await self.core.api_greeting('qa', 20)
        self.assertNotEqual(first['sticker']['id'], second['sticker']['id'])
        self.assertEqual(self.client.await_count, 1)
        self.assertEqual(self.client.await_args.args[0].emoticon, '👋⭐️')
        self.backend.profile.return_value['business_intro'] = types.BusinessIntro('Welcome', 'Hello', self.stickers[0])
        actual = await self.core.api_greeting('qa', 20)
        self.assertEqual((actual['title'], actual['sticker']['id'], actual['business']), ('Welcome', '5', True))
        await self.core.api_business_intro('qa', 'Title', 'Text', '5')
        self.assertEqual(self.client.await_args.args[0].intro.sticker.id, 5)
        self.assertIsNone(await self.core.api_greeting('qa', 1))

    async def test_intro_with_text_uses_random_sticker_and_checks_recipient(self):
        self.backend.profile.return_value = {'entity': self.user, 'business_intro': types.BusinessIntro('Hi', 'Test')}
        self.client.return_value = NS(stickers=self.stickers)
        reply = await self.core.api_greeting('qa', 20)
        self.assertEqual((reply['title'], reply['description']), ('Hi', 'Test'))
        self.assertIn(reply['sticker']['id'], ('5', '6'))
        for field in ('scam', 'support'):
            setattr(self.user, field, True)
            self.assertIsNone(await self.core.api_greeting('qa', 20))
            setattr(self.user, field, False)
        for title, body in [('X'*33, ''), ('', 'X'*71)]:
            with self.assertRaises(ValueError):
                await self.core.api_business_intro('qa', title, body)
        self.assertEqual(self.client.await_count, 1)

    async def test_playlist_bound_to_current_session_and_no_voice_notes(self):
        voice = doc(999, types.DocumentAttributeAudio(30, voice=True))
        items = self.core.remember_music('qa', self.backend, [self.song, voice])
        self.assertEqual([x['id'] for x in items], ['42'])
        await self.core.api_profile_music_save('qa', '42', True)
        self.backend.save_profile_music.assert_awaited_once_with(self.song, remove=True)
        self.core.accounts.services['qa'].backend = NS(client=self.client)
        with self.assertRaises(LookupError):
            await self.core.api_profile_music_save('qa', '42')
        with self.assertRaises(PermissionError):
            await self.core.profile_music_file('qa', '42')

    async def test_reuse_song_and_reject_after_account_change(self):
        self.core.remember_music('qa', self.backend, [self.song])
        async def download(doc, to):
            await asyncio.sleep(.01)
            to.parent.mkdir(parents=True, exist_ok=True)
            to.write_bytes(b'1234')
            return to
        self.backend.download_media = AsyncMock(side_effect=download)
        tracks = await asyncio.gather(*(self.core.profile_music_file('qa', '42') for _ in range(3)))
        self.assertEqual(len(set(tracks)), 1)
        self.backend.download_media.assert_awaited_once()
        self.core.accounts.current = 'other'
        with self.assertRaises(PermissionError):
            await self.core.profile_music_file('qa', '42')

    async def test_protected_message_cannot_be_added(self):
        self.backend.checked_message = AsyncMock(return_value=NS(chat=NS(noforwards=True), document=self.song))
        with self.assertRaises(PermissionError):
            await self.core.api_profile_music_save('qa', '25', peer=20)
        self.backend.save_profile_music.assert_not_awaited()

    async def test_music_picker_revalidates_audio_and_session_before_saving(self):
        message = NS(id=25, chat_id=20, chat=self.user, media=types.MessageMediaDocument(document=self.song))
        self.backend.checked_message = AsyncMock(return_value=message)
        self.client.get_messages.return_value = [message]
        result = await self.core.api_profile_music_search('qa', 'Song')
        self.assertEqual(result, [dict(id='42', title='Song', performer='Group', duration=90, peer=20, message=25)])
        self.backend.save_profile_music.return_value = True
        self.core.forget_details = lambda: None
        self.assertTrue(await self.core.api_profile_music_save('qa', '25', peer=20, expected='42'))
        self.backend.save_profile_music.assert_awaited_once_with(self.song, remove=False)
        with self.assertRaises(LookupError):
            await self.core.api_profile_music_save('qa', '25', peer=20, expected='43')
        self.core.restriction = lambda *a: 'restricted'
        self.assertEqual(await self.core.api_profile_music_search('qa'), [])
        with self.assertRaises(PermissionError):
            await self.core.api_profile_music_save('qa', '25', peer=20, expected='42')
        self.core.restriction = lambda *a: None
        async def changed(*args, **kwargs):
            self.core.accounts.current = 'other'
            return message
        self.backend.checked_message.side_effect = changed
        with self.assertRaises(ValueError):
            await self.core.api_profile_music_save('qa', '25', peer=20, expected='42')
        self.assertEqual(self.backend.save_profile_music.await_count, 1)
