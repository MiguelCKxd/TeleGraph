"""Both watch modes, the authorized TV snapshot and Siri, with isolated synthetic inputs."""
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace as NS
from unittest import IsolatedAsyncioTestCase, TestCase
from unittest.mock import AsyncMock, Mock, patch

from telethon import functions as f, types as t
from tg_ascii_mobile import watch_cloud
from tg_ascii_mobile.core import Core
from tg_ascii_mobile.siri import identifier, perform
from tg_ascii_mobile.tv import share_chat
from tests.test_companion_forums import NOW, PEER, WATCH, row
from tests.test_watch_cloud_531 import Transport


class Telegram(Transport):
    def __init__(self):
        super().__init__()
        self.friend = t.User(27, first_name='QA', access_hash=27)
        self.quick = t.Message(81, t.PeerUser(14), date=NOW, message='Sample')
        self.rows = [row(100, 7)]
        self.count = 2
        self.listened = False

    async def get_entity(self, peer):
        return self.friend if peer == 27 else await super().get_entity(peer)

    async def get_messages(self, entity, ids):
        return next((raw for raw in self.rows if raw.id == ids), None)

    async def __call__(self, request):
        self.after()
        self.requests.append(request)
        if isinstance(request, f.messages.GetUnreadMentionsRequest):
            return NS(messages=self.rows[:1], chats=[self.group], users=[], count=self.count)
        if isinstance(request, f.messages.ReadMentionsRequest):
            return NS(offset=0)
        if isinstance(request, f.channels.ReadMessageContentsRequest):
            self.listened = True
            return True
        if isinstance(request, f.messages.SearchRequest):
            return NS(messages=self.rows, users=[], chats=[self.group])
        if isinstance(request, f.channels.GetSendAsRequest):
            return NS(users=[self.person], chats=[self.group], peers=[NS(peer=t.PeerUser(14), premium_required=False)])
        if isinstance(request, f.channels.GetFullChannelRequest):
            return NS(full_chat=NS(default_send_as=None))
        if isinstance(request, f.messages.GetQuickRepliesRequest):
            return NS(quick_replies=[NS(shortcut_id=7, shortcut='hello', top_message=81, count=1)],
                      messages=[self.quick])
        if isinstance(request, f.messages.GetQuickReplyMessagesRequest):
            return NS(messages=[self.quick])
        if isinstance(request, f.messages.SendQuickReplyMessagesRequest):
            return True
        raise AssertionError(type(request).__name__)


class Watch(IsolatedAsyncioTestCase):
    def setUp(self):
        with patch.object(sys, 'path', [str(WATCH), *sys.path]):
            import tgwatch
        self.client = Telegram()
        self.enterContext(patch.dict(sys.modules, {'tgwatch.watch_cloud': watch_cloud}))
        self.enterContext(patch.object(tgwatch, '_client', self.client))
        self.enterContext(patch.object(tgwatch, '_ensure_client', AsyncMock(return_value=self.client)))
        self.independent = tgwatch._handle
        self.phone = Core.__new__(Core)
        self.backend = NS(client=self.client, dialog_badges={PEER:(4, 3)}, _topic_mentions={(PEER, 7):2},
                          _forum_changed=Mock())
        self.phone.accounts = NS(current='a', services={'a': NS(backend=self.backend)})
        self.phone.chats = [NS(id=PEER, forum=True), NS(id=27)]
        self.phone.stage = 'ready'
        self.phone.locked = False
        self.phone.open_peer = 123
        self.phone.emit = Mock()
        self.phone.chat_json = Mock(return_value={})

    async def call(self, standalone, op='telegram_panel', peer=PEER, **options):
        request = dict(account='watch:14' if standalone else 'a', peer=peer, op=op, **options)
        if peer == PEER:
            request.setdefault('topic_id', 7)
        data = await (self.independent(request) if standalone else self.phone.watch_request(request))
        return json.loads(json.dumps(data))

    async def test_mentions_one_preview_one_receipt_no_cross_topic_no_voice(self):
        for own in (True, False):
            msg = self.client.rows[0]
            self.client.listened = False
            msg.media = None
            result = await self.call(own, 'mentions', action='next', count=2)
            self.assertEqual((result['id'], result['text'], result['count']), (100, msg.message, 2))
            self.assertFalse(self.client.listened)
            for args in (dict(ids=[90]), dict(ids=[100], topic_id=9), dict(ids=[100, 99])):
                with self.assertRaises(PermissionError):
                    await self.call(own, 'mentions', action='seen', count=2, **args)
            self.assertFalse(self.client.listened)
            self.assertEqual((await self.call(own, 'mentions', action='seen', ids=[100], count=2))['count'], 1)
            with self.assertRaises(PermissionError):
                await self.call(own, 'mentions', action='seen', ids=[100], count=1)
            msg.media = NS(document=NS(attributes=[NS(voice=True)]))
            self.assertTrue((await self.call(own, 'mentions', action='next', count=1))['needs_playback'])
            with self.assertRaises(PermissionError):
                await self.call(own, 'mentions', action='seen', ids=[100], count=1)
            self.assertEqual((await self.call(own, 'mentions', action='all', count=2))['count'], 0)
            self.assertEqual(self.client.requests[-1].top_msg_id, 7)
            self.assertEqual(self.phone.open_peer, 123)
        self.assertEqual(self.backend.dialog_badges[PEER], (2, 3))

    async def test_phone_and_watch_consume_a_preview_only_once(self):
        chat = self.phone
        key = PEER, 7
        chat.open_discussion = None
        chat.discussion_messages = {}
        msg = NS(id=100, unseen_mention=True)
        chat.window_discussions = {PEER: (('a', PEER, 7), {100:msg})}
        self.backend._mention_targets = {key: (100, False), (PEER, 8): (110, False)}
        await self.call(False, 'mentions', action='next', count=2)
        await self.call(False, 'mentions', action='seen', ids=[100], count=2)
        self.assertFalse(msg.unseen_mention)
        self.assertNotIn(key, self.backend._mention_targets)
        self.assertIn((PEER, 8), self.backend._mention_targets)
        self.assertTrue(self.client.listened)
        self.client.listened = False
        self.client.count = 1
        msg.unseen_mention = True
        await self.call(False, 'mentions', action='next', count=1)
        msg.unseen_mention = False
        result = await self.call(False, 'mentions', action='seen', ids=[100], count=1)
        self.assertFalse(self.client.listened)
        self.assertEqual(result['count'], 1)
        # A new mention from the server takes precedence over stale cached state.
        await self.call(False, 'mentions', action='next', count=1)
        result = await self.call(False, 'mentions', action='seen', ids=[100], count=1)
        self.assertTrue(self.client.listened)
        self.assertEqual(result['count'], 0)

    async def test_protected_mention_and_account_change(self):
        self.client.rows[0].noforwards = True
        for own in (True, False):
            with self.assertRaises(PermissionError):
                await self.call(own, 'mentions', action='next')
        self.client.rows[0].noforwards = False
        self.client.after = lambda: setattr(self.phone, 'locked', True)
        with self.assertRaises((PermissionError, ValueError)):
            await self.call(False, 'mentions', action='next')
        self.assertFalse(self.client.listened)

    async def test_calendar_topic_tokens_cannot_move_or_reveal_a_protected_row(self):
        date = NOW.astimezone().date().isoformat()
        args = {'month': date[:7]}
        for own in (True, False):
            self.client.rows = [row(80, 7), row(77, 1), row(76, 7)]
            self.client.rows[2].ttl_period = 5
            result = await self.call(own, page='calendar', args=args)
            self.assertEqual(result['rows'][0]['detail'], '1')
            self.assertEqual(self.client.requests[-1].top_msg_id, 7)
            day = await self.call(own, page='day', args={'date': date})
            self.assertEqual(len(day['rows']), 1)
            token = day['rows'][0]['action']['args']
            preview = await self.call(own, page='open_media', args=token)
            self.assertEqual(preview['open']['message']['text'], 'Mensaje 80')
            with self.assertRaises(ValueError):
                await self.call(own, page='open_media', args=token, topic_id=9)
            self.client.rows[0].noforwards = True
            with self.assertRaises(PermissionError):
                await self.call(own, page='open_media', args=token)

    async def test_read_only_identity_and_locked_scope(self):
        for own in (True, False):
            panel = await self.call(own, page='identity')
            self.assertTrue(panel['rows'][0]['selected'])
            self.assertFalse(panel['rows'][0].get('action'))
            for page, args in [('identity', {'choose': True}), ('post_paid', {}), ('admin', {}), ('business', {}),
                              ('calendar', {'saved_peer': 14})]:
                with self.assertRaises((ValueError, PermissionError)):
                    await self.call(own, page=page, args=args)
        self.assertFalse(hasattr(self.backend, '_send_authors'))

    async def test_quick_send_requires_confirmation_and_fresh_single_use_preview(self):
        for own in (True, False):
            self.client.quick.message = 'Sample'
            results = await self.call(own, peer=27, page='shortcuts')
            preview = await self.call(own, peer=27, page='shortcut', args=results['rows'][0]['action']['args'])
            self.assertEqual(preview['rows'][0]['detail'], 'Sample')
            args = preview['buttons'][0]['args']
            with self.assertRaises(PermissionError):
                await self.call(own, peer=27, page='quick_send', args=args)
            self.client.quick.message = 'Changed'
            with self.assertRaises(ValueError):
                await self.call(own, peer=27, page='quick_send', args=args, confirmed=True)
            preview = await self.call(own, peer=27, page='shortcut', args={'id':7})
            args = preview['buttons'][0]['args']
            sent = await self.call(own, peer=27, page='quick_send', args=args, confirmed=True)
            self.assertTrue(sent['done'])
            with self.assertRaises(ValueError):
                await self.call(own, peer=27, page='quick_send', args=args, confirmed=True)
        self.assertEqual(sum(isinstance(x, f.messages.SendQuickReplyMessagesRequest) for x in self.client.requests), 2)


class SharedReaders(IsolatedAsyncioTestCase):
    def setUp(self):
        async def dialogs(limit):
            yield NS(id=27, name='QA', unread_count=0, dialog=NS(read_inbox_max_id=10, unread_mentions_count=2))

        async def messages(peer, **kwargs):
            for ident, text, protected, mention in [(5, 'Latest', False, True), (4, 'Private', True, True),
                                                     (3, 'First', False, False)]:
                yield NS(id=ident, date=NOW, raw_text=text, sender_id=27, out=False, media=None,
                         ttl_period=None, noforwards=protected, mentioned=mention, media_unread=mention, photo=ident==5)

        self.client = NS(iter_dialogs=dialogs, iter_messages=messages, get_entity=AsyncMock(return_value=NS()))
        self.backend = NS(client=self.client, message=lambda raw: NS(sender='QA'),
                          notification_policy=AsyncMock(return_value={'enabled':True, 'preview':True}))
        self.link = NS(connectionID=lambda:'test', share_connection_=Mock(return_value=True))
        self.core = NS(stage='ready', account='a', locked=False, in_background=False, tv_link=self.link,
                       chats=[NS(id=27, name='QA')], text=str, backend=self.backend, prefs=NS(values={}),
                       lock_record=lambda:None, accounts=NS(identities={'a':70}), watch_appearance=lambda:dict(
                           name='QA', bg='#000000', text='#ffffff', strong='#ffffff', font='', scale=1,
                           brand_logo=dict(variant='title-short', theme='dark', color='blue')))

    async def test_snapshot_contains_only_shared_text_indices_and_calendar_days(self):
        await share_chat(self.core, 27, 'a')
        value = json.loads(self.link.share_connection_.call_args.args[0])
        self.assertEqual(value['messages'], ['First','Latest'])
        self.assertEqual(value['pending_mentions'], [1])
        self.assertEqual(value['media_days'], [None,NOW.astimezone().date().isoformat()])

    async def test_siri_mentions_never_broaden_permission(self):
        async def lookup(**options):
            return await perform(self.core, dict(op='search', unread=True, terms=['mentions'], **options), lambda:True)
        self.assertEqual(await lookup(), [])
        self.assertEqual(await lookup(notificationRoutes=[[70,27,4]]), [])
        self.assertEqual(await lookup(notificationRoutes=[[71,27,5]]), [])
        for params in (dict(notificationRoutes=[[70,27,5]]), dict(conversations=[identifier('a',27)])):
            found = await lookup(**params)
            self.assertEqual(len(found), 1)
            self.assertIn('Latest', found[0]['text'])


class Packaging(TestCase):
    def test_compact_python_imports(self):
        with patch.object(sys, 'path', [str(Path(__file__).resolve().parents[1] / 'tools'), *sys.path]):
            from add_watch_target import copy_forum_core
        import tg_ascii
        import subprocess
        import os
        with tempfile.TemporaryDirectory() as work:
            copy_forum_core(Path(tg_ascii.__file__).parent, Path(work) / 'tg_ascii')
            code = ("from tg_ascii import cloud_panel, cloud_business, send_as, mentions;"
                    "assert cloud_panel.s('English','Español') == 'Español'")
            subprocess.run([sys.executable, '-B', '-c', code], cwd=work, timeout=30, check=True,
                           env={**os.environ,'TGWATCH_LANGUAGE':'es'})
