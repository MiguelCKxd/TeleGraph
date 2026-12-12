"""Contract of the synthetic 3u profiles used in the native design previews."""
import unittest
from tools.native_preview import CHANNEL, PreviewCore


class ProfileListPreview(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.core = PreviewCore('test')
        self.core.stage, self.core.account = 'ready', 'account'

    async def call(self, method, **params):
        return await self.core.call(method, params)

    async def test_exact_photos_and_opaque_gift_cursor(self):
        profile = await self.call('profile', peer=201)
        first = await self.call('profile_photos', peer=201, account='account')
        second = await self.call('profile_photos', peer=201, account='account', offset=first['next'])
        ids = [row['id'] for row in first['items'] + second['items']]
        self.assertEqual(len(set(ids)), 3)
        self.assertNotIn(profile['photo_id'], ids)  # The current personal/public image can be outside history.
        self.assertIsNone(second['next'])
        photo = await self.core.profile_gallery_file(201, ids[1], 'account', 1, True)
        self.assertTrue(photo.read_bytes().startswith(b'\x89PNG'))
        with self.assertRaises(PermissionError):
            await self.core.profile_gallery_file(201, ids[1], 'work', 1)
        gift = await self.call('profile_tab', peer=201, kind='gifts')
        last = await self.call('profile_tab', peer=201, kind='gifts', offset=gift['next'])
        self.assertIsInstance(gift['next'], str)
        self.assertNotEqual(last['items'], gift['items'])
        self.assertIsNone(last['next'])

    async def test_card_editing_preview_and_exact_post(self):
        await self.call('contact_note', peer=201, text='Nota de prueba')
        await self.call('contact_card_appearance', account='account', changes={'contact_avatar_size': 72})
        profile = await self.call('profile', peer=201)
        self.assertEqual(profile['card']['contact_avatar_size'], 72)
        self.assertEqual(profile['note'], 'Nota de prueba')
        post = await self.call('personal_channel_preview', peer=profile['personal_channel'], id=profile['personal_channel_message'])
        self.assertIn(post['text'], self.core.message(CHANNEL, profile['personal_channel_message'])['text'])
        self.core.account = 'work'
        profile = await self.call('profile', peer=201)
        self.assertNotEqual(profile['note'], 'Nota de prueba')
        self.assertNotEqual(profile['card']['contact_avatar_size'], 72)
        with self.assertRaises(ValueError):
            await self.call('contact_card_appearance', account='account', changes={'contact_avatar_size': 100})

    async def test_setting_suggesting_and_removing_a_photo(self):
        async def change(suggest):
            chosen = (await self.call('pick_files', kind='gallery'))[0]
            staged = self.core.staged(chosen['key'])
            await self.call('contact_photo', peer=202, key=chosen['key'], suggest=suggest)
            self.assertFalse(staged.exists())
            return await self.call('profile', peer=202)
        self.assertFalse((await change(True))['personal_photo'])
        self.assertTrue((await change(False))['personal_photo'])
        await self.call('contact_photo', peer=202)
        self.assertFalse((await self.call('profile', peer=202))['personal_photo'])
