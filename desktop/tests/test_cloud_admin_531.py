"""Synthetic client only. Exercise concrete TL wire objects and scoped capabilities."""
from datetime import datetime, timezone
import json
from types import SimpleNamespace as NS
import unittest
from unittest.mock import AsyncMock

from telethon import functions as f, types as t, errors
from tg_ascii.cloud_panel import Context, panel
from tg_ascii.cloud_admin import admin


PEER = -1000000038220
DATE = datetime(2026, 12, 21, 12, tzinfo=timezone.utc)
PERSON = t.User(18, access_hash=3776376321344, first_name='Visitor')
CHANNEL = t.InputPeerChannel(38220, 3434248888)


def graph(**values):
    return t.StatsGraph(t.DataJSON(json.dumps({
        'types': {'x': 'x', 'y': 'line'}, 'names': {'y': 'Friends'},
        'columns': [['x', 1700000000000, 1700086400000], ['y', 0, 50]],
    })), **values)


class Client:
    _self_id = 4

    def __init__(self):
        self.peer = CHANNEL
        self.entity = t.Channel(38220, 'Room', t.ChatPhotoEmpty(), None, megagroup=True,
                                admin_rights=t.ChatAdminRights(invite_users=True))
        self.info = NS(id=38220, can_view_stats=True, stats_dc=4, requests_pending=2)
        self.session = NS(dc_id=1)
        self._borrow_exported_sender = AsyncMock(return_value='sender')
        self._return_exported_sender = AsyncMock()
        self._call = AsyncMock()
        self.calls = []
        self.pending = []

    async def get_input_entity(self, value):
        if value == '@moderator':
            return t.InputPeerUser(55, 45777)
        return self.peer

    async def __call__(self, request):
        self.calls.append(request)
        if isinstance(request, (f.channels.GetFullChannelRequest, f.messages.GetFullChatRequest)):
            return NS(full_chat=self.info, chats=[self.entity], users=[])
        result = self.pending.pop(0)
        if isinstance(result, Exception):
            raise result
        return result


class AdminTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.client = Client()
        self.backend = NS(client=self.client)

    async def open(self, page, args=None, **options):
        result = await panel(self.backend, page, PEER, args=args, **options)
        serialized = json.dumps(result, allow_nan=False)
        self.assertNotIn(str(PERSON.access_hash), serialized)
        self.assertNotIn('private-token', serialized)
        return result

    async def click(self, action):
        return await self.open(action['page'], action['args'])

    def request(self, count=1):
        data = t.messages.ChatInviteImporters(count, [t.ChatInviteImporter(
            PERSON.id, DATE, requested=True, about='Hello')], [PERSON])
        self.client.pending.append(data)

    async def test_admin_requires_rights_on_each_action(self):
        self.assertEqual([x['action']['page'] for x in (await self.open('admin'))['rows']], ['requests', 'log'])
        self.request()
        join = (await self.open('requests'))['rows'][0]['actions'][0]
        self.assertTrue(join['confirm'])
        self.assertTrue(join['refresh'])
        self.client.entity.admin_rights.invite_users = False
        with self.assertRaises(PermissionError):
            await self.click(join)
        self.assertEqual([x['action']['page'] for x in (await self.open('admin'))['rows']], ['log'])
        self.client.entity.admin_rights = None
        with self.assertRaises(PermissionError):
            await self.open('admin')
        self.assertFalse(any(isinstance(r, f.messages.HideChatJoinRequestRequest) for r in self.client.calls))

    async def test_basic_group_requests_only(self):
        self.client.peer = t.InputPeerChat(38220)
        self.client.entity = t.Chat(38220, 'Room', t.ChatPhotoEmpty(), 7, DATE, 1, creator=True)
        request = lambda page: panel(self.backend, page, -38220)
        self.assertEqual([x['action']['page'] for x in (await request('admin'))['rows']], ['requests'])
        self.assertIsInstance(self.client.calls[0], f.messages.GetFullChatRequest)
        with self.assertRaises(PermissionError):
            await request('log')
        with self.assertRaises(PermissionError):
            await request('stats')

    async def test_search_cursor_and_scoped_resolution(self):
        with self.assertRaises(ValueError):
            await self.open('requests', dict(query='Test', link='https://t.me/+test'))
        self.request(2)
        first = await self.open('requests', dict(query='Vi'))
        self.assertEqual(self.client.calls[-1].q, 'Vi')
        self.assertIsNone(self.client.calls[-1].link)
        self.assertTrue(self.client.calls[-1].requested)
        self.assertIsInstance(self.client.calls[-1].offset_user, t.InputUserEmpty)
        self.request(2)
        more = await self.click(first['more'])
        self.assertNotIn('more', more)
        self.assertEqual((self.client.calls[-1].offset_user.user_id, self.client.calls[-1].offset_date), (18, DATE))
        self.assertEqual(self.client.calls[-1].q, 'Vi')
        join = first['rows'][0]['actions'][0]
        with self.assertRaises(ValueError):
            await panel(NS(client=self.client), join['page'], PEER, args=join['args'])
        self.client.pending.append(True)
        self.assertTrue((await self.click(join))['done'])
        self.assertIsInstance(self.client.calls[-1], f.messages.HideChatJoinRequestRequest)
        self.assertTrue(self.client.calls[-1].approved)
        self.assertEqual(self.client.calls[-1].user_id.user_id, 18)
        with self.assertRaises(ValueError):
            await self.click(join)
        with self.assertRaises(ValueError):
            await self.click(first['rows'][0]['actions'][1])

    async def test_restricted_requester_hidden_but_pagination_still_works(self):
        self.request(2)
        first = await self.open('requests', restricted=lambda msg, who, key: key == PERSON.id)
        self.assertEqual(first['rows'], [])
        self.assertEqual(first['more']['page'], 'requests')

    async def test_reject_already_handled_refreshes(self):
        self.request()
        result = await self.open('requests', dict(link='https://t.me/+test'))
        self.assertEqual(self.client.calls[-1].link, 'https://t.me/+test')
        reject = result['rows'][0]['actions'][1]
        self.assertTrue(reject['danger'] and reject['confirm'] and reject['refresh'])
        self.client.pending.append(errors.HideRequesterMissingError(request=None))
        self.assertTrue((await self.click(reject))['done'])
        self.assertFalse(self.client.calls[-1].approved)

    async def test_log_query_mask_64_bit_cursor_and_contents(self):
        event = t.ChannelAdminLogEvent(2**60+17, DATE, PERSON.id,
                                      t.ChannelAdminLogEventActionChangeTitle('Old title', 'New title'))
        self.client.pending.extend([t.channels.AdminLogResults([event], [], [PERSON]),
                                    t.channels.AdminLogResults([], [], [])])
        c = Context(self.backend, PEER, None, dict(query='title', filter='info settings', admin='moderator'), None, None)
        c.size = 1
        data = await admin(c, 'log')
        detail = data['rows'][0]['detail']
        self.assertIn('Old title', detail)
        self.assertIn('New title', detail)
        self.assertIn('Visitor', data['rows'][0]['title'])
        self.assertNotIn(str(event.id), json.dumps(data))
        await self.click(data['more'])
        r = self.client.calls[-1]
        self.assertIsInstance(r, f.channels.GetAdminLogRequest)
        self.assertTrue(r.events_filter.settings and r.events_filter.info)
        self.assertEqual((r.max_id, r.q, r.admins[0].user_id), (event.id, 'title', 55))

    async def test_stats_dc_permissions_and_failure_cleanup(self):
        self.client.info.can_view_stats = False
        with self.assertRaises(PermissionError):
            await self.open('stats')
        self.client._borrow_exported_sender.assert_not_awaited()
        self.client.info.can_view_stats = True
        self.client._call.side_effect = TimeoutError()
        with self.assertRaises(TimeoutError):
            await self.open('stats')
        self.client._borrow_exported_sender.assert_awaited_once_with(4)
        self.client._return_exported_sender.assert_awaited_once_with('sender')
        self.assertIsInstance(self.client._call.await_args.args[1], f.stats.GetMegagroupStatsRequest)

    def test_profile_only_advertises_stats_with_dc_and_permission(self):
        from tg_ascii.profile_details import profile_fields
        self.assertTrue(profile_fields(self.client.entity, self.client.info)['can_view_stats'])
        self.assertFalse(profile_fields(PERSON, self.client.info)['can_view_stats'])
        self.client.info.stats_dc = None
        self.assertFalse(profile_fields(self.client.entity, self.client.info)['can_view_stats'])
        self.client.info.stats_dc = 2
        self.client.info.can_view_stats = False
        self.assertFalse(profile_fields(self.client.entity, self.client.info)['can_view_stats'])

    async def test_account_changed_during_borrow_skips_request_and_returns_sender(self):
        def validate():
            if self.client._borrow_exported_sender.await_count:
                raise ValueError('Changed')
        with self.assertRaisesRegex(ValueError, 'Changed'):
            await self.open('stats', validate=validate)
        self.client._return_exported_sender.assert_awaited_once_with('sender')
        self.client._call.assert_not_awaited()

    async def test_on_demand_charts_and_zoom(self):
        self.client.entity.megagroup = False
        self.client.info.stats_dc = self.client.session.dc_id
        self.client.pending.extend([
            NS(period=t.StatsDateRangeDays(DATE, DATE), followers=t.StatsAbsValueAndPrev(182, 170),
               enabled_notifications=t.StatsPercentValue(3, 5), growth_graph=t.StatsGraphAsync('private-token'),
               views_graph=t.StatsGraphError('one chart failed')),
            graph(zoom_token='private-token2'), graph()
        ])
        result = await self.open('stats')
        self.assertIn('2026', result['info'])
        self.assertIn('182', result['rows'][0]['detail'])
        self.assertEqual(result['rows'][1]['value'], .6)
        self.assertIsInstance(self.client.calls[-1], f.stats.GetBroadcastStatsRequest)
        self.client._borrow_exported_sender.assert_not_awaited()
        chart = await self.click(result['rows'][2]['action'])
        self.assertIsInstance(self.client.calls[-1], f.stats.LoadAsyncGraphRequest)
        self.assertIsNone(self.client.calls[-1].x)
        self.assertIn('Friends', chart['info'])
        self.assertEqual([point['value'] for point in chart['rows']], [0., 1.])
        await self.click(chart['rows'][0]['action'])
        self.assertEqual(self.client.calls[-1].x, 1700000000000)

    async def test_malformed_graph_isolated_and_post_permissions_revalidated(self):
        self.client._call.return_value = NS(
            views_graph=t.StatsGraph(t.DataJSON('{"columns": [42]}')),
            recent_posts_interactions=[t.PostInteractionCountersMessage(123, 80, 5, 6),
                                       t.PostInteractionCountersStory(22, 68, 0, 3)])
        result = await self.open('stats')
        error = await self.click(result['rows'][0]['action'])
        self.assertTrue(error['info'] and not error['rows'])
        self.client._call.return_value = t.stats.MessageStats(graph(), graph())
        await self.click(result['rows'][1]['action'])
        request = self.client._call.await_args.args[1]
        self.assertIsInstance(request, f.stats.GetMessageStatsRequest)
        self.assertEqual(request.msg_id, 123)
        await self.click(result['rows'][2]['action'])
        self.assertIsInstance(self.client._call.await_args.args[1], f.stats.GetStoryStatsRequest)
        self.client.info.can_view_stats = False
        with self.assertRaises(PermissionError):
            await self.click(result['rows'][2]['action'])
        self.assertEqual(self.client._call.await_count, 3)

    async def test_graph_pagination_has_no_extra_stats_call(self):
        self.client._call.return_value = NS(members_graph=graph(), top_admins=[t.StatsGroupTopAdmin(18, 8, 3, 1)],
                                            users=[PERSON])
        result = await self.open('stats')
        self.assertIn('Visitor', result['rows'][1]['title'])
        c = Context(self.backend, PEER, None, result['rows'][0]['action']['args'], None, None)
        c.size = 1
        first = await admin(c, 'graph')
        last = await self.click(first['more'])
        self.assertEqual([first['rows'][0]['value'], last['rows'][0]['value']], [0., 1.])
        self.assertNotIn('more', last)
        self.assertEqual(self.client._call.await_count, 1)
