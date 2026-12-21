"""Integration with serializable layer-237 types, with no network or user sessions."""
import asyncio
import base64
from datetime import datetime, timezone, date, timedelta
from types import SimpleNamespace as NS
import unittest
from unittest.mock import AsyncMock, Mock

from telethon import functions as f, types as t
from tg_ascii import account_tools as tools
from tg_ascii.backend import TelegramBackend
from tg_ascii.unread_poll_votes import action


class Cloud(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.client = AsyncMock()
        self.client.add_event_handler = Mock()
        self.backend = TelegramBackend(self.client)
        self.client.get_input_entity.return_value = t.InputPeerChannel(9, 123)
        self.client.return_value = True
        self.peer = -1000000000009
        self.now = datetime.now(timezone.utc)
        self.backend.on_change = Mock()

    def last(self, cls):
        request = self.client.call_args.args[0]
        self.assertIsInstance(request, cls)
        self.assertTrue(bytes(request))
        return request

    async def test_reply_topic_and_clear(self):
        for topic, reply, anchor, top in [(4, None, 4, None), (6, 8, 8, 6), (1, 8, 8, None)]:
            await self.backend.save_draft(self.peer, '😀hi', [(1,3,'bold','')], [(0,1,123,'😀')], reply, topic_id=topic)
            req = self.last(f.messages.SaveDraftRequest)
            self.assertEqual((req.reply_to.reply_to_msg_id,req.reply_to.top_msg_id), (anchor,top))
            self.assertEqual([e.length for e in req.entities], [2,2])
            await self.backend.save_draft(self.peer, '', topic_id=topic)
            self.assertEqual(self.last(f.messages.SaveDraftRequest).reply_to.reply_to_msg_id, topic)
        self.client.send_message.assert_not_awaited()

    async def test_isolated_snapshot_protection_and_updates(self):
        def event(topic, draft):
            return t.UpdateDraftMessage(t.PeerChannel(9), draft, top_msg_id=topic)
        plain = t.DraftMessage('A', self.now, reply_to=t.InputReplyToMessage(4))
        quoted = t.DraftMessage('B', self.now, reply_to=t.InputReplyToMessage(44, top_msg_id=5, quote_text='q'))
        self.client.return_value = NS(updates=[event(4, plain),event(5,quoted),event(None,plain)])
        page = await self.backend.fetch_drafts()
        self.assertEqual(page[self.peer]['reply'], 4)
        self.assertIsNone(page[self.peer,4]['reply'])
        self.assertTrue(page[self.peer,5]['unsupported'])
        with self.assertRaises(ValueError):
            await self.backend.save_draft(self.peer,'',topic_id=5)
        self.backend.draft_event(event(4,t.DraftMessageEmpty(self.now)))
        name, (peer,topic,data) = self.backend.on_change.call_args.args
        self.assertEqual((name,peer,topic,data['text']),('topic_draft',self.peer,4,''))
        self.assertIn((self.peer,5), self.backend._protected_drafts)

    async def test_search_filter_cursor(self):
        self.client.return_value = NS(users=[],chats=[],messages=[],next_rate=None)
        await self.backend.global_messages('',None,'photos','channels',100,200,True)
        req=self.last(f.messages.SearchGlobalRequest)
        self.assertIsInstance(req.filter,t.InputMessagesFilterPhotos)
        self.assertEqual((req.folder_id,req.broadcasts_only,req.max_date.timestamp()),(1,True,200))
        cursor=(7,t.InputPeerChannel(9,120),18)
        token=tools.encode_cursor(self.backend,cursor,('account','photos'))
        self.assertEqual(await tools.decode_cursor(self.backend,token,('account','photos')),cursor)
        with self.assertRaises(ValueError):
            await tools.decode_cursor(self.backend,token,('account','gifs'))
        with self.assertRaises(ValueError):
            await self.backend.global_messages('a',min_date=200,max_date=100)
        self.client.assert_awaited_once()

    async def test_search_navigates_uncached_forum_general_and_named_topic(self):
        forum = t.Channel(9, 'Forum', t.ChatPhotoEmpty(), self.now, megagroup=True, forum=True)
        other = t.Channel(10, 'Group', t.ChatPhotoEmpty(), self.now, megagroup=True)
        rows = [t.Message(7, t.PeerChannel(9), self.now, message='General'),
                t.Message(8, t.PeerChannel(9), self.now, message='Topic',
                          reply_to=t.MessageReplyHeader(forum_topic=True, reply_to_msg_id=6)),
                t.Message(9, t.PeerChannel(10), self.now, message='Regular group')]
        self.client.return_value = NS(users=[], chats=[forum, other], messages=rows, next_rate=None)
        found, _ = await self.backend.global_messages('search')
        self.assertEqual([msg.topic_id for _, _, msg in found], [1, 6, None])

    async def test_birthdays_privacy_and_coalescing(self):
        days=[date.today()+timedelta(days=i) for i in [1,0,-1,3]]
        self.client.return_value=t.contacts.ContactBirthdays(
            [t.ContactBirthday(i+10,t.Birthday(day.day,day.month)) for i,day in enumerate(days)],
            [t.User(i+10, first_name=str(i)) for i in range(5)])
        a,b=await asyncio.gather(tools.birthdays(self.backend),tools.birthdays(self.backend))
        self.assertEqual(a,b)
        self.assertEqual([r['when'] for r in a],[0,1,-1])
        self.assertTrue(all(r['year'] is None for r in a))
        self.client.assert_awaited_once()

    async def test_polls_do_not_read_on_navigation(self):
        msg=t.Message(id=7,peer_id=t.PeerChannel(9))
        self.client.side_effect=[NS(messages=[msg],count=1), NS(messages=[]), NS(messages=[msg],count=1),
                                 NS(offset=1),NS(offset=0)]
        for _ in range(2):
            self.assertEqual(await action(self.backend,self.peer,'next',topic_id=9,count=20),{'id':7,'count':20,'last': True})
            self.assertEqual(self.last(f.messages.GetUnreadPollVotesRequest).top_msg_id,9)
        self.assertTrue(all(isinstance(call.args[0], f.messages.GetUnreadPollVotesRequest) for call in self.client.await_args_list))
        self.assertEqual((await action(self.backend,self.peer,'all',topic_id=9))['count'],0)
        self.assertEqual(self.last(f.messages.ReadPollVotesRequest).top_msg_id,9)
        with self.assertRaises(ValueError):
            await action(self.backend,self.peer,'seen',[43],topic_id=9)

    async def test_poll_prompt_only_on_final_message(self):
        def message(ident):
            return t.Message(id=ident, peer_id=t.PeerChannel(9))
        self.client.side_effect = [NS(messages=[message(40),message(18)]), NS(messages=[message(18)])]
        self.assertFalse((await action(self.backend,self.peer,count=10))['last'])
        self.assertTrue((await action(self.backend,self.peer,count=10))['last'])
        req = self.last(f.messages.GetUnreadPollVotesRequest)
        self.assertEqual((req.offset_id,req.limit), (40,2))

    async def test_old_watch_poll_uses_one_request_without_marking_read(self):
        message = t.Message(12, t.PeerChannel(9), self.now, message='Poll',
                            reply_to=t.MessageReplyHeader(forum_topic=True, reply_to_msg_id=7))
        self.client.return_value = NS(messages=[t.Message(14, t.PeerChannel(42)), message])
        response = await action(self.backend, self.peer, topic_id=7, include_message=True)
        self.assertEqual((response['id'], response['message'].id, response['message'].topic_id), (12, 12, 7))
        self.last(f.messages.GetUnreadPollVotesRequest)
        self.client.assert_awaited_once()
        with self.assertRaises(ValueError):
            await action(self.backend, self.peer, topic_id=3, include_message=True)

    def test_weekly_boundaries(self):
        for initial, expected in [([[9700,10140],[60,180]],[[9700,10260]]), ([[9700,10140],[30,1800]],[[0,1800],[9700,10080]]),
                                  ([[1,80],[4,100],[0,1]],[[0,100]]), ([[0,10080]],[[0,10080]])]:
            self.assertEqual(tools.intervals(initial),expected)
        for bad in ([[0,0]],[[-1,1]],[[0,11521]],[[True,200]]):
            with self.assertRaises(ValueError):
                tools.intervals(bad)

    async def test_business_optional_clears_and_permissions(self):
        self.backend.premium_enabled=AsyncMock(return_value=False)
        with self.assertRaises(PermissionError):
            await tools.business_location(self.backend,'A')
        with self.assertRaises(ValueError):
            await tools.business_location(self.backend,'A',float('nan'),1)
        self.client.assert_not_awaited()
        self.backend.premium_enabled.return_value=True
        await tools.business_location(self.backend,'A',0,0)
        self.assertEqual(self.last(f.account.UpdateBusinessLocationRequest).geo_point.lat,0)
        await tools.business_location(self.backend,'')
        self.assertIsNone(self.last(f.account.UpdateBusinessLocationRequest).geo_point)
        self.client.side_effect=[NS(timezones=[t.Timezone('UTC','UTC',0)]),True,True]
        await tools.business_hours(self.backend,'UTC',[[0,1440]])
        self.assertEqual(self.last(f.account.UpdateBusinessWorkHoursRequest).business_work_hours.weekly_open[0].end_minute,1440)
        await tools.business_hours(self.backend,'',[])
        self.assertIsNone(self.last(f.account.UpdateBusinessWorkHoursRequest).business_work_hours)

    async def test_ringtone_bounded_and_scoped(self):
        doc=t.Document(2**60,100,b'ref',self.now,'audio/ogg',18,1,[t.DocumentAttributeAudio(3,title='Chime')])
        self.backend.app_config=AsyncMock(return_value=None)
        self.client.return_value=t.account.SavedRingtones(1,[doc])
        library=await tools.tone_library(self.backend)
        tone=library['items'][0]['id']
        self.assertEqual(tone, 'ringtone:'+str(2**60))
        self.client.download_media.return_value=b'demo'
        for _ in range(2):
            preview=await tools.tone_preview(self.backend,tone)
            self.assertEqual(base64.b64decode(preview['base64']),b'demo')
        self.client.download_media.assert_awaited_once()
        with self.assertRaises(ValueError):
            await tools.tone_change(self.backend,'remove','ringtone:7')
        with self.assertRaises(ValueError):
            await tools.tone_change(self.backend,'upload',filename='a.ogg',data='a'*500000)
        self.client.upload_file.assert_not_awaited()
        self.client.return_value=True
        await tools.tone_settings(self.backend,'users',tone)
        self.assertEqual(self.last(f.account.UpdateNotifySettingsRequest).settings.sound.id,doc.id)
        await tools.tone_change(self.backend,'remove',tone)
        self.assertTrue(self.last(f.account.SaveRingtoneRequest).unsave)

    async def test_topic_from_page_cannot_replace_live_edit(self):
        draft=t.DraftMessage('A',self.now,reply_to=t.InputReplyToMessage(11))
        item=t.ForumTopic(11,self.now,t.PeerChannel(9),'Topic',1,21,0,0,0,0,0,0,t.PeerUser(1),t.PeerNotifySettings(),draft=draft)
        self.backend.topic_drafts(self.peer,[item],{})
        self.backend.topic_drafts(self.peer,[item],{})
        self.backend.on_change.assert_called_once()
        self.assertEqual(self.backend.on_change.call_args.args[1][2]['text'],'A')

    async def test_ringtone_rechecks_exact_source_before_save(self):
        self.backend.app_config = AsyncMock(return_value=None)
        self.client.return_value = t.account.SavedRingtones(1, [])
        msg = NS(media=NS(), noforwards=False)
        self.backend.checked_message = AsyncMock(return_value=msg)
        allowed = Mock(return_value=False)
        with self.assertRaises(PermissionError):
            await tools.tone_change(self.backend, 'save', peer=self.peer, message_id=7, allow_message=allowed)
        allowed.assert_called_once_with(msg)
        self.client.assert_awaited_once()
        self.last(f.account.GetSavedRingtonesRequest)
        await tools.tone_items(self.backend)
        self.client.assert_awaited_once()

    async def test_server_upload_and_save_message(self):
        self.backend.app_config=AsyncMock(return_value=None)
        self.client.upload_file.return_value=t.InputFile(4,1,'ring.ogg','')
        self.client.side_effect=[t.account.SavedRingtones(1,[]),True,t.account.SavedRingtones(2,[]),True]
        await tools.tone_change(self.backend,'upload',filename='ring.ogg',data='YWJj')
        self.assertEqual(self.last(f.account.UploadRingtoneRequest).mime_type,'audio/ogg')
        doc=t.Document(777,100,b'ref',self.now,'audio/ogg',18,1,[t.DocumentAttributeAudio(3,title='Chime')])
        self.backend.checked_message=AsyncMock(return_value=NS(document=doc,media=NS(),noforwards=False))
        await tools.tone_change(self.backend,'save',peer=self.peer,message_id=7)
        req=self.last(f.account.SaveRingtoneRequest)
        self.assertEqual((req.id.id,req.unsave),(777,False))
