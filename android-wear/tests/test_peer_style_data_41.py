"""Public peer styles, cached palettes and reply headers. All Telegram responses are synthetic."""
import asyncio
import os
from tempfile import TemporaryDirectory
from types import SimpleNamespace as NS
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, Mock, patch

from telethon import functions, types
from tg_ascii.backend import Chat, Message
from tg_ascii.profile_customization import color_options
from tg_ascii_mobile.core import Core
from tg_ascii_mobile.native_ui import MARKER

ICON = 9_100_000_000_000_000_001


class PeerStyleData(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        env = patch.dict(os.environ)
        env.start()
        self.addCleanup(env.stop)
        self.core = core = Core(folder.name, 'iOS')
        core.loop.close()
        core.loop = asyncio.get_running_loop()
        (core.root / MARKER).write_text('modern')
        self.backend = backend = NS(client=AsyncMock(side_effect=self.palette), reply_contexts=AsyncMock())
        core.accounts = NS(current='one', services={'one': NS(backend=backend)})
        core.connection = 'online'
        core.emit = Mock()
        core.open_peer = 11
        self.user = types.User(11, first_name='Eva', color=types.PeerColor(0, ICON),
                               profile_color=types.PeerColor(42, ICON + 1))
        core.chats = [Chat(11, 'Eva', entity=self.user)]
        self.styles = core.peer_styles

    async def asyncTearDown(self):
        await asyncio.gather(*self.styles.reset(), return_exceptions=True)

    @staticmethod
    def palette(request):
        if isinstance(request, functions.help.GetPeerProfileColorsRequest):
            option = types.help.PeerColorOption(42, colors=types.help.PeerColorProfileSet(
                palette_colors=[0x123456], bg_colors=[0xF5A22C, 0x65819A], story_colors=[]))
        else:
            option = types.help.PeerColorOption(0, hidden=True, colors=types.help.PeerColorSet([0x4CA3CF]),
                                                dark_colors=types.help.PeerColorSet([0x123, 0xFFFFFF, 0xABCD00]))
        return types.help.PeerColors(0, [option])

    async def test_native_data_matches_profiles_contacts_search_and_chat_rows(self):
        backend, core = self.backend, self.core
        backend.profile = AsyncMock(return_value={'entity': self.user, 'name': 'Eva', 'kind': 'user'})
        backend.contacts = AsyncMock(return_value=[self.user])
        backend.search_public = AsyncMock(return_value=core.chats)
        backend.global_messages = AsyncMock(return_value=([], False))
        self.styles.prepare(core)
        await self.styles.palettes
        chat = core.visible_chat_rows()[0]
        profile = await core.api_profile(11)
        contact = (await core.api_contacts())[0]
        found = (await core.api_search_global('eva'))['chats'][0]
        expected = {'color': 0, 'icon': str(ICON), 'light': ['#4ca3cf'], 'dark': ['#000123', '#ffffff', '#abcd00'],
                    'profile_color': 42, 'profile_icon': str(ICON + 1),
                    'profile_light': ['#f5a22c', '#65819a'], 'profile_dark': ['#f5a22c', '#65819a']}
        for row in (chat, profile, contact, found):
            self.assertEqual(row['peer_style'], expected)
        self.assertEqual(chat['color'], 0)
        self.assertEqual(profile['banner'], {'pattern': str(ICON + 1), 'colors': expected['profile_dark']})
        self.assertEqual(backend.client.await_count, 2)
        backend.profile.return_value.update(color=None, profile_color=None)
        self.assertNotIn('peer_style', await core.api_profile(11))

    async def test_palettes_are_shared_with_settings_and_published_without_user_data(self):
        core = self.core
        core.connection = 'offline'
        self.styles.prepare(core)
        self.assertIsNone(self.styles.palettes)
        core.connection = 'online'
        for _ in range(10):
            self.styles.prepare(core)
        self.assertEqual(core.visible_chat_rows()[0]['peer_style']['icon'], str(ICON))
        await self.styles.palettes
        self.assertEqual(await color_options(self.backend), [])  # hidden from picker, still visible on the author
        self.styles.prepare(core)
        self.assertEqual(self.backend.client.await_count, 2)
        kind, data = core.emit.call_args.args
        self.assertEqual(kind, 'peer_palettes')
        self.assertEqual(data['styles'], [{'color': 0, 'light': ['#4ca3cf'], 'dark': ['#000123', '#ffffff', '#abcd00']}])
        self.assertEqual(data['profiles'][0].keys(), {'profile_color', 'profile_light', 'profile_dark'})

    def test_icon_only_and_collectible_with_its_own_palette(self):
        self.user.color = types.PeerColor(background_emoji_id=ICON)
        self.user.profile_color = types.PeerColorCollectible(51, 52, ICON + 1, 0x3BBAA8, [0x002211],
                                                            dark_accent_color=0xEEEEEE, dark_colors=[0x114400])
        style = self.core.visible_chat_rows()[0]['peer_style']
        self.assertEqual(style, {'icon': str(ICON), 'profile_icon': str(ICON + 1),
                                 'profile_light': ['#3bbaa8', '#002211'], 'profile_dark': ['#eeeeee', '#114400']})

    def test_collectible_is_scoped_to_its_sender_and_icon(self):
        self.user.color = types.PeerColorCollectible(51, 52, ICON, 0xFF40A7, [0x002211])
        self.core.visible_chat_rows()
        post = Message(10, 'Eva', 'Text', '', sender_id=11, reply_icon_id=ICON)
        self.assertEqual(self.core.message_json(post)['peer_style']['light'], ['#ff40a7', '#002211'])
        post.sender_id = 12
        self.assertEqual(self.core.message_json(post)['peer_style'], {'icon': str(ICON)})
        post.sender_id, post.reply_icon_id = 11, ICON + 1
        self.assertEqual(self.core.message_json(post)['peer_style'], {'icon': str(ICON + 1)})

    def test_reply_uses_the_original_sender_but_link_uses_the_current_sender(self):
        original = Message(10, 'Eva', 'Original', '', sender_color=17, reply_icon_id=ICON)
        reply = Message(11, 'Tom', 'Answer', '', reply_to_id=10, sender_color=0, reply_icon_id=ICON + 1,
                        webpage=NS(url='https://example.org'))
        _, row = self.styles.rows(self.core, 11, [original, reply])
        self.assertEqual(row['reply_style'], {'color': 17, 'icon': str(ICON)})
        self.assertEqual(row['reply_sender'], 'Eva')
        self.assertEqual(row['peer_style'], {'color': 0, 'icon': str(ICON + 1)})
        self.assertEqual(row['webpage']['url'], 'https://example.org')
        self.assertFalse(self.styles.jobs)
        self.backend.reply_contexts.assert_not_called()

    async def test_missing_originals_are_batched_and_only_headers_are_returned(self):
        core = self.core
        page = [Message(i + 100, 'Tom', '', '', reply_to_id=i) for i in [1, 2, 3]]
        self.backend.reply_contexts.return_value = {
            1: Message(1, 'Eva', 'Never transmitted', '', sender_color=16, reply_icon_id=ICON),
            2: Message(2, 'Anna', '', '', protected=True),
            3: Message(3, 'Alex', '', '', ttl_period=20),
        }
        for _ in range(3):
            self.styles.rows(core, 11, page)
        await self.styles.jobs[11]
        self.backend.reply_contexts.assert_awaited_once_with(11, {1, 2, 3})
        core.emit.assert_called_once_with('reply_styles', {'peer': 11, 'replies': [
            {'id': 1, 'reply_sender': 'Eva', 'reply_style': {'color': 16, 'icon': str(ICON)}}]})
        cached = self.styles.rows(core, 11, page)
        self.assertEqual(cached[0]['reply_sender'], 'Eva')
        self.assertNotIn('reply_sender', cached[1])
        self.assertFalse(self.styles.jobs)
        self.styles.delete(11, [1])
        self.assertNotIn((11, 1), self.styles.headers)

    async def test_closed_locked_offline_and_changed_account_discard_results(self):
        core = self.core
        page = [Message(900 + i, 'Tom', '', '', reply_to_id=i) for i in range(1, 151)]
        self.styles.rows(core, 12, page)
        core.locked = True
        self.styles.rows(core, 11, page)
        core.locked = False
        core.connection = 'offline'
        self.styles.rows(core, 11, page)
        self.assertFalse(self.styles.jobs)
        core.connection = 'online'
        async def change_account(peer, ids):
            self.assertEqual(len(ids), 80)
            core.accounts.current = 'two'
            return {150: Message(150, 'Eva', '', '', sender_color=1)}
        self.backend.reply_contexts.side_effect = change_account
        self.styles.rows(core, 11, page)
        await self.styles.jobs[11]
        self.assertEqual(core.accounts.current, 'two')
        self.assertFalse(self.styles.headers)
        core.emit.assert_not_called()
