"""Call links and removal with synthetic, account-bound phone service messages."""
import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace as Record
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, Mock

from telethon import functions, types
from tg_ascii_mobile.core import Core
from tg_ascii_mobile.presentation import ALIGNMENTS, validated


class CallActions(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.core = core = Core(Path(folder.name), 'iOS')
        core.loop.close()
        core.loop = asyncio.get_running_loop()
        self.client = AsyncMock()
        self.backend = Record(client=self.client)
        core.accounts = Record(current='one', entries=[], services={'one': Record(backend=self.backend)})
        core.on_change = Mock()
        core.feature = lambda name: name in ('calls', 'call_history')

    def test_alignment_and_appearance(self):
        for key in (*ALIGNMENTS, 'story_alignment'):
            for value in ('left', 'center', 'right'):
                self.assertEqual(validated({key:value})[key], value)
            for value in (None, '', ['right'], False, 'top'):
                self.assertEqual(validated({key:value})[key], 'center' if key == 'story_alignment' else 'auto')
        self.assertEqual(validated({'missed_call_color':'#002244'})['missed_call_color'].lower(), '#002244')

    async def test_cannot_manage_an_unrelated_conference_in_the_updates(self):
        call = types.GroupCall(123, 456, 0, 10, 1, conference=True, invite_link='https://t.me/call/other')
        self.client.return_value = Record(updates=[types.UpdateGroupCall(call)])
        with self.assertRaises(ValueError):
            await self.core.api_call_link('one', 'create')

    async def test_link_join_and_revoke(self):
        call = types.GroupCall(123, 456, 0, 10, 1, conference=True, creator=True, invite_link='https://t.me/call/synthetic')
        self.client.return_value = Record(updates=[types.UpdateGroupCall(call)])
        action = self.core.api_call_link
        data = await action('one', 'create')
        token = data['token']
        self.assertNotIn('access_hash', data)
        self.assertEqual(data['link'], call.invite_link)
        self.assertTrue(data['matrix'][3])
        self.assertFalse(self.client.await_args.args[0].join)
        manager = Record(start=AsyncMock(return_value={'state':'active','token':'one'}), conference=True, can_manage=True)
        self.core.enable_group_call_manager = AsyncMock(return_value=manager)
        self.core.group_call_manager = manager
        with self.assertRaises(ValueError):
            await action('one', 'join', 'wrong')
        self.core.accounts.current = 'two'
        self.core.accounts.services['two'] = self.core.accounts.services['one']
        with self.assertRaises(ValueError):
            await action('two', 'revoke', token)
        manager.start.assert_not_awaited()
        self.core.accounts.current = 'one'
        self.assertTrue((await action('one','join',token))['conference'])
        manager.start.assert_awaited_once_with('me', conference=True, link_call=types.InputGroupCall(123,456))
        await action('one','revoke',token)
        self.assertIsInstance(self.client.await_args.args[0],functions.phone.DiscardGroupCallRequest)
        with self.assertRaises(ValueError):
            await action('one','revoke',token)
        self.assertEqual(self.client.await_count, 2)

    async def test_deny_unrelated_messages(self):
        remove = self.core.api_call_history_delete
        message = Record(id=10, peer_id=types.PeerUser(7), action=types.MessageActionPhoneCall(13))
        self.client.get_messages.return_value = [message]
        for params in [dict(peer=7, ids=[]), dict(peer=7, ids=[True]), dict(peer=7, ids=[10],clear=True),
                       dict(peer=7, ids=[10, 11]), dict(peer=8, ids=[10]), dict(clear='yes')]:
            with self.assertRaises(ValueError):
                await remove('one', **params)
        message.action = None
        with self.assertRaises(ValueError):
            await remove('one',peer=7,ids=[10])
        self.client.delete_messages.assert_not_awaited()
        message.action = types.MessageActionPhoneCall(14)
        await remove('one',peer=7,ids=[10,10],everyone=False)
        self.client.delete_messages.assert_awaited_once_with(7, [10], revoke=False)
        self.core.on_change.assert_called_once_with('one', 'delete', (7,(10,)))

    async def test_paginated_clear(self):
        self.client.side_effect = [Record(messages=[4,5],offset=2), Record(messages=[2,3],offset=0)]
        await self.core.api_call_history_delete('one', clear=True, everyone=True)
        self.assertEqual(self.client.await_count, 2)
        for args in self.client.await_args_list:
            self.assertIsInstance(args.args[0], functions.messages.DeletePhoneCallHistoryRequest)
            self.assertTrue(args.args[0].revoke)
        self.assertEqual(self.core.on_change.call_count, 2)

    async def test_stop_if_no_progress(self):
        self.client.return_value = Record(messages=[6],offset=1)
        with self.assertRaises(RuntimeError):
            await self.core.api_call_history_delete('one', clear=True)
        self.assertEqual(self.client.await_count, 2)
