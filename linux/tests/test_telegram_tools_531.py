"""Use actual layer 237 constructors without sessions, subscriptions or payments."""
from datetime import datetime, timezone
from types import SimpleNamespace as NS
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock
from telethon import functions as f, types as t
from tg_ascii import send_as, mentions
from tg_ascii.cloud_panel import panel

CHANNEL=-1000000000009


class Tools(IsolatedAsyncioTestCase):
    def setUp(self):
        self.client=AsyncMock()
        self.client._self_id=17
        from tg_ascii.account_profile import AccountProfile
        self.backend=NS(client=self.client,account_profile=AccountProfile(self.client))
        self.backend.account_profile.remember(t.User(17,premium=True))
        self.client.get_input_entity.return_value=t.InputPeerChannel(9,53)
        self.client.get_entity.return_value=t.User(5,first_name='Test',access_hash=3)

    def call(self,page,args=None,peer=0,topic=None,**kwargs):
        return panel(self.backend,page,peer,topic,args,**kwargs)

    def requests(self):
        return [r.args[0] for r in self.client.await_args_list]

    async def test_general_calendar_returns_each_messages_own_topic(self):
        stamp=datetime(2026,1,7,12,tzinfo=timezone.utc)
        entity=t.Channel(9,'Forum',t.ChatPhotoEmpty(),stamp,megagroup=True,forum=True)
        items=[t.Message(105,t.PeerChannel(9),date=stamp,reply_to=t.MessageReplyHeader(
            forum_topic=True,reply_to_msg_id=89,reply_to_top_id=7)),
            t.Message(81,t.PeerChannel(9),date=stamp)]
        self.client.return_value=NS(messages=items,users=[],chats=[entity])
        for forum,scope in [(True,None),(False,None),(True,7)]:
            entity.forum=forum
            day=await self.call('day',{'date':stamp.astimezone().date().isoformat()},CHANNEL,scope)
            actual=[]
            for row in day['rows']:
                opened=await self.call('open_media',row['action']['args'],CHANNEL,scope)
                actual.append((opened['open']['id'],opened['open']['topic_id']))
            self.assertEqual(actual,[(105,7)] if scope else [(105,7),(81,1 if forum else None)])
        self.assertEqual(len(self.requests()),3)

    async def test_statistics_shortcut_follows_the_cached_profile_without_network(self):
        from tg_ascii.capability_cache import remember
        entity=t.Channel(9,'Group',t.ChatPhotoEmpty(),None,creator=True,megagroup=True)
        for enabled,dc,shown in [(False,None,False),(True,None,False),(True,2,True),(False,2,False)]:
            remember(self.backend,entity,NS(can_view_stats=enabled,stats_dc=dc))
            menu=await self.call('tools',peer=CHANNEL)
            self.assertEqual(any(r['action']['page']=='stats' for r in menu['rows']),shown)
        self.client.assert_not_awaited()

    async def test_fixing_an_invalid_business_form_allows_just_one_write(self):
        for page,save,params in [('quick_create','quick_save',dict(body='Hello',name='demo')),
                                 ('link','link_save',dict(message='Hello'))]:
            form=await self.call(page)
            args=form['submit']['args']
            with self.assertRaises(ValueError):
                await self.call(save,args)
            self.client.return_value=NS(link='https://example.invalid/')
            self.assertTrue((await self.call(save,dict(args,**params)))['done'])
            with self.assertRaises(ValueError):
                await self.call(save,dict(args,**params))
        self.assertEqual(len(self.requests()),2)

    async def test_posts_follow_verified_subscription_without_querying_or_spending(self):
        async def visible():
            return any(row['action']['page']=='posts' for row in (await self.call('home'))['rows'])
        for premium in (True, False, True, False):
            self.backend.account_profile.remember(t.User(17,premium=premium))
            self.assertEqual(await visible(),premium)
            if not premium:
                for page in ('posts','post_results','post_paid'):
                    with self.assertRaises(PermissionError):
                        await self.call(page,{'query':'example'})
        self.backend.account_profile.remember(t.User(17,premium=True))
        self.client._self_id=22
        self.assertFalse(await visible())
        self.client._self_id=17
        self.backend.account_profile.invalidate()
        self.assertFalse(await visible())
        self.client.assert_not_awaited()

    async def test_change_during_quota_check_cannot_start_search(self):
        async def check(request):
            self.backend.account_profile.remember(t.User(17,premium=False))
            return t.SearchPostsFlood(5,3,7)
        self.client.side_effect=check
        with self.assertRaises(PermissionError):
            await self.call('post_results',dict(query='demo'))
        self.assertEqual(len(self.requests()),1)
        self.assertIsInstance(self.requests()[0],f.channels.CheckSearchPostsFloodRequest)

    async def test_no_search_on_entry_or_automatic_spend(self):
        data=await self.call('posts')
        self.assertEqual(data['submit']['page'],'post_results')
        self.client.assert_not_awaited()
        empty=t.SearchPostsFlood(5,0,9)
        self.client.side_effect=[empty,t.SearchPostsFlood(5,0,10)]
        page=await self.call('post_results',dict(query='demo'))
        choice=page['buttons'][0]
        self.assertIn('9',choice['confirm'])
        changed=await self.call('post_paid',choice['args'])
        self.assertIn('10',changed['buttons'][0]['confirm'])
        with self.assertRaises(ValueError):
            await self.call('post_paid',choice['args'])
        self.assertTrue(all(isinstance(x,f.channels.CheckSearchPostsFloodRequest) for x in self.requests()))

    async def test_posts_charged_once_or_free(self):
        for free in (True,False):
            self.client.reset_mock()
            flood=t.SearchPostsFlood(5,0,7,query_is_free=free)
            data=NS(messages=[],chats=[],users=[])
            self.client.side_effect=[flood,data] if free else [flood,flood,data]
            out=await self.call('post_results',dict(query='testing',allow_paid_stars=100))
            if not free:
                action=out['buttons'][0]
                out=await self.call(action['page'],action['args'])
            self.assertEqual(out['rows'],[])
            req=self.requests()[-1]
            self.assertIsInstance(req,f.channels.SearchPostsRequest)
            self.assertEqual(req.allow_paid_stars,None if free else 7)
            self.assertTrue(bytes(req))

    async def test_restricted_results_do_not_expose_preview(self):
        channel=t.Channel(9,'Sample',t.ChatPhotoEmpty(),datetime.now(timezone.utc),username='sample',access_hash=57)
        row=t.Message(8,t.PeerChannel(9),message='hidden')
        result=NS(messages=[row],chats=[channel],users=[])
        self.client.side_effect=[t.SearchPostsFlood(5,3,7),result,t.SearchPostsFlood(5,3,7),result]
        hidden=await self.call('post_results',{'query':'demo'},restricted=lambda *a:True)
        self.assertEqual(hidden['rows'],[])
        data=await self.call('post_results',{'query':'demo'})
        token=data['rows'][0]['action']['args']
        self.assertNotIn('access_hash',str(data))
        with self.assertRaises(ValueError):
            await panel(NS(client=self.client),'open_post',args=token)
        dest=await self.call('open_post',token)
        self.assertEqual(dest['open']['peer'],CHANNEL)
        self.assertEqual(dest['open']['name'],'Sample')

    async def test_result_pages_are_free_after_last_slot(self):
        channel=t.Channel(9,'Sample',t.ChatPhotoEmpty(),datetime.now(timezone.utc),username='sample',access_hash=57)
        item=t.Message(8,t.PeerChannel(9),message='example')
        first=NS(messages=[item],chats=[channel],users=[],next_rate=80,search_flood=t.SearchPostsFlood(5,0,9))
        self.client.side_effect=[t.SearchPostsFlood(5,1,9),first,NS(messages=[],chats=[],users=[])]
        data=await self.call('post_results',dict(query='demo'))
        await self.call('post_results',data['more']['args'])
        requests=self.requests()
        self.assertEqual(len(requests),3)
        self.assertIsNone(requests[-1].allow_paid_stars)
        self.assertEqual((requests[-1].offset_rate,requests[-1].offset_id),(80,8))
        self.assertTrue(bytes(requests[-1]))

    async def test_web_auth_is_opaque_and_scoped(self):
        auth=t.WebAuthorization(87654321,5,'example.invalid','Browser','Device',datetime.now(),datetime.now(),'','')
        self.client.side_effect=[t.account.WebAuthorizations([auth],[]),True]
        data=await self.call('websites')
        self.assertNotIn('87654321',str(data))
        revoke=data['rows'][0]['action']
        self.assertIn('example.invalid',revoke['confirm'])
        with self.assertRaises(ValueError):
            await self.call('revoke_site',revoke['args'],5)
        await self.call('revoke_site',revoke['args'])
        self.assertEqual(self.requests()[-1].hash,auth.hash)
        with self.assertRaises(ValueError):
            await self.call('revoke_site',revoke['args'])

    async def test_story_and_regular_block_are_distinct(self):
        for flag in (True,False):
            self.client.get_input_entity.return_value=t.InputPeerUser(5,3)
            result=await self.call('block',dict(query='testname',stories=flag))
            self.client.return_value=True
            await self.call('confirm_block',result['buttons'][0]['args'])
            self.assertIs(self.requests()[-1].my_stories_from,flag)
            self.assertTrue(bytes(self.requests()[-1]))

    async def test_recent_calendar_and_topic(self):
        stamp=datetime(2025,9,20,12,tzinfo=timezone.utc)
        message=t.Message(19,t.PeerChannel(9),date=stamp,reply_to=t.MessageReplyHeader(forum_topic=True,reply_to_msg_id=7))
        period=t.SearchResultsCalendarPeriod(stamp,15,20,4)
        self.client.return_value=t.messages.SearchResultsCalendar(4,stamp,15,[period],[message],[],[])
        data=await self.call('calendar',{'month':'2025-09'},CHANNEL)
        self.assertEqual(data['rows'][0]['detail'],'4')
        self.assertTrue(bytes(self.requests()[-1]))
        matching=await self.call('calendar',{'month':'2025-09'},CHANNEL,7)
        self.assertEqual(matching['rows'][0]['day'],20)
        self.assertEqual(self.requests()[-1].top_msg_id,7)
        self.assertTrue(bytes(self.requests()[-1]))
        self.assertEqual((await self.call('calendar',{'month':'2025-09'},CHANNEL,6))['rows'],[])

    async def test_mentions_realign_and_voice_is_not_read(self):
        raw=t.Message(10,t.PeerChannel(9),mentioned=True,media_unread=True)
        raw.media=NS(document=NS(attributes=[NS(voice=True)]))
        self.client.side_effect=[NS(messages=[],count=2),NS(messages=[raw],count=2)]
        result=await mentions.action(self.backend,CHANNEL,count=30)
        self.assertTrue(result['needs_playback'])
        self.assertEqual([x.add_offset for x in self.requests()],[29,1])
        self.assertTrue(all(isinstance(x,f.messages.GetUnreadMentionsRequest) and bytes(x) for x in self.requests()))

    async def test_sender_fails_closed_and_resets_context(self):
        person=t.User(17,access_hash=8,first_name='Account')
        options=t.channels.SendAsPeers([t.SendAsPeer(t.PeerUser(17))],[],[person])
        self.client.side_effect=[options,NS(full_chat=NS(default_send_as=None)),options,options,t.channels.SendAsPeers([],[],[])]
        data=await self.call('identity',{},CHANNEL)
        args=data['rows'][0]['action']['args']
        await self.call('identity',args,CHANNEL)
        self.assertEqual(send_as.selection(self.backend,CHANNEL)[0],17)
        called=[]
        async def submit():
            called.append(1)
            return f.messages.SendMessageRequest(t.InputPeerChannel(9,53),'test')
        ids=[]
        req=await send_as.deliver(self.backend,CHANNEL,17,submit(),ids)
        self.assertEqual(req.send_as.user_id,17)
        self.assertEqual(ids,[req.random_id])
        self.assertTrue(bytes(req))
        from tg_ascii import outbox, pending_actions
        with self.assertRaises(PermissionError) as failure:
            await send_as.deliver(self.backend,CHANNEL,17,submit(),ids)
        self.assertFalse(outbox.transient(failure.exception))
        self.assertFalse(pending_actions.transport_failure(failure.exception))
        self.assertEqual(called,[1])
        self.assertIsNone((await submit()).send_as)

    async def test_business_rule_requires_confirmation(self):
        reply=t.QuickReply(6,'away',5,1)
        data=t.messages.QuickReplies([reply],[t.Message(5,t.PeerUser(17),message='Example')],[],[])
        self.client.side_effect=[NS(full_user=NS()),data,data,data,data,True]
        form=await self.call('away')
        params=dict(form['submit']['args'],on=True,shortcut='6',mode='custom',start='2027-01-03 04:00',
                    end='2027-01-04 04:00',contacts=True,offline=True)
        preview=await self.call('business_rule',params)
        self.assertEqual(len(self.requests()),4)
        choice=preview['buttons'][0]
        self.assertTrue(choice['confirm'])
        await self.call('business_rule',choice['args'])
        req=self.requests()[-1]
        self.assertTrue(req.message.offline_only)
        self.assertTrue(req.message.recipients.contacts)
        self.assertTrue(bytes(req))

    async def test_create_shortcut_without_sending_in_chat(self):
        self.client.return_value=True
        form=await self.call('quick_create')
        await self.call('quick_save',dict(form['submit']['args'],name='hello',body='**Welcome**'))
        req=self.requests()[-1]
        self.assertIsInstance(req.peer,t.InputPeerSelf)
        self.assertEqual(req.quick_reply_shortcut.shortcut,'hello')
        self.assertEqual(req.message,'Welcome')
        self.assertTrue(bytes(req))

    async def test_no_watch_escape_or_cross_account_mutation(self):
        for page in ['post_paid','block','links','quick_order','album_delete','requests']:
            with self.assertRaises(PermissionError):
                await self.call(page,{'compact':True},5)
        calls=[]
        def changed():
            calls.append(0)
            if len(calls)>2:raise PermissionError('account')
        self.client.return_value=NS(authorizations=[],users=[])
        with self.assertRaises(PermissionError):
            await self.call('websites',validate=changed)

    async def test_cancel_during_get_send_as_prevents_forward(self):
        from tempfile import TemporaryDirectory
        from tg_ascii.pending_actions import PendingActions
        from unittest.mock import Mock
        sent=[]
        class Backend:
            async def forward_message(self,peer,ident,destination):
                sent.append(destination)
        backend=Backend()
        backend.client=self.client
        with TemporaryDirectory() as root:
            service=NS(root=root,backend=backend,client=NS(is_connected=Mock(return_value=True)),recovery=NS(state='online'))
            queue=PendingActions(service,'a')
            record=queue.add('forward_message',[5,8,CHANNEL],{},sender_id=17)
            async def revoked(request):
                queue.cancel(record.key)
                return t.channels.SendAsPeers([t.SendAsPeer(t.PeerUser(17))],[],[t.User(17,access_hash=3)])
            self.client.side_effect=revoked
            await queue.flush()
            self.assertFalse(sent)
            self.assertFalse(queue.records)

    async def test_revoked_author_waits_through_restart_until_explicit_retry(self):
        from tempfile import TemporaryDirectory
        from tg_ascii.pending_actions import PendingActions
        sent=[]
        class Backend:
            async def forward_message(self,peer,ident,destination):
                sent.append(destination)
        backend=Backend()
        backend.client=self.client
        options=t.channels.SendAsPeers([t.SendAsPeer(t.PeerUser(17))],[],[t.User(17,access_hash=3,first_name='Test')])
        self.client.side_effect=[t.channels.SendAsPeers([],[],[]),options,NS(full_chat=NS(default_send_as=None)),options,options]
        with TemporaryDirectory() as root:
            service=NS(root=root,backend=backend,client=NS(is_connected=lambda:True),recovery=NS(state='online'))
            queue=PendingActions(service,'a')
            record=queue.add('forward_message',[5,8,CHANNEL],{},sender_id=17)
            await queue.flush()
            self.assertEqual(record.error,'sender')
            backend.pending_actions=queue=PendingActions(service,'a')
            await queue.flush()
            self.assertEqual(queue.records[0].random_ids,record.random_ids)
            self.assertEqual(self.client.await_count,1)
            self.assertFalse(sent)
            view=await panel(backend,'identity',CHANNEL)
            retry=view['rows'][-1]['actions'][0]
            self.assertTrue(retry['confirm'])
            await panel(backend,'identity',CHANNEL,args=retry['args'])
            self.assertEqual(sent,[CHANNEL])
            self.assertFalse(queue.records)

    async def test_rule_cannot_activate_changed_second_message(self):
        reply=t.QuickReply(6,'away',5,2)
        first=t.Message(5,t.PeerUser(17),message='One')
        records=[first,t.Message(6,t.PeerUser(17),message='Two')]
        data=t.messages.QuickReplies([reply],records,[],[])
        changed=NS(messages=[first,t.Message(6,t.PeerUser(17),message='Edited')])
        self.client.side_effect=[NS(full_user=NS()),data,data,data,changed]
        form=await self.call('greeting')
        args=dict(form['submit']['args'],on=True,shortcut='6',days='7',contacts=True)
        page=await self.call('business_rule',args)
        self.assertEqual([x['detail'] for x in page['rows'][:2]],['One','Two'])
        with self.assertRaises(ValueError):
            await self.call('business_rule',page['buttons'][0]['args'])
        self.assertFalse(any(isinstance(r,f.account.UpdateBusinessGreetingMessageRequest) for r in self.requests()))
