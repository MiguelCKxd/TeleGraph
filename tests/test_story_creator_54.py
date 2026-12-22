"""Use Telegram's TL types and a local transport. Never post or use a media device."""
import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace as Record
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, Mock

from telethon import functions as f, types as t
from tg_ascii import story_publishing as publishing
from tg_ascii_mobile.core import Core


class StoryCreator(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.core = core = Core(Path(temp.name), 'Android')
        core.loop.close()
        core.loop = asyncio.get_running_loop()
        self.requests = []
        self.remaining = 1
        self.client = client = AsyncMock(side_effect=self.reply)
        client.get_peer_id.return_value = 10
        client.add_event_handler = Mock()
        client.remove_event_handler = Mock()
        client.get_input_entity.side_effect = lambda peer: t.InputPeerUser(peer, 100)
        client.upload_file.return_value = t.InputFile(35, 1, 'story.jpg', '')
        self.settings = {}
        self.backend = backend = Record(client=client, premium_enabled=AsyncMock(return_value=False),
                                        app_config=AsyncMock(side_effect=self.config))
        core.accounts = Record(current='qa', entries=[], services={'qa':Record(backend=backend)})
        core.feature = Mock(return_value=True)
        core.text = str
        self.path = core.staging_path('story.jpg')
        self.path.write_bytes(b'local sample')
        self.live = t.GroupCall(27, 44, 1, 10, 1, creator=True)
        self.channel = t.GroupCall(17, 33, 2, 10, 1)
        self.active = False

    async def config(self):
        return Record(config=Record(value=[Record(key=k, value=Record(value=v)) for k,v in self.settings.items()]))

    def reply(self, request):
        self.requests.append(request)
        bytes(request)
        if isinstance(request, f.stories.GetChatsToSendRequest):
            return Record(chats=[])
        if isinstance(request, f.stories.GetAlbumsRequest):
            return Record(albums=[Record(id=3,title='Work')])
        if isinstance(request, f.stories.GetPeerStoriesRequest):
            rows = [Record(media=t.MessageMediaVideoStream(t.InputGroupCall(self.active, 0)))] if self.active else []
            return Record(stories=Record(stories=rows))
        if isinstance(request, f.phone.GetGroupCallRequest):
            return Record(call=self.live)
        if isinstance(request, f.stories.CanSendStoryRequest):
            return t.stories.CanSendStoryCount(self.remaining)
        if isinstance(request, f.stories.StartLiveRequest):
            return Record(updates=[t.UpdateGroupCall(self.channel,peer=t.PeerChannel(90)),
                                   t.UpdateGroupCall(self.live,live_story=True,peer=t.PeerUser(10))])
        if isinstance(request, f.phone.GetGroupCallStreamRtmpUrlRequest):
            return Record(url='rtmps://example.invalid',key='test')
        if isinstance(request, (f.stories.SendStoryRequest, f.phone.DiscardGroupCallRequest,
                                f.phone.ToggleGroupCallSettingsRequest,f.phone.DeleteGroupCallMessagesRequest)):
            return True
        raise AssertionError(type(request).__name__)

    async def test_premium_and_server_quota(self):
        self.settings = {'stories_sent_weekly_limit_default': 6, 'story_caption_length_limit_default': 123}
        options = await self.core.api_story_options('qa')
        self.assertEqual((options['weekly'], options['remaining'], options['caption_limit']), (6, 1, 123))
        self.assertEqual(options['periods'], [86400])
        self.assertEqual(options['albums'][0]['title'], 'Work')
        self.remaining = 0
        with self.assertRaisesRegex(ValueError,'limit reached'):
            await self.core.api_publish_story('qa', self.path.name, options={})
        self.client.upload_file.assert_not_awaited()
        self.assertTrue(self.path.exists())
        self.remaining = 50
        self.backend.premium_enabled.return_value = True
        premium = await self.core.api_story_options('qa')
        self.assertEqual(premium['periods'], list(publishing.PERIODS))
        self.assertEqual(premium['remaining'], 50)
        self.assertTrue(premium['links'])

    async def test_post_selected_caption_interactive_areas(self):
        self.backend.premium_enabled.return_value = True
        coords = dict(x=55, y=12, w=15, h=10)
        areas = [dict(coords, type='link',url='https://example.org'),dict(coords,type='reaction',emoji='🎈'),
                 dict(coords,type='weather',emoji='☀️',temperature=18),dict(coords,type='location',lat=0,lon=-40)]
        await self.core.api_publish_story('qa', self.path.name, '🌐 hello', 'selected',
            dict(areas=areas, period=21600, include=[7,8,7], noforwards=True, albums=[3],
                 entities=[dict(type='bold',offset=3,length=5)]))
        send = self.requests[-1]
        self.assertIsInstance(send, f.stories.SendStoryRequest)
        self.assertEqual(len(send.media_areas), 4)
        self.assertEqual([u.user_id for u in send.privacy_rules[0].users], [7,8])
        self.assertIsInstance(send.privacy_rules[-1], t.InputPrivacyValueDisallowAll)
        self.assertEqual(send.albums,[3])
        self.assertTrue(send.noforwards)
        self.assertFalse(self.path.exists())

    async def test_rejects_unsupported_before_upload(self):
        for options in [dict(period=43200),dict(entities=[dict(type='bold',offset=0,length=1)]),
                        dict(areas=[dict(x=12,y=14,w=32,h=22,type='link',url='https://example.org')]),
                        dict(include=[3],exclude=[3]), dict(noforwards='False'),dict(peer=2)]:
            with self.assertRaises(ValueError):
                await self.core.api_publish_story('qa', self.path.name, 'hi', options=options)
        with self.assertRaises(ValueError):
            await self.core.api_publish_story('qa', self.path.name, audience='selected', options={'include':[]})
        self.client.upload_file.assert_not_awaited()

    async def test_switch_during_upload(self):
        async def change(*args, **kwargs):
            self.core.accounts.current = 'next'
        self.client.upload_file.side_effect = change
        with self.assertRaises(PermissionError):
            await self.core.api_publish_story('qa', self.path.name, options={})
        self.assertFalse(any(isinstance(r, f.stories.SendStoryRequest) for r in self.requests))
        self.assertTrue(self.path.exists())

    async def test_broadcast_with_rtmp_and_wrong_tokens(self):
        action = self.core.api_story_live
        await action('qa','rtmp')
        self.assertFalse(self.requests[-1].revoke)
        self.assertTrue(self.requests[-1].live_story)
        result = await action('qa','start',{'rtmp':True,'audience':'close','stars':2})
        self.assertNotIn('key',result)
        self.assertNotIn('access_hash',result)
        self.assertIsInstance(self.requests[-1].privacy_rules[0], t.InputPrivacyValueAllowCloseFriends)
        token = result['token']
        with self.assertRaises(ValueError):
            await action('qa','start',{'rtmp':True})
        with self.assertRaises(ValueError):
            await action('qa','stop',token='invalid')
        await action('qa','settings',dict(messages_enabled=False),token)
        self.assertEqual(self.requests[-1].call.id,27)
        self.assertEqual(self.requests[-1].send_paid_messages_stars,0)
        self.assertFalse((await action('qa','status',token=token))['messages_enabled'])
        await action('qa','stop',token=token)
        self.assertIsInstance(self.requests[-1],f.phone.DiscardGroupCallRequest)
        self.assertEqual(self.requests[-1].call.id,27)
        self.client.remove_event_handler.assert_called_once()

    async def test_external_control_recovers_after_restart_only_for_exact_live_story(self):
        import json
        from tg_ascii_mobile.story_live import _marker, leave_broadcast
        result = await self.core.api_story_live('qa','start',{'rtmp':True})
        marker = _marker(self.core, 'qa')
        self.assertEqual(json.loads(marker.read_text()), {'user':10,'peer':0,'stream':27})
        self.assertFalse(marker.stat().st_mode & 0o077)
        self.active = 27
        await leave_broadcast(self.core)
        self.core.__dict__.pop('_external_stories', None)
        restored = (await self.core.api_story_options('qa'))['active_rtmp']
        self.assertNotEqual(restored, result['token'])
        await leave_broadcast(self.core)
        self.active = 31
        self.assertNotIn('active_rtmp', await self.core.api_story_options('qa'))
        self.assertFalse(marker.exists())

    async def test_external_controls_after_lock_switch_and_quota_exhaustion(self):
        from tg_ascii_mobile.story_live import leave_broadcast, on_lock
        result = await self.core.api_story_live('qa','start',{'rtmp':True})
        self.active, self.remaining = 27, 0
        on_lock(self.core)
        self.assertEqual((await self.core.api_story_options('qa'))['active_rtmp'], result['token'])
        await leave_broadcast(self.core)
        self.assertFalse(any(isinstance(r, f.phone.DiscardGroupCallRequest) for r in self.requests))
        self.client.get_peer_id.return_value = 15
        self.assertNotIn('active_rtmp', await self.core.api_story_options('qa'))
        self.client.get_peer_id.return_value = 10
        options = await self.core.api_story_options('qa')
        self.assertFalse(options['allowed'])
        self.assertNotEqual(options['active_rtmp'], result['token'])
        await self.core.api_story_live('qa','stop',token=options['active_rtmp'])
        self.assertEqual(self.requests[-1].call.id,27)
        self.assertNotIn('active_rtmp', await self.core.api_story_options('qa'))

    async def test_lock_stops_only_live_capture_or_live_listener(self):
        from tg_ascii_mobile.story_live import on_lock
        manager = Record(snapshot={'state':'active','token':'one'}, view_only=True, live_peer=27,
                         hangup=AsyncMock())
        self.core.group_call_manager = manager
        on_lock(self.core)
        await asyncio.sleep(0)
        manager.hangup.assert_awaited_once_with(token='one')
        manager.live_peer = None
        on_lock(self.core)
        await asyncio.sleep(0)
        self.assertEqual(manager.hangup.await_count, 1)
        stream = self.core._story_live = Record(rtmp=False, ended=False, stop=AsyncMock())
        on_lock(self.core)
        await asyncio.sleep(0)
        stream.stop.assert_awaited_once()
        self.assertIsNone(self.core._story_live)

    async def test_camera_and_failed_join_cleanup(self):
        manager = Record(snapshot={'state':'idle'},_media_access=AsyncMock(), start=AsyncMock(side_effect=RuntimeError('join failed')))
        self.core.enable_group_call_manager = AsyncMock(return_value=manager)
        with self.assertRaisesRegex(RuntimeError,'join failed'):
            await self.core.api_story_live('qa','start',{})
        manager.start.assert_awaited_once_with('me',video=True,live_call=t.InputGroupCall(27,44))
        self.assertIsInstance(self.requests[-1], f.phone.DiscardGroupCallRequest)
        self.assertEqual(self.requests[-1].call.id,27)

    async def test_live_viewer_resolves_story_and_never_uses_capture_or_another_call(self):
        from unittest.mock import patch
        manager = Record(snapshot={'state':'idle'}, start=AsyncMock(return_value={'token':'test','view_only':True}),
                         _media_access=AsyncMock())
        self.core.enable_group_call_manager = AsyncMock(return_value=manager)
        self.core.group_call_json = lambda x:x
        media = t.MessageMediaVideoStream(t.InputGroupCall(40,42))
        with patch('tg_ascii_mobile.story_actions.story_item',new=AsyncMock(return_value=Record(media=media))) as get:
            result = await self.core.api_story_live('qa','watch',dict(peer=2, id=1, video=True, call=17))
            get.assert_awaited_once_with(self.client,2,1)
            manager.start.assert_awaited_once_with(2,video=False,live_call=media.call,view_only=True)
            manager._media_access.assert_not_called()
            self.assertTrue(result['group']['view_only'])
            get.return_value=Record(media=t.MessageMediaDocument())
            with self.assertRaisesRegex(ValueError,'ended'):
                await self.core.api_story_live('qa','watch',dict(peer=2,id=1))
            self.assertEqual(manager.start.await_count,1)

    async def test_active_stream_not_replaced(self):
        self.active = True
        with self.assertRaisesRegex(ValueError,'already active'):
            await self.core.api_story_live('qa','start',dict(rtmp=True))
        self.assertFalse(any(isinstance(r,f.stories.StartLiveRequest) for r in self.requests))
