import base64
import datetime as dt
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, Mock

from telethon import functions, types
from tg_ascii_mobile.core import Core

NOW = dt.datetime(2026, 12, 6, 12, tzinfo=dt.timezone.utc)


def item(ident, photo=True, **extra):
    media = types.MessageMediaPhoto() if photo else types.MessageMediaDocument()
    return types.StoryItem(ident, NOW, NOW + dt.timedelta(hours=24), media, **extra)


class MobileStoryTests(IsolatedAsyncioTestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.core = Core(self.root, 'iOS')
        self.core.loop.close()
        self.client = AsyncMock()
        self.client.get_peer_id.return_value = 99
        self.client.get_input_entity.side_effect = lambda peer: types.InputPeerUser(int(peer), 0)
        self.backend = SimpleNamespace(client=self.client, publish_story=AsyncMock(), download_media=AsyncMock())
        self.core.accounts = SimpleNamespace(current='qa', services={'qa': SimpleNamespace(backend=self.backend)})
        self.core.feature = Mock(return_value=True)
        self.core.text = str

    def sent(self, kind):
        return [call.args[0] for call in self.client.await_args_list if call.args and isinstance(call.args[0], kind)]

    async def test_feed_is_grouped_by_account_with_new_first_and_own_on_top(self):
        users = [types.User(14, first_name='Ana'), types.User(15, first_name='Bea'), types.User(99, first_name='Yo')]
        self.client.return_value = types.stories.AllStories(
            3, 'state', [types.PeerStories(types.PeerUser(15), [item(1)], max_read_id=1),
                         types.PeerStories(types.PeerUser(14), [item(2, caption='Hola', sent_reaction=types.ReactionEmoji('❤️')),
                                                                item(3, photo=False)], max_read_id=2),
                         types.PeerStories(types.PeerUser(99), [item(4, views=types.StoryViews(5, reactions_count=2))])],
            [], users, types.StoriesStealthMode())
        groups = await self.core.call('stories', {'account': 'qa'})
        self.assertEqual([(g['peer'], g['own'], g['unread']) for g in groups], [(99, True, True), (14, False, True), (15, False, False)])
        ana = groups[1]
        self.assertEqual((ana['name'], ana['kind'], ana['read_max']), ('Ana', 'user', 2))
        self.assertEqual([(s['id'], s['kind'], s['reaction']) for s in ana['stories']], [(2, 'photo', '❤️'), (3, 'video', None)])
        self.assertEqual(groups[0]['stories'][0]['views'], 5)
        request = self.sent(functions.stories.GetAllStoriesRequest)[0]
        self.assertIsNone(request.hidden)
        await self.core.call('stories', {'account': 'qa', 'hidden': True})
        self.assertTrue(self.sent(functions.stories.GetAllStoriesRequest)[-1].hidden)

    async def test_listing_a_live_story_does_not_join_or_mark_it_as_seen(self):
        story = item(3)
        story.media = types.MessageMediaVideoStream(types.InputGroupCall(14, 32))
        self.client.return_value = types.stories.AllStories(
            1, 'state', [types.PeerStories(types.PeerUser(14), [story])],
            [], [types.User(14, first_name='Ana')], types.StoriesStealthMode())
        self.core.native_group_call_manager = None
        self.assertEqual(await self.core.api_stories('qa'), [])
        self.core.native_group_call_manager = Mock()
        result = await self.core.api_stories('qa')
        self.assertEqual(result[0]['stories'][0]['kind'], 'live')
        self.core.native_group_call_manager.assert_not_called()
        for request in (functions.phone.JoinGroupCallRequest, functions.stories.ReadStoriesRequest,
                        functions.stories.IncrementStoryViewsRequest):
            self.assertFalse(self.sent(request))

    async def test_reading_counts_only_other_peoples_stories(self):
        self.assertFalse(await self.core.call('story_read', {'account': 'qa', 'peer': 99, 'id': 2}))
        self.assertEqual(self.sent(functions.stories.ReadStoriesRequest), [])
        self.assertTrue(await self.core.call('story_read', {'account': 'qa', 'peer': 14, 'id': 2}))
        self.assertEqual(self.sent(functions.stories.ReadStoriesRequest)[0].max_id, 2)
        self.assertEqual(self.sent(functions.stories.IncrementStoryViewsRequest)[0].id, [2])

    async def test_deleted_story_has_no_file(self):
        self.client.return_value = SimpleNamespace(stories=[types.StoryItemDeleted(2)])
        self.assertIsNone(await self.core.story_file('qa', 14, 2, self.root))
        self.backend.download_media.assert_not_called()

    async def test_reactions_are_sent_and_removed(self):
        self.assertEqual(await self.core.call('story_react', {'account': 'qa', 'peer': 14, 'id': 2, 'emoji': '🔥'}),
                         {'reaction': '🔥'})
        sent = self.sent(functions.stories.SendReactionRequest)[-1]
        self.assertEqual((sent.story_id, sent.reaction), (2, types.ReactionEmoji('🔥')))
        await self.core.call('story_react', {'account': 'qa', 'peer': 14, 'id': 2, 'emoji': None})
        self.assertIsInstance(self.sent(functions.stories.SendReactionRequest)[-1].reaction, types.ReactionEmpty)
        with self.assertRaises(ValueError):
            await self.core.call('story_react', {'account': 'qa', 'peer': 14, 'id': 2, 'emoji': 'x' * 40})

    async def test_reply_quotes_the_story_and_only_goes_to_people(self):
        await self.core.call('story_reply', {'account': 'qa', 'peer': 14, 'id': 2, 'text': ' Qué bonito '})
        message = self.sent(functions.messages.SendMessageRequest)[0]
        self.assertEqual(message.message, 'Qué bonito')
        self.assertEqual(message.reply_to, types.InputReplyToStory(types.InputPeerUser(14, 0), 2))
        self.client.get_input_entity.side_effect = lambda peer: types.InputPeerChannel(5, 0)
        with self.assertRaises(ValueError):
            await self.core.call('story_reply', {'account': 'qa', 'peer': -1005, 'id': 2, 'text': 'hola'})

    async def test_share_sends_the_story_as_media(self):
        await self.core.call('story_share', {'account': 'qa', 'peer': 14, 'id': 2, 'target': 20, 'caption': 'mira'})
        media = self.sent(functions.messages.SendMediaRequest)[0]
        self.assertEqual((media.media, media.message), (types.InputMediaStory(types.InputPeerUser(14, 0), 2), 'mira'))

    async def test_hide_link_pin_delete_and_viewers(self):
        await self.core.call('story_hide', {'account': 'qa', 'peer': 14, 'hidden': True})
        self.assertTrue(self.sent(functions.stories.TogglePeerStoriesHiddenRequest)[0].hidden)
        self.client.return_value = types.ExportedStoryLink('https://t.me/ana/s/2')
        self.assertEqual(await self.core.call('story_link', {'account': 'qa', 'peer': 14, 'id': 2}),
                         {'link': 'https://t.me/ana/s/2'})
        await self.core.call('story_pin', {'account': 'qa', 'id': 4, 'pinned': True})
        self.assertEqual(self.sent(functions.stories.TogglePinnedRequest)[0].id, [4])
        await self.core.call('story_delete', {'account': 'qa', 'id': 4})
        self.assertEqual(self.sent(functions.stories.DeleteStoriesRequest)[0].id, [4])
        self.client.return_value = types.stories.StoryViewsList(
            1, 3, 0, 1, [types.StoryView(14, NOW, reaction=types.ReactionEmoji('👍'))], [], [types.User(14, first_name='Ana')])
        viewers = await self.core.call('story_viewers', {'account': 'qa', 'id': 4})
        self.assertEqual((viewers['views'], viewers['reactions']), (3, 1))
        self.assertEqual([(r['peer'], r['name'], r['reaction']) for r in viewers['rows']], [(14, 'Ana', '👍')])

    async def test_report_walks_telegrams_choices(self):
        self.client.return_value = types.ReportResultChooseOption('¿Por qué?', [types.MessageReportOption('Spam', b'\x01')])
        first = await self.core.call('story_report', {'account': 'qa', 'peer': 14, 'id': 2})
        self.assertEqual(first['status'], 'choose')
        token = first['options'][0]['option']
        self.client.return_value = types.ReportResultAddComment(b'\x02', optional=True)
        second = await self.core.call('story_report', {'account': 'qa', 'peer': 14, 'id': 2, 'option': token})
        self.assertEqual(self.sent(functions.stories.ReportRequest)[-1].option, b'\x01')
        self.assertEqual((second['status'], second['optional']), ('comment', True))
        self.client.return_value = types.ReportResultReported()
        done = await self.core.call('story_report', {'account': 'qa', 'peer': 14, 'id': 2,
                                                     'option': second['option'], 'message': 'nota'})
        self.assertEqual(done, {'status': 'done'})
        self.assertEqual(base64.urlsafe_b64decode(second['option']), b'\x02')

    async def test_selected_audience_is_forwarded_and_success_removes_staged_file(self):
        path = self.core.staging_path('sample.jpg')
        path.write_bytes(b'fixture')
        params = dict(account='qa', key=path.name, caption='hello', audience='close')
        self.assertTrue(await self.core.call('publish_story', params))
        self.assertIsInstance(self.client.await_args.args[0], functions.stories.CanSendStoryRequest)
        self.backend.publish_story.assert_awaited_once_with(path.resolve(), 'hello', 'close')
        self.assertFalse(path.exists())

    async def test_privacy_or_permissions_failure_never_uploads(self):
        path = self.core.staging_path('photo.jpg')
        path.write_bytes(b'fixture')
        params = dict(account='qa', key=path.name)
        with self.assertRaises(ValueError):
            await self.core.call('publish_story', dict(params, audience='typo'))
        with self.assertRaises(PermissionError):
            await self.core.call('publish_story', dict(params, account='other'))
        self.client.side_effect = RuntimeError('posting limit')
        with self.assertRaisesRegex(RuntimeError, 'posting limit'):
            await self.core.call('publish_story', params)
        self.assertTrue(path.exists())
        self.backend.publish_story.assert_not_called()

    async def test_switch_during_own_identity_lookup_does_not_mark_story_seen(self):
        async def changed(*args):
            self.core.accounts.current = 'other'
            return 99
        self.client.get_peer_id.side_effect = changed
        with self.assertRaises(PermissionError):
            await self.core.api_story_read('qa', 14, 2)
        self.assertEqual(self.sent(functions.stories.ReadStoriesRequest), [])

    async def test_actions_refuse_another_account(self):
        for method, params in [('story_react', dict(peer=14, id=2, emoji='❤️')), ('story_reply', dict(peer=14, id=2, text='a')),
                               ('story_hide', dict(peer=14)), ('story_delete', dict(id=2)), ('story_viewers', dict(id=2))]:
            with self.subTest(method=method), self.assertRaises(PermissionError):
                await self.core.call(method, dict(params, account='other'))
        self.client.assert_not_awaited()
