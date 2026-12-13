"""4.2 point 10: the QR code of a person or of your own account, its look kept per account, and «Add with QR code»
finding the person a scanned code opens."""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, Mock

from tg_ascii_mobile import qr_card
from tg_ascii_mobile.core import Core

ME, ANA, NO_NAME = 100, 201, 202
MY_USERNAME, ANA_USERNAME = 'miguel_ck', 'asta_720'
ANA_PHONE = '34600111222'
PINK = 6
FIRE, FIRE_DOCUMENT = '🔥', '5368324170671202286'
HEART, STAR = '❤️', '⭐'
OTHER_GIFT_ID = '6014591077976114308'
GIFT_ID, GIFT_EMOJI = '6014591077976114307', '5370869711888194012'
GIFT_COLOURS = ['#6d4c41', '#3e2723']
STAGED_KEY = 'qr-picture'


class FakeBackend:
    def __init__(self):
        self.profiles = {
            'me': {'id': ME, 'name': 'Miguel', 'usernames': [MY_USERNAME], 'is_user': True, 'is_self': True},
            ANA: {'id': ANA, 'name': 'Asta', 'usernames': [ANA_USERNAME], 'is_user': True},
            NO_NAME: {'id': NO_NAME, 'name': 'Bruno', 'usernames': [], 'is_user': True, 'phone': ANA_PHONE},
        }
        self.resolved = []

    async def profile(self, peer='me'):
        return dict(self.profiles[peer])

    async def resolve_chat(self, value):
        self.resolved.append(value)
        return SimpleNamespace(id=ANA, name='Asta')


class QrCardTests(IsolatedAsyncioTestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.core = Core(self.root, 'iOS')
        self.core.loop.close()
        self.core.loop = Mock()
        self.backend = FakeBackend()
        self.core.accounts = SimpleNamespace(current='first', services={'first': SimpleNamespace(backend=self.backend)})
        self.core.chat_json = lambda chat: {'id': chat.id, 'name': chat.name}

    async def test_a_persons_code_opens_their_username(self):
        code = await self.core.api_qr_code(ANA)
        self.assertEqual(code['link'], f'https://t.me/{ANA_USERNAME}')
        self.assertEqual(code['label'], '@' + ANA_USERNAME.upper())
        self.assertFalse(code['mine'])
        self.assertNotIn('style', code)
        # A square of modules with the finder pattern in its top left corner.
        matrix = code['matrix']
        self.assertEqual(len(matrix), len(matrix[0]))
        self.assertTrue(all(matrix[0][:7]))

    async def test_without_a_username_the_code_opens_their_number(self):
        code = await self.core.api_qr_code(NO_NAME)
        self.assertEqual(code['link'], f'https://t.me/+{ANA_PHONE}')
        self.assertEqual(code['label'], 'Bruno')

    async def test_your_own_code_carries_its_look_and_the_colours(self):
        code = await self.core.api_qr_code()
        self.assertTrue(code['mine'])
        self.assertIsNone(code['style'])
        self.assertEqual(len(code['colors']), len(qr_card.COLORS))
        await self.core.api_set_qr_style({'kind': 'color', 'color': PINK})
        self.assertEqual((await self.core.api_qr_code())['style'], {'kind': 'color', 'color': PINK})

    async def test_the_look_is_kept_per_account(self):
        await self.core.api_set_qr_style({'kind': 'emoji', 'emoji': FIRE, 'emoji_id': FIRE_DOCUMENT, 'color': PINK})
        self.core.accounts.current = 'second'
        self.core.accounts.services['second'] = SimpleNamespace(backend=self.backend)
        self.assertIsNone((await self.core.api_qr_code())['style'])
        self.core.accounts.current = 'first'
        style = (await self.core.api_qr_code())['style']
        # A single emoji from the first 4.2 builds is read as a list of one.
        self.assertEqual(style, {'kind': 'emoji', 'emojis': [{'emoji': FIRE, 'emoji_id': FIRE_DOCUMENT}], 'color': PINK})
        # Without a colour, the emoji goes over Telegram's first one.
        plain = await self.core.api_set_qr_style({'kind': 'emoji', 'emoji': FIRE})
        self.assertEqual(plain['color'], 0)
        # Back to Telegram's default.
        await self.core.api_set_qr_style(None)
        self.assertIsNone((await self.core.api_qr_code())['style'])

    async def test_a_gift_keeps_only_what_draws_it(self):
        gift = {'id': GIFT_ID, 'title': 'Plush Pepe', 'colors': GIFT_COLOURS + ['red'], 'emoji': GIFT_EMOJI,
                'background_emoji_id': None, 'num': 12}
        style = await self.core.api_set_qr_style({'kind': 'gift', 'gift': gift})
        self.assertEqual(style['gifts'], [{'id': GIFT_ID, 'title': 'Plush Pepe', 'colors': GIFT_COLOURS,
                                           'emoji': GIFT_EMOJI, 'background_emoji_id': None}])

    async def test_several_emoji_or_gifts_make_one_pattern(self):
        emojis = [{'emoji': FIRE, 'emoji_id': FIRE_DOCUMENT}, {'emoji': HEART}, {'emoji': HEART}, {'emoji': STAR}]
        style = await self.core.api_set_qr_style({'kind': 'emoji', 'emojis': emojis, 'color': PINK})
        # Each once, in the order chosen.
        self.assertEqual([item['emoji'] for item in style['emojis']], [FIRE, HEART, STAR])
        many = [{'emoji': str(digit)} for digit in range(qr_card.MAX_PATTERN + 2)]
        style = await self.core.api_set_qr_style({'kind': 'emoji', 'emojis': many})
        self.assertEqual(len(style['emojis']), qr_card.MAX_PATTERN)
        gifts = [{'id': GIFT_ID}, {'id': OTHER_GIFT_ID}, {'id': GIFT_ID}]
        style = await self.core.api_set_qr_style({'kind': 'gift', 'gifts': gifts})
        self.assertEqual([gift['id'] for gift in style['gifts']], [GIFT_ID, OTHER_GIFT_ID])

    async def test_an_unknown_look_is_refused(self):
        for style in ({'kind': 'color', 'color': len(qr_card.COLORS)}, {'kind': 'emoji', 'emoji': ''},
                      {'kind': 'emoji', 'emojis': []}, {'kind': 'gift', 'gift': {'id': 'x'}}):
            with self.assertRaises(ValueError):
                await self.core.api_set_qr_style(style)

    async def test_an_unreadable_file_counts_as_no_look(self):
        (self.root / qr_card.STYLES_FILE).write_text('{not json', encoding='utf-8')
        self.assertIsNone((await self.core.api_qr_code())['style'])

    async def test_a_scanned_code_finds_the_person(self):
        found = await self.core.api_qr_person(f'https://t.me/{ANA_USERNAME}')
        self.assertEqual(found, {'chat': {'id': ANA, 'name': 'Asta'}})
        self.assertEqual(self.backend.resolved, ['@' + ANA_USERNAME])

    def test_what_a_code_points_at(self):
        self.assertEqual(qr_card.qr_target(f't.me/{ANA_USERNAME}'), '@' + ANA_USERNAME)
        self.assertEqual(qr_card.qr_target(f'https://t.me/+{ANA_PHONE}'), '+' + ANA_PHONE)
        self.assertEqual(qr_card.qr_target(f'tg://resolve?domain={ANA_USERNAME}'), '@' + ANA_USERNAME)
        self.assertEqual(qr_card.qr_target(f'tg://user?id={ANA}'), ANA)
        # Not people: an invite link, a folder link, another site.
        for text in ('https://t.me/+AbCdEf', 'https://t.me/addlist/abc', 'https://t.me/joinchat', 'https://example.com'):
            self.assertIsNone(qr_card.qr_target(text))

    async def test_another_link_is_given_back(self):
        self.assertEqual(await self.core.api_qr_person('https://example.com'), {'link': 'https://example.com'})

    async def test_the_picture_is_saved_through_the_system(self):
        picture = self.root / STAGED_KEY
        picture.write_bytes(b'png')
        self.core.staged = Mock(return_value=picture)
        self.core.open_file_with_system = AsyncMock(return_value={'opened': True, 'name': STAGED_KEY})
        result = await self.core.api_qr_export(STAGED_KEY, 'save_gallery')
        self.assertTrue(result['opened'])
        with self.assertRaises(ValueError):
            await self.core.api_qr_export(STAGED_KEY, 'delete')
