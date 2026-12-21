"""Offline behavior with real Telegram TL data. No user chats, tokens or payments."""
from datetime import datetime, timezone
from types import SimpleNamespace as NS
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock
from telethon import functions as f, types as t
from tg_ascii.cloud_compose import adaptive, quote_parts
from tg_ascii.cloud_panel import panel

class CloudComposer(IsolatedAsyncioTestCase):
    def setUp(self):
        self.client=AsyncMock()
        self.client._self_id=17
        self.client.get_input_entity.side_effect=lambda peer:t.InputPeerUser(peer,1)
        self.client.get_me.return_value=t.User(17,premium=False)
        self.backend=NS(client=self.client)

    async def open(self,page,peer=17,**args):
        return await panel(self.backend,page,peer,args=args)

    async def apply(self,action,peer=17,**fields):
        return await self.open(action['page'],peer,**{**action['args'],**fields})

    def test_status(self):
        for pack,flag,expected in [(5,False,False),(5,True,True),(773947703670341676,False,True),(2964141614563343,False,True)]:
            doc=NS(attributes=[t.DocumentAttributeCustomEmoji('x',t.InputStickerSetID(pack,2),text_color=flag)])
            self.assertEqual(adaptive(doc),expected)

    def test_utf16(self):
        raw=NS(message='x😄x😄',entities=[t.MessageEntityBold(1,5),t.MessageEntityCustomEmoji(4,2,7)])
        q=quote_parts(raw,'x😄',3)
        self.assertEqual([(x.offset,x.length) for x in q['quote_entities']],[(0,3),(1,2)])
        self.assertEqual(raw.entities[0].offset,1)
        for offset in (None,1,7):
            with self.assertRaises(ValueError): quote_parts(raw,'x😄',offset)

    async def test_checked_quote(self):
        raw=t.Message(32,t.PeerUser(17),message='hola 😄 mundo',entities=[t.MessageEntityBold(8,5)])
        self.client.get_messages.return_value=raw
        ui=await self.open('compose',mode='quote',message_id=32,quote='mundo',quote_offset=8)
        review=await self.apply(ui['submit'],fragment='mundo',text='reply')
        self.client.assert_not_awaited()
        submit=review['buttons'][0]
        self.assertTrue((await self.apply(submit))['sent'])
        request=self.client.await_args.args[0]
        self.assertTrue(bytes(request))
        self.assertEqual(request.reply_to.quote_offset,8)
        with self.assertRaises(ValueError): await self.apply(submit)
        self.assertEqual(self.client.await_count,1)

    async def test_changed_original_never_sends(self):
        raw=t.Message(1,t.PeerUser(17),message='abc')
        self.client.get_messages.return_value=raw
        ui=await self.open('compose',mode='quote',message_id=1)
        preview=await self.apply(ui['submit'],fragment='a',text='test')
        raw.message='changed'
        with self.assertRaises(PermissionError):await self.apply(preview['buttons'][0])
        self.client.assert_not_awaited()

    async def test_link_options(self):
        url='https://example.invalid/path'
        msg='https://example.org/ '+url
        ui=await self.open('compose',text=msg,mode='preview')
        self.assertEqual(len(ui['fields'][1]['options']),3)
        self.client.return_value=NS(media=None)
        review=await self.apply(ui['submit'],text=msg,url=url,size='large',above=True)
        self.assertIsInstance(self.client.await_args.args[0],f.messages.GetWebPagePreviewRequest)
        await self.apply(review['buttons'][0])
        request=self.client.await_args.args[0]
        self.assertTrue(request.invert_media and request.media.force_large_media)
        self.assertEqual(request.media.url,url)
        self.assertTrue(bytes(request))
        with self.assertRaises(ValueError):await self.apply(ui['submit'],text=msg,url='https://unrelated.invalid/')

    async def test_effects_only_when_available(self):
        self.client.return_value=t.messages.AvailableEffects(22,[t.AvailableEffect(1,'✨',4),t.AvailableEffect(2,'🎉',8,premium_required=True)],[])
        ui=await self.open('compose',18,mode='effects')
        self.assertEqual(len(ui['fields'][1]['options']),1)
        review=await self.apply(ui['submit'],18,text='ok',effect='1')
        await self.apply(review['buttons'][0],18)
        request=self.client.await_args.args[0]
        self.assertTrue(bytes(request))
        self.assertEqual(request.effect,1)
        self.assertIsNone(request.allow_paid_stars)

    async def test_saved_gif_requires_animated_document(self):
        doc=t.Document(9223372036854775806,2,b'file',datetime.now(timezone.utc),'video/mp4',900,1,[t.DocumentAttributeAnimated()])
        self.client.return_value=NS(gifs=[])
        async def run(action,args):
            return await panel(self.backend,action,17,args=args,documents={doc.id:doc})
        ui=await run('gif',{'document_id':str(doc.id)})
        submit=ui['buttons'][0]
        self.assertTrue((await run(submit['page'],submit['args']))['gif_saved'])
        self.assertTrue(bytes(self.client.await_args.args[0]))
        doc.attributes.clear()
        with self.assertRaises(PermissionError):await run('gif',{'document_id':str(doc.id)})

    async def test_bot_does_not_query_on_open(self):
        await self.open('compose',mode='bot',text='@samplebot cats')
        self.client.assert_not_awaited()
        self.client.get_entity.assert_not_awaited()

    async def test_ttl_is_scoped(self):
        self.client.return_value=NS(period=0)
        ui=await self.open('ttl',0)
        with self.assertRaises(ValueError):await self.apply(ui['submit'],0,period=23)
        await self.apply(ui['submit'],0,period='86400')
        self.assertTrue(bytes(self.client.await_args.args[0]))
        self.assertIsInstance(self.client.await_args.args[0],f.messages.SetDefaultHistoryTTLRequest)

    async def test_private_request_never_unprotects_locally(self):
        full=t.UserFull(19,t.PeerSettings(),t.PeerNotifySettings(),0,noforwards_peer_enabled=True)
        self.client.side_effect=lambda r:(NS(full_user=full,users=[t.User(19)]) if isinstance(r,f.users.GetFullUserRequest)
                 else NS(messages=[]) if isinstance(r,f.messages.GetHistoryRequest) else True)
        ui=await self.open('protect',19)
        saved=await self.apply(ui['buttons'][0],19)
        self.assertTrue(saved['protected'] and saved['requested'])
        self.assertTrue(bytes(self.client.await_args.args[0]))

    async def test_watch_never_exposes_management(self):
        for page in ('compose','story_editor','ttl','moderation','protect','forum_toggle','tag_save'):
            with self.assertRaises(PermissionError):await self.open(page,18,compact=True)
        self.client.assert_not_awaited()
