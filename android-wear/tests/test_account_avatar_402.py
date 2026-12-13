"""Modern Settings tab: test the actual account and /avatar contracts plus native rendering hooks."""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace as NS
from unittest import IsolatedAsyncioTestCase, TestCase
from unittest.mock import AsyncMock

from tg_ascii_mobile.core import Core
from tg_ascii_mobile.server import Server

NATIVE = Path(__file__).resolve().parents[1] / 'native'


class AccountPortrait(IsolatedAsyncioTestCase):
    def setUp(self):
        accounts = NS(current='personal', entries={'work': {'user_id': 9}, 'personal': {'user_id': 101}},
                      labels={'personal': 'Ángela de León', 'work': 'Tom'}, failures={})
        self.core = NS(accounts=accounts, account=accounts.current, locked=False, token='preview',
                       prefs=NS(values={'account_aliases': {'personal': 'Casa'}}), avatar_file=AsyncMock())
        self.server = Server(self.core)
        self.server.respond = AsyncMock()
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.picture = Path(folder.name) / 'portrait.jpg'
        self.picture.write_bytes(b'portrait')

    async def get_avatar(self):
        me = next(item for item in Core.account_list(self.core) if item['current'])
        query = {'t': self.core.token, 'peer': str(me['user_id']), 'account_key': me['key']}
        await self.server.avatar(None, {}, query)
        return self.server.respond.await_args.args[1:3]

    async def test_real_name_is_available_even_with_a_local_alias_and_no_photo(self):
        me = next(item for item in Core.account_list(self.core) if item['current'])
        self.assertEqual((me['label'], me['alias']), ('Ángela de León', 'Casa'))
        self.core.avatar_file.return_value = None
        self.assertEqual((await self.get_avatar())[0], 404)
        self.core.avatar_file.assert_awaited_once_with(101, False)
        self.core.avatar_file.return_value = self.picture
        self.assertEqual(await self.get_avatar(), (200, b'portrait'))

    async def test_late_photo_cannot_cross_accounts_or_the_lock(self):
        async def change_while_loading(peer, big):
            self.core.account = 'work'
            return self.picture
        self.core.avatar_file.side_effect = change_while_loading
        self.assertEqual((await self.get_avatar())[0], 403)
        self.core.locked = True
        self.assertEqual((await self.get_avatar())[0], 403)
        self.core.avatar_file.assert_awaited_once()


class NativeAccountAvatar(TestCase):
    def test_ios_tab_keeps_the_chat_palette_and_original_colors(self):
        code = (NATIVE / 'ios/App/TGAccountAvatar.swift').read_text('utf-8')
        self.assertIn('func tgAccountAvatarImage(_ store: TGStore, side: CGFloat = 28) async -> UIImage?', code)
        self.assertIn('"/avatar", ["peer": String(peer), "account_key": key]', code)
        self.assertIn('store.revision == revision', code)
        self.assertIn('TGChat.palette[chat.paletteIndex]', code)
        self.assertIn('chat.initials', code)
        self.assertIn('.scaledToFill()', code)
        self.assertIn('.clipShape(Circle())', code)
        self.assertIn('.withRenderingMode(.alwaysOriginal)', code)

    def test_android_isolates_the_bitmap_and_reuses_the_modern_initials(self):
        code = (NATIVE / 'android/App/TGAccountAvatar.kt').read_text('utf-8')
        self.assertIn('fun TGAccountAvatar(store: TGStore, size: Dp)', code)
        self.assertIn('"/avatar", mapOf("peer" to it.toString(), "account_key" to account.key)', code)
        self.assertLess(code.index('key(account.key, url)'), code.index('fetchImage(url)'))
        self.assertIn('TGModernChatAvatar(store, TGChat(id = peer ?: 0L, name = name), size)', code)
        self.assertIn('ContentScale.Crop', code)
        self.assertIn('.clip(CircleShape)', code)
