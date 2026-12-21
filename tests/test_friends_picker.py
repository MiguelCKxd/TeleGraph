from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock
from telethon import functions as f, types as t
from tg_ascii.cloud_panel import panel


class Friends(IsolatedAsyncioTestCase):
    def setUp(self):
        self.client = AsyncMock()
        self.client._self_id = 1
        self.backend = SimpleNamespace(client=self.client)
        self.ids = [*range(1, 150), 2**53 + 1]
        self.data = t.contacts.Contacts([t.Contact(i, True) for i in self.ids], len(self.ids),
            [t.User(i, first_name='A', close_friend=i in (2, 5), deleted=i == 3, bot=i == 4) for i in self.ids])
        self.client.return_value = self.data

    def request(self, args=None):
        return panel(self.backend, 'friends_set' if args else 'friends', args=args,
                     restricted=lambda raw, entity, uid: uid == 5)

    async def open(self):
        data = await self.request()
        self.assertEqual(len(data['fields']), len(self.ids)-4)
        self.assertEqual(data['fields'][0]['key'], '2')
        self.assertNotIn('confirm', data['submit'])
        return data['submit']['args']

    async def test_complete_replacement_protects_hidden_and_retains_large_ids(self):
        a = await self.open()
        a['selected'] = [str(2**53+1)]
        self.assertTrue((await self.request(a))['done'])
        op = self.client.await_args.args[0]
        self.assertIsInstance(op, f.contacts.EditCloseFriendsRequest)
        self.assertEqual(op.id, [5, 2**53+1])
        with self.assertRaises(ValueError):
            await self.request(a)

    async def test_deselect_all_after_retry(self):
        a = dict(await self.open(), selected=[])
        self.client.side_effect = [self.data, ConnectionError(), self.data, True]
        with self.assertRaises(ConnectionError):
            await self.request(a)
        await self.request(a)
        self.assertEqual(self.client.await_args.args[0].id, [5])

    async def test_invalid_stale_and_unchanged_do_not_write(self):
        a = await self.open()
        for bad in (None, '', ['3'], ['5'], [2], [True], ['2','2'], ['02'], [{}]):
            with self.assertRaises(ValueError):
                await self.request(dict(a, selected=bad))
        await self.request(dict(a, selected=['2']))
        a = await self.open()
        self.data.users[6].close_friend = True
        with self.assertRaises(ValueError):
            await self.request(dict(a, selected=[]))
        self.data.users.pop()
        with self.assertRaises(ValueError):
            await self.request(dict(a, selected=[]))
        self.assertTrue(all(isinstance(call.args[0], f.contacts.GetContactsRequest)
                            for call in self.client.await_args_list))
