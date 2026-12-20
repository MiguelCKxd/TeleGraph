"""4.1 points 15 and 16: «Edit profile» and the Premium «Profile» / «Name» styles, against a fake Telegram."""
import asyncio
import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, Mock

from telethon import errors, functions, types
from tg_ascii_mobile.core import Core


# Ids of the fake Telegram's records, named for what they stand for.
SELF_ID, PHOTO_ID, PHOTO_HASH = 7, 5, 6
NAME_COLOR, NAME_ICON, PROFILE_COLOR = 5, 99, 3
CHOSEN_COLOR, CHOSEN_ICON, GIFT_ID, EMOJI_ID = 4, 123, 777, 555
BOT_ID, PERSON_ID, ACCESS_HASH = 50, 51, 8
FIRST_GRADIENT_COLOUR = 0x5a7fff  # account_edit.EMOJI_BACKGROUNDS[0][0]
PRIVACY_ERROR = errors.RPCError(None, 'PRIVACY_FAIL', 400)
STICKER_ID = 7001  # a sticker in a pack
LOOSE_STICKER_ID = 7002  # a sticker in no pack
UNKNOWN_STICKER_ID = 7003  # never listed to the app
STICKER_PACK_ID = 8001
STICKER_PACK_HASH = 8002


def me(**fields):
    base = dict(id=SELF_ID, is_self=True, first_name='Ana', last_name='', username='ana_t', phone='34600000000',
                premium=True, color=types.PeerColor(color=NAME_COLOR, background_emoji_id=NAME_ICON),
                profile_color=types.PeerColor(color=PROFILE_COLOR))
    base.update(fields)
    return SimpleNamespace(**base)


class AccountEditTests(IsolatedAsyncioTestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.core = Core(Path(temp.name), 'iOS')
        self.core.loop.close()
        self.core.loop = Mock(create_task=asyncio.create_task)
        self.client = AsyncMock()
        self.full = SimpleNamespace(about='Hola', birthday=types.Birthday(25, 11, 1990), personal_channel_id=None,
                                    profile_photo=types.Photo(id=PHOTO_ID, access_hash=PHOTO_HASH, file_reference=b'r', date=None,
                                                              sizes=[], dc_id=1))
        self.user = me()
        self.privacy = {'Bio': [types.PrivacyValueAllowAll()],
                        'Birthday': [types.PrivacyValueAllowContacts(), types.PrivacyValueAllowUsers([3])]}
        self.backend = SimpleNamespace(client=self.client, privacy=AsyncMock(side_effect=self.read_privacy),
                                       save_privacy=AsyncMock(), custom_emoji_documents=AsyncMock(return_value=[]))
        self.core.accounts = SimpleNamespace(current='first', services={'first': SimpleNamespace(backend=self.backend)},
                                             refresh_account=AsyncMock())
        self.core.emit = Mock()
        self.core.account_list = Mock(return_value=[])
        self.sent = []
        self.client.side_effect = self.answer

    async def read_privacy(self, label):
        return SimpleNamespace(rules=self.privacy[label])

    async def answer(self, request):
        self.sent.append(request)
        if isinstance(request, functions.users.GetFullUserRequest):
            return SimpleNamespace(full_user=self.full, users=[self.user], chats=[])
        if isinstance(request, functions.account.GetConnectedBotsRequest):
            return SimpleNamespace(connected_bots=[], users=[])
        return True

    async def test_details_read_everything_edit_profile_shows(self):
        details = await self.core.call('account_details', {'account': 'first'})
        self.assertEqual((details['first'], details['about'], details['username'], details['phone']),
                         ('Ana', 'Hola', 'ana_t', '34600000000'))
        self.assertEqual(details['birthday'], {'day': 25, 'month': 11, 'year': 1990})
        self.assertEqual(details['privacy']['about'], {'base': 'Everyone', 'exceptions': False})
        self.assertEqual(details['privacy']['birthday'], {'base': 'Contacts only', 'exceptions': True})
        self.assertTrue(details['photo'])
        self.assertIsNone(details['automation'])
        self.assertEqual(details['name_style'], {'color': NAME_COLOR, 'background_emoji_id': str(NAME_ICON), 'collectible': None, 'colors': None})
        self.assertEqual(details['profile_style']['color'], PROFILE_COLOR)
        with self.assertRaisesRegex(ValueError, 'active account'):
            await self.core.call('account_details', {'account': 'second'})

    async def test_a_privacy_that_fails_still_shows_the_screen(self):
        self.backend.privacy.side_effect = PRIVACY_ERROR
        details = await self.core.call('account_details', {'account': 'first'})
        self.assertEqual(details['privacy'], {'about': None, 'birthday': None})

    async def test_birthday_privacy_and_channel_go_to_telegram(self):
        await self.core.call('set_birthday', {'day': 3, 'month': 4, 'account': 'first'})
        request = next(item for item in self.sent if isinstance(item, functions.account.UpdateBirthdayRequest))
        self.assertEqual((request.birthday.day, request.birthday.month, request.birthday.year), (3, 4, None))
        self.sent.clear()
        await self.core.call('set_birthday', {'account': 'first'})
        request = next(item for item in self.sent if isinstance(item, functions.account.UpdateBirthdayRequest))
        self.assertIsNone(request.birthday)
        await self.core.call('set_profile_privacy', {'field': 'birthday', 'base': 'Nobody', 'account': 'first'})
        label, base, snapshot = self.backend.save_privacy.await_args.args
        self.assertEqual((label, base), ('Birthday', 'Nobody'))
        self.assertEqual(snapshot.rules, self.privacy['Birthday'])
        with self.assertRaises(ValueError):
            await self.core.call('set_profile_privacy', {'field': 'phone', 'base': 'Nobody', 'account': 'first'})
        with self.assertRaises(ValueError):
            await self.core.call('set_birthday', {'day': 31, 'month': 2, 'account': 'first'})

    async def test_styles_with_icons_a_gift_and_reset(self):
        await self.core.call('set_style', {'field': 'profile_color', 'color': CHOSEN_COLOR, 'background_emoji': str(CHOSEN_ICON), 'account': 'first'})
        request = next(item for item in self.sent if isinstance(item, functions.account.UpdateColorRequest))
        self.assertTrue(request.for_profile)
        self.assertEqual((request.color.color, request.color.background_emoji_id), (CHOSEN_COLOR, CHOSEN_ICON))
        self.assertTrue(bytes(request))
        self.sent.clear()
        await self.core.call('set_style', {'field': 'name_color', 'collectible': str(GIFT_ID), 'account': 'first'})
        request = next(item for item in self.sent if isinstance(item, functions.account.UpdateColorRequest))
        self.assertFalse(request.for_profile)
        self.assertIsInstance(request.color, types.InputPeerColorCollectible)
        self.sent.clear()
        await self.core.call('set_style', {'field': 'name_color', 'account': 'first'})
        request = next(item for item in self.sent if isinstance(item, functions.account.UpdateColorRequest))
        self.assertIsNone(request.color)
        with self.assertRaises(ValueError):
            await self.core.call('set_style', {'field': 'chat_color', 'color': 1, 'account': 'first'})

    async def test_emoji_photo_and_removing_the_photo(self):
        options = await self.core.call('emoji_photo_options', {})
        self.assertGreaterEqual(len(options['backgrounds']), 6)
        await self.core.call('set_emoji_photo', {'emoji': str(EMOJI_ID), 'background': options['backgrounds'][0], 'account': 'first'})
        request = next(item for item in self.sent if isinstance(item, functions.photos.UploadProfilePhotoRequest))
        self.assertIsNone(request.file)
        self.assertEqual(request.video_emoji_markup.emoji_id, EMOJI_ID)
        self.assertEqual(request.video_emoji_markup.background_colors[0], FIRST_GRADIENT_COLOUR)
        self.assertTrue(bytes(request))
        self.core.emit.assert_called()
        await self.core.call('delete_my_photo', {'account': 'first'})
        request = next(item for item in self.sent if isinstance(item, functions.photos.DeletePhotosRequest))
        self.assertEqual(request.id[0].id, PHOTO_ID)
        with self.assertRaises(ValueError):
            await self.core.call('set_emoji_photo', {'emoji': '1', 'background': ['blue'], 'account': 'first'})

    async def test_a_sticker_photo_names_its_pack(self):
        pack = types.InputStickerSetID(STICKER_PACK_ID, STICKER_PACK_HASH)
        sticker = types.Document(STICKER_ID, 1, b'', None, 'image/webp', 1, 0,
                                 [types.DocumentAttributeSticker('🙂', pack)])
        loose = types.Document(LOOSE_STICKER_ID, 1, b'', None, 'image/webp', 1, 0,
                               [types.DocumentAttributeSticker('🙂', types.InputStickerSetEmpty())])
        self.core.remember_documents([sticker, loose])
        options = await self.core.call('emoji_photo_options', {})
        await self.core.call('set_emoji_photo', {'emoji': str(STICKER_ID), 'background': options['backgrounds'][0],
                                                 'sticker': True, 'account': 'first'})
        request = next(item for item in self.sent if isinstance(item, functions.photos.UploadProfilePhotoRequest))
        self.assertIsInstance(request.video_emoji_markup, types.VideoSizeStickerMarkup)
        self.assertEqual(request.video_emoji_markup.sticker_id, STICKER_ID)
        self.assertEqual(request.video_emoji_markup.stickerset.id, STICKER_PACK_ID)
        self.assertTrue(bytes(request))
        with self.assertRaises(ValueError):
            await self.core.call('set_emoji_photo', {'emoji': str(LOOSE_STICKER_ID), 'background': options['backgrounds'][0],
                                                     'sticker': True, 'account': 'first'})
        with self.assertRaises(LookupError):
            await self.core.call('set_emoji_photo', {'emoji': str(UNKNOWN_STICKER_ID), 'background': options['backgrounds'][0],
                                                     'sticker': True, 'account': 'first'})

    async def test_a_picture_is_uploaded_and_its_staged_file_goes(self):
        staged = self.core.staging_path('photo.jpg')
        staged.write_bytes(b'\xff\xd8 picture')
        self.client.upload_file = AsyncMock(return_value=types.InputFile(1, 1, 'photo.jpg', ''))
        await self.core.call('set_my_photo', {'key': staged.name, 'account': 'first'})
        request = next(item for item in self.sent if isinstance(item, functions.photos.UploadProfilePhotoRequest))
        self.assertEqual(request.file.name, 'photo.jpg')
        self.assertFalse(staged.exists())

    async def test_automation_connects_and_removes_a_bot(self):
        self.client.get_entity = AsyncMock(return_value=types.User(id=BOT_ID, access_hash=ACCESS_HASH, bot=True, first_name='Helper'))
        await self.core.call('set_automation', {'username': '@helper_bot', 'account': 'first'})
        request = next(item for item in self.sent if isinstance(item, functions.account.UpdateConnectedBotRequest))
        self.assertFalse(request.deleted)
        self.assertTrue(request.recipients.exclude_selected and request.rights.reply)
        self.assertTrue(bytes(request))
        self.client.get_entity = AsyncMock(return_value=types.User(id=PERSON_ID, access_hash=ACCESS_HASH, first_name='Person'))
        with self.assertRaisesRegex(ValueError, 'bot'):
            await self.core.call('set_automation', {'username': 'person', 'account': 'first'})
