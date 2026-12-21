"""Cross-client state, local visibility and durable outbox regression cases."""
from types import SimpleNamespace as NS
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, Mock
from telethon import functions as f, types as t
from tg_ascii import send_as
from tg_ascii.outbox import Pending, Outbox
from tg_ascii_mobile.core import Core


class MobileTools(IsolatedAsyncioTestCase):
    def setUp(self):
        c=self.core=object.__new__(Core)
        self.client=AsyncMock()
        self.client._self_id=17
        self.client.get_input_entity.return_value=t.InputPeerUser(5,3)
        self.backend=NS(client=self.client)
        c.accounts=NS(current='a',services={'a':NS(backend=self.backend)})
        c.locked=c.preview=c.in_background=False
        c.window_peers=set()
        c.floating_peers=set()
        c.window_discussions={}
        c.open_discussion=None
        c.discussion_messages={}
        c.chats=[]
        c.open_peer=5
        c.histories={5:[NS(id=6,unseen_mention=True),NS(id=4,unseen_mention=False)]}
        c.dialog_badges()[5]=(2,7)
        c.emit=Mock()
        c.restriction=Mock(return_value=None)

    async def test_no_read_for_invisible_ids_voice_or_play_hidden(self):
        c=self.core
        c.histories[5].append(NS(id=8,unseen_mention=True,chat_extras={'media_unread':True}))
        result=await c.api_mentions('a',5,'seen',[1,4,8,6,6])
        self.assertEqual(self.client.await_args.args[0].id,[6])
        self.assertEqual(result['count'],1)
        self.assertEqual(c.dialog_badges()[5],(1,7))
        await c.api_mentions('a',5,'seen',[6,8])
        self.assertEqual(self.client.await_count,1)
        c.restriction.return_value='hidden'
        with self.assertRaises(PermissionError):
            await c.api_mentions('a',5,'all')
        self.assertEqual(self.client.await_count,1)

    async def test_refresh_or_notification_during_ack(self):
        c=self.core
        async def submit(request):
            self.assertIsInstance(request,f.messages.ReadMentionsRequest)
            c.dialog_badges()[5]=(3,9)
            return NS(offset=0)
        self.client.side_effect=submit
        self.assertEqual((await c.api_mentions('a',5,'all'))['count'],1)
        self.assertEqual(c.dialog_badges()[5],(1,9))

    async def test_switch_while_awaiting_and_preview(self):
        c=self.core
        c.preview=True
        with self.assertRaises(ValueError):await c.api_mentions('a',5,'all')
        c.preview=False
        async def closed(request):
            c.open_peer=8
            return NS(offset=0)
        self.client.side_effect=closed
        with self.assertRaises(ValueError):await c.api_mentions('a',5,'all')
        self.assertEqual(c.dialog_badges()[5],(2,7))

    async def test_mentions_in_floating_window(self):
        c=self.core
        c.open_peer=7
        c.floating_peers.add(5)
        self.client.return_value=NS(offset=0)
        await c.api_mentions('a',5,'all',window_peer=5)
        c.floating_peers.clear()
        with self.assertRaises(ValueError):await c.api_mentions('a',5,'all',window_peer=5)
        self.assertEqual(c.dialog_badges()[5],(0,7))

    async def test_privacy_panel_respects_account_and_lock(self):
        c=self.core
        self.assertEqual(len((await c.api_telegram_panel('a','privacy'))['rows']),3)
        with self.assertRaises(ValueError):await c.api_telegram_panel('b','websites')
        c.locked=True
        with self.assertRaises(ValueError):await c.api_telegram_panel('a','websites')
        self.client.assert_not_awaited()

    async def test_scope_and_server_read_pending_topic(self):
        c=self.core
        peer=-1000000000009
        self.client.get_input_entity.return_value=t.InputPeerChannel(9,43)
        self.client.return_value=NS(offset=0)
        c.forum_peers={('a',peer):True}
        c.open_discussion=('a',peer,13)
        c.dialog_badges()[peer]=(8,7)
        self.backend._topic_mentions={(peer,13):2,(peer,15):6}
        changes={}
        self.backend._forum_reads={1:(peer,changes)}
        await c.api_mentions('a',peer,'all',topic_id=13)
        self.assertEqual(changes,{(13,'mentions'):0})
        self.assertEqual(self.backend._topic_mentions[(peer,15)],6)
        self.assertEqual(c.dialog_badges()[peer],(6,7))
        self.assertEqual(self.client.await_args.args[0].top_msg_id,13)

    async def test_queue_keeps_snapshot_and_consumes_only_after_success(self):
        queue=object.__new__(Outbox)
        queue.app=NS(service=self.core.accounts)
        queue.items=[]
        queue.changed=Mock()
        queue.kick=Mock()
        queue.save=Mock(side_effect=OSError('full'))
        send_as.choose(self.backend,-1000000000009,17,'Selected',once=True)
        item=Pending('a',-1000000000009,text='hello')
        with self.assertRaises(OSError):queue.add(item)
        self.assertEqual(send_as.selection(self.backend,item.peer),(17,'Selected'))
        self.assertEqual(queue.items,[])
        queue.save=Mock()
        queue.add(item)
        self.assertEqual(send_as.selection(self.backend,item.peer),(None,''))
        self.assertEqual((item.sender_id,item.sender_name),(17,'Selected'))
