"""5.4.1. All transports, account slots, notice routes and UI callbacks are synthetic."""
import asyncio
import ast
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace as NS
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, Mock, patch

from telethon import types as t
from tg_ascii_mobile import notify_native, siri
from tg_ascii_mobile.core import Core
from tg_ascii_mobile.siri import identifier, perform
from tg_ascii_mobile.siri_vocabulary import SiriVocabulary


class Voice(IsolatedAsyncioTestCase):
    def setUp(self):
        self.row = NS(id=9, sender_id=17, out=False, raw_text='sample', date=datetime.now(timezone.utc))
        self.dialog = NS(id=17, name='QA', unread_count=1, dialog=NS(read_inbox_max_id=3))
        self.after = lambda: None

        async def dialogs(limit):
            yield self.dialog

        async def messages(peer, **options):
            yield self.row
            self.after()

        self.backend = NS(client=NS(iter_dialogs=dialogs, iter_messages=messages),
                          message=lambda raw: NS(sender='QA'), send=AsyncMock(), mark_read=AsyncMock(),
                          notification_policy=AsyncMock(return_value={'enabled': True, 'preview': True}))
        self.core = NS(locked=False, stage='ready', backend=self.backend, account='a',
                       accounts=NS(identities={'a': 70}), prefs=NS(values={}), lock_record=lambda: None,
                       chats=[NS(id=17, name='Café'), NS(id=18, name='QA')])
        self.route = dict(op='search', notificationRoutes=[[70, 17, 9]])
        self.send = dict(op='send', conversation=identifier('a', 17), text='test')

    async def ask(self, **request):
        return await perform(self.core, request, lambda: True)

    async def test_per_account_switches_before_fetch(self):
        for off in ('notifications', 'notify_preview'):
            self.core.notify_pref = lambda key, account: (key, account) != (off, 'a')
            with self.subTest(off=off):
                self.assertEqual(await self.ask(**self.route), [])
        self.backend.notification_policy.assert_not_awaited()

    async def test_late_revocation(self):
        self.after = lambda: setattr(self.core, 'notify_pref', lambda key, account: False)
        self.assertEqual(await self.ask(**self.route), [])

    async def test_lock_or_switch_after_last_row(self):
        for field, value in [('locked', True), ('account', 'b'), ('backend', NS()), ('stage', 'loading'),
                             ('switching_account', True), ('_push_logging_out', {'a'})]:
            with self.subTest(field=field), patch.object(self.core, field, getattr(self.core, field, ()), create=True):
                self.after = lambda: setattr(self.core, field, value)
                with self.assertRaises(PermissionError):
                    await self.ask(op='search')

    async def test_reused_slot(self):
        self.after = lambda: self.core.accounts.identities.update(a=71)
        with self.assertRaises(PermissionError):
            await self.ask(**self.route)

    async def test_transition_blocks_mutations(self):
        for field, value in [('switching_account', True), ('siri_vocabulary', NS(suspended=1)),
                             ('_push_stopped', True), ('_push_logging_out', {'a'})]:
            with self.subTest(field=field), patch.object(self.core, field, value, create=True):
                with self.assertRaises(PermissionError):
                    await self.ask(**self.send)
        self.backend.send.assert_not_awaited()

    async def test_hidden_content_and_current_dialog(self):
        for obj, field, value in [(self.row, 'entities', [t.MessageEntitySpoiler(0, 3)]),
                                  (self.row, 'media', NS(spoiler=True)),
                                  (self.dialog, 'entity', NS(noforwards=True))]:
            with self.subTest(field=field), patch.object(obj, field, value, create=True):
                self.assertEqual(await self.ask(**self.route), [])
                self.assertEqual(await self.ask(op='search'), [])

    async def test_cold_ready_before_chats_and_cache_hit(self):
        chats, self.core.chats = self.core.chats, []
        async def refresh():
            await asyncio.sleep(0)
            self.core.chats = chats
        self.core.refresh_chats = AsyncMock(side_effect=refresh)
        for _ in range(2):
            self.assertEqual(len(await self.ask(op='resolve', name='Café')), 1)
        self.core.refresh_chats.assert_awaited_once()

    async def test_lock_during_cold_refresh(self):
        self.core.chats = []
        self.core.refresh_chats = AsyncMock(side_effect=lambda: setattr(self.core, 'locked', True))
        with self.assertRaises(PermissionError):
            await self.ask(op='resolve', name='QA')

    async def test_unicode_equivalent_names_still_require_disambiguation(self):
        self.core.chats.append(NS(id=19, name='Cafe\u0301'))
        self.assertEqual([x['id'] for x in await self.ask(op='resolve', name='CAFÉ')],
                         [identifier('a', 17), identifier('a', 19)])

    async def test_donated_ids_bound_to_current_user(self):
        found = await self.ask(op='resolve', id='70:17', name='QA')
        self.assertEqual([r['id'] for r in found], [identifier('a', 17)])
        self.assertEqual(await self.ask(op='resolve', id='71:17', name='Café'), [])
        for token in ('71:17', '070:17', '70:017', '70:+17', '70:19'):
            with self.assertRaises(ValueError):
                await self.ask(op='send', conversation=token, text='test')
        await self.ask(op='send', conversation='70:17', recipient=identifier('a', 17), text='test')
        self.backend.send.assert_awaited_once_with(17, 'test')

    async def test_conflicting_target_or_deleted_recipient(self):
        with self.assertRaises(ValueError):
            await self.ask(**self.send, recipient=identifier('a', 18))
        self.core.chats[0].entity = t.User(id=17, deleted=True)
        self.assertEqual(await self.ask(op='resolve', name='Café'), [])
        with self.assertRaises(PermissionError):
            await self.ask(**self.send)
        self.backend.send.assert_not_awaited()

    async def test_exact_lookup_beyond_first_hundred(self):
        async def dialogs(limit):
            for i in range(100):
                yield NS(id=100+i)
        client = AsyncMock()
        client.iter_dialogs = dialogs
        client.iter_messages = self.backend.client.iter_messages
        client.get_input_entity.return_value = t.InputPeerUser(17, 0)
        client.return_value = NS(dialogs=[NS(peer=t.PeerUser(17), unread_count=1, read_inbox_max_id=0)], users=[], chats=[])
        self.backend.client = client
        self.assertEqual(len(await self.ask(**self.route, unread=True)), 1)
        client.get_input_entity.assert_awaited_once_with(17)
        client.return_value.dialogs[0].peer = t.PeerUser(18)
        self.assertEqual(await self.ask(**self.route, unread=True), [])

    async def test_series_network_cancel_and_no_implicit_retry(self):
        self.backend.notification_policy.side_effect = OSError()
        with self.assertRaises(OSError):
            await self.ask(**self.route)
        self.backend.notification_policy.side_effect = None
        self.assertEqual(len(await self.ask(**self.route)), 1)
        self.backend.send.side_effect = OSError()
        with self.assertRaises(OSError):
            await self.ask(**self.send)
        self.backend.send.assert_awaited_once()
        self.core.stage = 'loading'
        self.core._push_ready = asyncio.Event()
        with self.assertRaises(TimeoutError):
            await asyncio.wait_for(self.ask(**self.send), .02)
        self.core.stage = 'ready'
        self.core._push_ready.set()
        await asyncio.sleep(0)
        self.backend.send.assert_awaited_once()

    async def test_main_queue_late_reply(self):
        # Real Python delegate, deferred main-queue delivery and a fake Rubicon request.
        self.core.loop = asyncio.get_running_loop()
        queued = asyncio.Future()
        app = NS(core=self.core, on_main_thread=queued.set_result)
        handler = NS(install_=Mock())
        objc = NS(Block=lambda fn, *args: fn, ObjCClass=lambda name: handler, ObjCInstance=lambda x: x, objc_id=object)
        native = NS(canAccessProtectedData=True, payloadJSON=json.dumps(self.route), finishJSON_=Mock())
        with patch.dict(sys.modules, {'rubicon.objc': objc, 'toga_iOS.app': NS(PythonAppDelegate=object)}):
            siri.install(app)
            app._siri_dispatch(native)
            finish = await asyncio.wait_for(queued, 1)
            self.core.account = 'b'
            finish()
        native.finishJSON_.assert_called_once_with(None)

    async def test_many_chats_serialize_matches_only(self):
        self.core.chats += [NS(id=i, name='界' * 64) for i in range(100, 4100)]
        with patch.object(siri, 'identifier', wraps=identifier) as encode:
            self.assertEqual(len(await self.ask(op='resolve', name='QA')), 1)
            self.assertLessEqual(encode.call_count, 2)

    async def test_vocabulary_large_selection(self):
        self.core.chats = [NS(id=i, name=str(i)) for i in range(1, 1501)]
        with tempfile.TemporaryDirectory() as tmp:
            vocab = SiriVocabulary(Path(tmp))
            vocab.accounts['a'] = list(range(2, 1501, 2))
            self.assertEqual(sum(r['selected'] for r in vocab.choices(self.core)), 750)


class LocalBridge(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        c = self.core = Core(Path(folder.name), 'iOS')
        self.addCleanup(c.loop.close)
        self.policy = AsyncMock(return_value=dict(enabled=True, preview=True, sound=False))
        backend = NS(notification_policy=self.policy)
        c.accounts = NS(current='a', entries={'a': {}}, identities={'a': 70}, services={'a': NS(backend=backend)})
        c.stage, c.locked, c.in_background, c.prefs = 'ready', False, True, NS(values={})
        self.message = NS(id=9, sender='QA', sender_id=17, outgoing=False, service=False, text='sample')
        self.queue = asyncio.Queue()
        self.cards, self.keep = [], set()
        self.decorate = Mock(side_effect=lambda content, *args: content)

        def post(request, *args):
            self.cards.append(request.content)
            args[-1](None)

        classes = {
            'UNMutableNotificationContent': NS(alloc=lambda: NS(init=lambda: NS(userInfo={}, categoryIdentifier=''))),
            'UNNotificationRequest': NS(requestWithIdentifier_content_trigger_=lambda identifier, content, trigger:
                                         NS(identifier=identifier, content=content)),
            'TGNotificationPresentation': NS(postLocal_center_completion_=post)
        }
        code = ast.parse(Path(notify_native.__file__).read_text())
        install = next(node for node in code.body if getattr(node, 'name', '') == 'install_ios')
        inner = next(node for node in install.body if getattr(node, 'name', '') == 'post')
        self.env = dict(core=c, app=NS(on_main_thread=self.queue.put_nowait), ObjCClass=classes.__getitem__,
                        Block=lambda callback, *args: callback, objc_id=None, carplay=True, keep=self.keep,
                        notification_id=notify_native.notification_id, center=NS(addNotificationRequest_withCompletionHandler_=post),
                        decorate=self.decorate)
        exec(compile(ast.Module(body=[inner], type_ignores=[]), notify_native.__file__, 'exec'), self.env)
        c.native_notify = self.env['post']

    async def pending(self, peer=17):
        job = asyncio.create_task(self.core.notify('a', peer, self.message))
        run = await asyncio.wait_for(self.queue.get(), 1)
        return job, run

    async def test_cancel_before_main(self):
        job, run = await self.pending()
        job.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await job
        run()
        self.assertFalse(self.cards)
        self.assertFalse(self.keep)

    async def test_lock_or_disable_preview_before_ui_delivery(self):
        for switch in ('lock', 'previews'):
            self.core.locked = False
            self.core.prefs.values.clear()
            job, run = await self.pending()
            if switch == 'lock':
                self.core.locked = True
            else:
                self.core.prefs.values['notify_preview'] = False
            run()
            await job
            with self.subTest(switch=switch):
                self.assertEqual(self.cards[-1].title, 'TeleGraph')
                self.assertNotEqual(self.cards[-1].body, 'sample')
                self.assertFalse(self.cards[-1].userInfo)
        self.decorate.assert_not_called()

    async def test_slot_replaced_or_notifications_disabled(self):
        for change in ('slot', 'off'):
            self.core.accounts.identities['a'] = 70
            job, run = await self.pending()
            if change == 'slot':
                self.core.accounts.identities['a'] = 71
            else:
                self.core.prefs.values['notifications'] = False
            run()
            await job
        self.assertFalse(self.cards)
        self.decorate.assert_not_called()

    async def test_secret_protected_ephemeral_and_spoiler_not_donated(self):
        for peer, field, value in [(-2000000000001, 'secret', True), (17, 'protected', True),
                                   (17, 'ttl_period', 10), (17, 'entities', [t.MessageEntitySpoiler(0, 3)])]:
            with self.subTest(field=field), patch.object(self.message, field, value, create=True):
                job, run = await self.pending(peer)
                run()
                await job
                self.assertFalse(self.cards[-1].userInfo)
                self.assertNotEqual(self.cards[-1].body, 'sample')
        self.decorate.assert_not_called()

    async def test_channel_read_only_ordinary_chat_reply(self):
        peer = -1000000000099
        self.core.chats = [NS(id=peer, kind='channel', name='channel', muted=False)]
        for enabled, expected in [(True, 'TeleGraphReadOnly'), (False, '')]:
            with self.subTest(carplay=enabled):
                self.env['carplay'] = enabled
                job, run = await self.pending(peer)
                run()
                await job
                self.assertEqual(self.cards[-1].categoryIdentifier, expected)
                self.assertEqual('TeleGraphMessageRoute' in self.cards[-1].userInfo, enabled)
        job, run = await self.pending()
        run()
        await job
        self.assertEqual(self.cards[-1].categoryIdentifier, 'TeleGraphReply')

    async def test_distinct_inline_text_cannot_report_success_for_previous_reply(self):
        gate = notify_native._IOSReplyActions()
        self.core.reply_from_notification = AsyncMock(return_value='sent')
        deadline = asyncio.get_running_loop().time() + 2
        for text, expected in [('first', 'sent'), ('first', 'sent'), ('changed', 'unavailable')]:
            self.assertEqual(await gate.deliver(self.core, 70, 17, 9, text, 'card', deadline), expected)
        self.core.reply_from_notification.assert_awaited_once()

    async def test_private_message_skips_avatar_work(self):
        picture = AsyncMock(return_value=b'fixture')
        self.core.ios_notice_cache = NS(picture=picture)
        self.message.protected = True
        job, run = await self.pending()
        run()
        await job
        picture.assert_not_awaited()

    async def test_cold_vocabulary_sheet_uses_shared_refresh(self):
        vocab = self.core.siri_vocabulary
        vocab.native = Mock()
        vocab.accounts = {'a': [17]}
        self.core.chats = []
        async def late():
            await asyncio.sleep(0)
            self.core.chats = [NS(id=17, name='QA', kind='user')]
        self.core.refresh_chats = AsyncMock(side_effect=late)
        for _ in range(2):
            self.assertEqual(await self.core.api_siri_chats('a'), [dict(id=17, name='QA', selected=True)])
        self.core.refresh_chats.assert_awaited_once()

    async def test_empty_offline_sheet_does_not_replace_previous_selection(self):
        self.core.siri_vocabulary.native = Mock()
        self.core.siri_vocabulary.accounts = {'a': [17]}
        self.core.chats = []
        self.core.refresh_chats = AsyncMock()
        with self.assertRaises(ConnectionError):
            await self.core.api_siri_chats('a')
        self.assertEqual(self.core.siri_vocabulary.accounts, {'a': [17]})

    async def test_failed_native_clear_unwinds_suspension(self):
        vocab = self.core.siri_vocabulary
        vocab.native = Mock()
        vocab.native.replaceJSON_.side_effect = [RuntimeError('synthetic'), None]
        with self.assertRaises(RuntimeError):
            with vocab.changing_account(self.core):
                self.fail('unexpected account change')
        self.assertEqual(vocab.suspended, 0)
