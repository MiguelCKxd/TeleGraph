"""Telegram edit and animation policy on real TL object shapes, no accounts or network."""
from datetime import datetime, UTC
from types import SimpleNamespace as Obj
from unittest import IsolatedAsyncioTestCase, TestCase
from unittest.mock import AsyncMock

from telethon import types as t
from tg_ascii.backend import Message
from tg_ascii_mobile import chat_media
from tg_ascii_mobile.core import Core


NOW = datetime.now(UTC)


def message(**fields):
    return Message(82, 'Me', 'visible', '', fields.pop('out', True), date=NOW, **fields)


def document(ident, *attrs, **kw):
    return t.Document(ident, 5, b'', NOW, kw.pop('mime', 'application/x-tgsticker'), 1234, 1, list(attrs), **kw)


class Editing(TestCase):
    def setUp(self):
        self.backend = Obj(client=Obj(_self_id=1, _config=Obj(edit_time_limit=100)), _capability_entities={})

    def test_telegram_limit_and_exceptions(self):
        item = message(raw_text='abc')
        # Collection and execution can be minutes apart on CI or after sleep.
        expired = int(NOW.timestamp()) + 100
        self.assertEqual(chat_media.edit_policy(self.backend, item, 4, now=expired - 1)['edit_text'], 'abc')
        self.assertIsNone(chat_media.edit_policy(self.backend, item, 4, now=expired)['edit_text'])
        self.assertEqual(chat_media.edit_policy(self.backend, item, 1, now=expired)['edit_text'], 'abc')
        broadcast = t.Channel(5, 'Channel', t.ChatPhotoEmpty(), NOW, broadcast=True, creator=True)
        self.backend._capability_entities[-15] = broadcast
        self.assertEqual(chat_media.edit_policy(self.backend, message(raw_text='post', out=False), -15, now=expired)['edit_text'], 'post')
        for options in ({'service': True}, {'forwarded': True}, {'media_kind': 'sticker'},
                        {'via_bot_id': 2}, {'out': False}, {'media_kind': 'contact'}):
            self.assertIsNone(chat_media.edit_policy(self.backend, message(raw_text='abc', **options), 1)['edit_text'])

    def test_caption_and_replacement_are_independent(self):
        photo = message(media=t.MessageMediaPhoto(), media_kind='image', grouped_id=7)
        edit = chat_media.edit_policy(self.backend, photo, 1)
        self.assertEqual((edit['edit_text'], edit['edit_media']), ('', 'visual'))
        voice = message(media=t.MessageMediaDocument(document=document(2, t.DocumentAttributeAudio(5, voice=True))), media_kind='audio')
        self.assertEqual(chat_media.edit_policy(self.backend, voice, 1)['edit_text'], '')
        self.assertIsNone(chat_media.edit_policy(self.backend, voice, 1)['edit_media'])
        round_note = message(media=t.MessageMediaDocument(document=document(3, t.DocumentAttributeVideo(7, 32, 32, round_message=True))), media_kind='video')
        self.assertIsNone(chat_media.edit_policy(self.backend, round_note, 1)['edit_text'])


class Catalogue(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.core = Core.__new__(Core)

        self.core.locked = False
        self.backend = Obj(client=AsyncMock())
        self.core.accounts = Obj(current='test', services={'test': Obj(backend=self.backend)})
        self.core.text = str

    async def test_saved_gifs_and_search(self):
        doc = document(42, mime='video/mp4')
        self.backend.client.return_value = Obj(gifs=[doc])
        self.assertEqual((await self.core.api_sticker_documents('gifs'))[0]['id'], '42')
        self.backend.client._config = Obj(gif_search_username='gif')
        class Result(list):
            next_offset = 'opaque'
        self.backend.client.inline_query.return_value = Result([Obj(type='gif', document=doc)])
        found = await self.core.api_sticker_search('😅', custom='gifs')
        self.backend.client.inline_query.assert_awaited_once_with('gif', '😅', offset='')
        self.assertEqual((found['next'], found['documents'][0]['id']), ('opaque', '42'))

    async def test_document_batch_deduplicates_before_fetching_packs(self):
        documents = [document(i, t.DocumentAttributeCustomEmoji('😁', t.InputStickerSetID(pack, 0)))
                     for i, pack in [(18, 12), (19, 12), (21, 14)]]
        self.backend.custom_emoji_documents = AsyncMock(return_value=documents)
        def pack(doc):
            return Obj(set=Obj(id=doc.attributes[0].stickerset.id, installed_date=None, title='Emoji'), documents=[doc])
        self.backend.document_pack = AsyncMock(side_effect=pack)
        data = await self.core.api_message_packs(['21', '18', '19', '21'])
        self.assertEqual([x['pack']['id'] for x in data], ['14', '12'])
        self.backend.custom_emoji_documents.assert_awaited_once_with([21, 18, 19])
        self.assertEqual(self.backend.document_pack.await_count, 2)

    async def test_coloured_heart_and_sticker_effect(self):
        self.backend.client.return_value = Obj(documents=[document(11)], packs=[t.StickerPack('❤️', [11])])
        self.assertEqual((await self.core.api_message_effect('💜'))['id'], '11')
        self.assertIsNone(await self.core.api_message_effect('text'))
        self.core.remember_documents([document(23, video_thumbs=[t.VideoSize('f', 512, 512, 123)])])
        self.assertEqual((await self.core.api_message_effect(sticker='23'))['id'], '-23')
        self.assertIsNone(await self.core.api_message_effect(sticker='11'))

    async def test_skin_tone_effect_prefers_exact_then_uses_base(self):
        self.backend.client.return_value = Obj(documents=[document(11), document(12)], packs=[
            t.StickerPack('👍', [11]), t.StickerPack('👍🏾', [12])])
        self.assertEqual((await self.core.api_message_effect('👍🏽'))['id'], '11')
        self.assertEqual((await self.core.api_message_effect('👍🏾'))['id'], '12')
        self.assertIsNone(await self.core.api_message_effect('👎🏾'))
        self.backend.client.assert_awaited_once()
