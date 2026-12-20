"""Offline desktop chat coverage for TeleGraph 5.2."""
from pathlib import Path
from types import SimpleNamespace as NS
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import AsyncMock, patch

from PIL import Image
from telethon import types as t
from tg_ascii.chat_capabilities import edit_file_types
from tg_ascii.message_media import fitted_thumbnail, large_emoji, media_bounds, premium_thumb
from tg_ascii.sticker_picker import message_sets
from tg_ascii.sticker_search import search_gifs


class Layout(unittest.TestCase):
    def test_sizes_and_exclusions(self):
        for body, result in [('😭', (94,1,'😭')), ('👩‍🎤', (94,1,'👩‍🎤')), ('🇪🇸', (94,1,'🇪🇸')),
                             ('😭😉😅😇', (49,4,'')), ('😀😀\n😀', (78,2,'')), ('😀!', None), ('7', None)]:
            self.assertEqual(large_emoji(NS(text=body)),result)
        self.assertIsNone(large_emoji(NS(text='😀',entities=(t.MessageEntityBold(0,2),))))
        self.assertIsNone(large_emoji(NS(text='😀',media=object())))
        self.assertEqual(large_emoji(NS(text='😀',entities=(t.MessageEntityCustomEmoji(0,2,16),))), (94,1,'😀'))

    def test_fitted_photo_background_and_video_limits(self):
        photo=NS(media_kind='image',media=NS(photo=NS(sizes=[NS(w=100,h=400)])))
        self.assertEqual(media_bounds(photo,400), (170,440))
        self.assertEqual(media_bounds(photo,400,True), (400,440))
        self.assertEqual(media_bounds(photo,85), (85,340))
        video=NS(media_kind='video',media=NS(document=NS(attributes=[NS(w=16,h=10)])))
        self.assertEqual(media_bounds(video,400), (400,250))
        with TemporaryDirectory() as temporary:
            path=Path(temporary)/'photo.png'
            Image.new('RGB',(100,400),'red').save(path)
            output=fitted_thumbnail(path,(170,440))
            self.assertEqual(output.size,(170,440))
            self.assertEqual(output.getpixel((1,1)),(255,0,0))

    def test_restrict_album_replacements_and_premium_effect(self):
        permissions=NS(allows=lambda action:True)
        msg=NS(media_kind='audio',media=NS(document=NS(attributes=[])),grouped_id=1)
        self.assertEqual([x[0] for x in edit_file_types(permissions,msg)],['Archivo de audio'])
        msg.media.document.attributes=[NS(voice=True)]
        self.assertFalse(edit_file_types(permissions,msg))
        msg.media_kind='sticker'
        msg.media.document.video_thumbs=[NS(type='f',size=8)]
        self.assertIs(premium_thumb(msg),msg.media.document.video_thumbs[0])


class Catalogue(unittest.IsolatedAsyncioTestCase):
    async def test_skin_tone_effect_prefers_exact_then_uses_base(self):
        from tg_ascii.message_media import effect_frames
        base, exact = NS(id=11), NS(id=12)
        response = NS(documents=[base, exact], packs=[t.StickerPack('👍', [11]), t.StickerPack('👍🏾', [12])])
        backend = NS(client=AsyncMock(return_value=response))
        with patch('tg_ascii.animation.emoji_file', new=AsyncMock(return_value=None)) as resolve:
            for mark, expected in [('👍🏽', base), ('👍🏾', exact)]:
                await effect_frames(None, backend, 'test', None, mark)
                self.assertIs(resolve.await_args.args[1], expected)
            await effect_frames(None, backend, 'test', None, '👎🏾')
            self.assertEqual(resolve.await_count, 2)
        backend.client.assert_awaited_once()

    async def test_packs_once_in_message_order(self):
        docs=[NS(id=i,attributes=[t.DocumentAttributeCustomEmoji('😀',t.InputStickerSetID(pack,77))])
              for i,pack in [(1,8),(2,9),(3,8)]]
        async def resolve(doc):
            return NS(set=NS(title=str(doc.attributes[0].stickerset.id)))
        backend=NS(custom_emoji_documents=AsyncMock(return_value=list(reversed(docs))),
                   document_pack=AsyncMock(side_effect=resolve))
        result=await message_sets(backend,None,[1,2,3])
        self.assertEqual([item[0] for item in result],['8','9'])
        self.assertEqual(backend.document_pack.await_count,2)

    async def test_saved_gif_and_search_preserve_opaque_offset(self):
        class Page(list):
            next_offset='a:1'
        backend=NS(client=AsyncMock(return_value=NS(gifs=[NS(id=55)])))
        backend.client._config=NS(gif_search_username='sample')
        backend.client.inline_query=AsyncMock(return_value=Page())
        self.assertEqual((await search_gifs(backend))['documents'][0].id,55)
        self.assertEqual((await search_gifs(backend,'test','page:2'))['next'],'a:1')
        backend.client.inline_query.assert_awaited_once_with('sample','test',offset='page:2')


class LocalizedControls(unittest.TestCase):
    def test_chat_and_news_actions_in_all_desktop_languages(self):
        from tg_ascii import i18n
        from tg_ascii.translations_v52_messages import ALIASES, KEYS
        self.addCleanup(i18n.set_language, i18n.get_language())
        for language in i18n.LANGUAGES:
            i18n.set_language(language)
            for original, english in ALIASES.items():
                self.assertEqual(i18n.tr(original), i18n.tr(english), (language, original))
            for key in KEYS:
                self.assertTrue(i18n.tr(key).strip(), (language, key))
            users = i18n.tr('{count} usuarios al mes')
            self.assertEqual(users.count('{count}'), 1, language)
            self.assertIn('230', users.format(count=230), language)
            if language != 'en':
                self.assertNotEqual(users, '{count} monthly users', language)
            packs = i18n.tr('View {count} packs')
            self.assertEqual(packs.count('{count}'), 1, language)
            self.assertIn('3', packs.format(count=3), language)
            if language != 'en':
                self.assertNotEqual(packs, 'View {count} packs', language)
