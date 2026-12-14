"""4.1: both Premium editors use the same style contract, including 64-bit gifts and emoji."""
import json
from pathlib import Path
from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase, TestCase
from unittest.mock import AsyncMock

from telethon import functions, types
from tg_ascii_mobile.account_edit import AccountEditor
from tg_ascii_mobile.core import Core
from tg_ascii_mobile.translations_mobile_41b import KEYS, LABELS

ROOT = Path(__file__).resolve().parents[1]
DOCUMENT = 9_100_000_000_000_000_123
GIFT = DOCUMENT + 100


class StyleSelections(IsolatedAsyncioTestCase):
    def setUp(self):
        self.editor = AccountEditor()
        self.editor.check_active_account = lambda owner: Core.check_active_account(self.editor, owner)
        self.editor.account = 'owner'
        self.editor.text = str
        self.editor.remember_documents = lambda documents: Core.remember_documents(self.editor, documents)
        self.client = AsyncMock()
        self.editor.backend = SimpleNamespace(client=self.client, custom_emoji_documents=AsyncMock())
        self.editor.api_account_details = AsyncMock(return_value={})

    async def test_icons_and_collectibles_keep_distinct_document_and_gift_ids(self):
        doc = SimpleNamespace(id=DOCUMENT, mime_type='image/webp', attributes=[])
        self.client.return_value = SimpleNamespace(document_id=[DOCUMENT])
        self.editor.backend.custom_emoji_documents.return_value = [doc]
        icons = await self.editor.api_style_icons('owner')
        self.assertIsInstance(self.client.call_args.args[0], functions.account.GetDefaultBackgroundEmojisRequest)
        self.assertEqual(icons[0]['id'], str(DOCUMENT))
        self.assertIs(self.editor.sticker_store[DOCUMENT], doc)

        color = types.PeerColorCollectible(GIFT, DOCUMENT, DOCUMENT + 1, 0x112233, [0x112233, 0x00AABB])
        model = types.StarGiftAttributeModel('Test', doc, None)
        gift = types.StarGiftUnique(GIFT, 99, 'Test', 'Test-24', 24, [model], 10, 10, peer_color=color)
        self.client.return_value = SimpleNamespace(gifts=[SimpleNamespace(gift=gift), SimpleNamespace(gift=None)])
        gifts = await self.editor.api_style_gifts('owner')
        self.assertTrue(self.client.call_args.args[0].peer_color_available)
        self.assertEqual(gifts, [dict(id=str(GIFT), title='Test', num=24, emoji=str(DOCUMENT),
                                     colors=['#112233', '#00aabb'], background_emoji_id=str(DOCUMENT + 1))])
        self.client.return_value = True
        await self.editor.api_set_style('profile_color', collectible=gifts[0]['id'], account='owner')
        self.assertEqual(self.client.call_args.args[0].color.collectible_id, GIFT)

    async def test_zero_is_a_color_and_an_icon_can_be_removed_independently(self):
        self.client.return_value = True
        for icon in (str(DOCUMENT), None):
            await self.editor.api_set_style('name_color', color=0, background_emoji=icon, account='owner')
            request = self.client.call_args.args[0]
            self.assertFalse(request.for_profile)
            self.assertEqual(request.color.color, 0)
            self.assertEqual(request.color.background_emoji_id, DOCUMENT if icon else None)
        await self.editor.api_set_style('name_color', account='owner')
        self.assertIsNone(self.client.call_args.args[0].color)

    async def test_wrong_owner_and_telegram_rejection_are_not_successful_saves(self):
        with self.assertRaises(ValueError):
            await self.editor.api_set_style('profile_color', color=0, account='other')
        self.client.assert_not_awaited()
        self.client.return_value = False
        with self.assertRaises(ValueError):
            await self.editor.api_set_style('profile_color', color=0, account='owner')
        self.editor.api_account_details.assert_not_awaited()


class NativeStyleScreens(TestCase):
    def test_native_entries_use_live_styles_and_the_same_catalogue(self):
        self.assertTrue(all(len(words) == len(KEYS) for words in LABELS.values()))
        index = json.loads((ROOT / 'src/tg_ascii_mobile/web_keys.json').read_text('utf-8'))
        self.assertLessEqual(set(KEYS), set(index))
        for platform, extension in [('ios', 'swift'), ('android', 'kt')]:
            with self.subTest(platform=platform):
                folder = ROOT / 'native' / platform / 'App'
                screen = (folder / f'TGProfileStyleScreen.{extension}').read_text('utf-8')
                store = (folder / f'TGStore.{extension}').read_text('utf-8')
                for call in ('accountDetails', 'premiumSettings', 'styleIcons', 'styleGifts', 'setStyle'):
                    self.assertIn(f'.{call}(', screen)
                for view in ('TGPeerStyle', 'TGPeerStripe', 'TGPeerPattern'):
                    self.assertIn(view, screen)
                for key in KEYS:
                    self.assertIn(f'"{key}"', screen)
                    self.assertIn(f'"{key}"', store)


class EmojiChoices43(IsolatedAsyncioTestCase):
    """4.3, point 6: the pickers offer Telegram's set and then every custom emoji pack of the account."""
    def setUp(self):
        self.editor = AccountEditor()
        self.editor.check_active_account = lambda owner: Core.check_active_account(self.editor, owner)
        self.editor.account = 'owner'
        self.editor.text = str
        self.editor.remember_documents = lambda documents: Core.remember_documents(self.editor, documents)
        self.client = AsyncMock(return_value=SimpleNamespace(document_id=[DOCUMENT]))

    def document(self, ident):
        return SimpleNamespace(id=ident, mime_type='image/webp', attributes=[])

    async def test_packs_follow_the_suggested_emoji_without_repeats(self):
        packs = [SimpleNamespace(id=1), SimpleNamespace(id=2)]
        contents = {1: [self.document(DOCUMENT), self.document(DOCUMENT + 1)], 2: [self.document(DOCUMENT + 2)]}
        self.editor.backend = SimpleNamespace(
            client=self.client, custom_emoji_documents=AsyncMock(return_value=[self.document(DOCUMENT)]),
            sticker_packs=AsyncMock(return_value=packs), sticker_documents=AsyncMock(side_effect=lambda pack: contents[pack.id]))
        for call in (self.editor.api_style_icons, self.editor.api_emoji_photo_emoji):
            ids = [item['id'] for item in await call('owner')]
            self.assertEqual(ids, [str(DOCUMENT), str(DOCUMENT + 1), str(DOCUMENT + 2)])
        self.editor.backend.sticker_packs.assert_awaited_with(True)

    async def test_a_pack_that_fails_is_left_out(self):
        packs = [SimpleNamespace(id=1), SimpleNamespace(id=2)]

        async def documents(pack):
            if pack.id == 1:
                raise ConnectionError('offline')
            return [self.document(DOCUMENT + 2)]
        self.editor.backend = SimpleNamespace(
            client=self.client, custom_emoji_documents=AsyncMock(return_value=[self.document(DOCUMENT)]),
            sticker_packs=AsyncMock(return_value=packs), sticker_documents=documents)
        ids = [item['id'] for item in await self.editor.api_style_icons('owner')]
        self.assertEqual(ids, [str(DOCUMENT), str(DOCUMENT + 2)])
