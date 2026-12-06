"""Synthetic companion requests. None of these doubles can contact Telegram."""
import asyncio
import json
import sys
from types import SimpleNamespace as NS
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, Mock, patch
from uuid import uuid4

from tg_ascii_mobile.companion_export import watch_offer
from tg_ascii_mobile.tv import answer_tv_request, notify_shared_chat, share_chat


class CompanionActions(IsolatedAsyncioTestCase):
    def setUp(self):
        async def history(*args, **kwargs):
            for item in ():
                yield item
        self.client = NS(_self_id=101, iter_messages=history, get_entity=AsyncMock(return_value=NS()))
        self.backend = NS(client=self.client, notification_policy=AsyncMock(return_value={'enabled': True, 'preview': True}))
        self.link_id = str(uuid4())
        self.link = NS(connectionID=Mock(return_value=self.link_id), share_connection_=Mock(return_value=True))
        self.view = asyncio.Queue()
        self.core = NS(tv_link=self.link, account='qa', stage='ready', backend=self.backend, locked=False,
                       in_background=False, api_export_info=AsyncMock(), subscribers=[self.view], text=str,
                       chats=[NS(id=88, name='Synthetic')], accounts=NS(identities={'qa': 101}),
                       prefs=NS(values={}), lock_record=lambda: None, reply_from_notification=AsyncMock(return_value='sent'),
                       message_scope=lambda peer, message: (None, None), watch_appearance=lambda: {
                           'brand_logo': {'variant': 'title-short', 'theme': 'dark', 'color': 'blue'},
                           'name': 'QA', 'bg': '#ffffff', 'text': '#001100', 'strong': '#002200', 'font': 'sf', 'scale': 1})
        self.message = NS(id=18, outgoing=False, service=False, media=None)
        self.req = str(uuid4())

    async def test_native_watch_delegate_checks_is_reachable_before_acknowledging(self):
        from tg_ascii_mobile.app import TgAsciiMobile

        class NSObject:
            @classmethod
            def alloc(cls):
                return cls()

            def init(self):
                return self

        class Session:
            # The Objective-C header declares getter=isReachable.
            # Rubicon exposes the selector, not Swift's property shorthand.
            def isReachable(self):
                return self.connected

            def activateSession(self):
                self.connected = True

        session = Session()
        classes = {
            'WCSession': NS(isSupported=True, defaultSession=session),
            'NSDictionary': NS(dictionaryWithObject_forKey_=lambda text, key: NS(ptr={key: text})),
        }
        objc = NS(NSObject=NSObject, ObjCClass=classes.__getitem__, objc_method=lambda fn: fn,
                  objc_id=object, ObjCBlock=lambda callback, *signature: callback)
        runtime = NS(load_library=lambda name: None)
        self.core.loop = asyncio.get_running_loop()
        with patch.dict(sys.modules, {'rubicon.objc': objc, 'rubicon.objc.runtime': runtime}):
            TgAsciiMobile.install_watch_bridge(NS(core=self.core))

        request = dict(op='offer_chat_export', mode='phone', account='qa', peer=88, request_id=self.req)
        payload = {'json': json.dumps(request)}
        message = NS(objectForKey_=payload.__getitem__)
        for connected in (True, False):
            session.connected = connected
            answers = []
            await asyncio.to_thread(session.delegate.session_didReceiveMessage_replyHandler_,
                                    session, message, answers.append)
            self.assertEqual(len(answers), 1)
            result = json.loads(answers[0]['json'])
            if connected:
                self.assertEqual(result, {'accepted': True})
                event = json.loads(self.view.get_nowait())
                self.assertEqual(event['data']['request_id'], self.req)
                self.assertEqual(event['data']['source'], 'apple_watch')
            else:
                self.assertIn('error', result)
            self.assertTrue(self.view.empty())

    def packet(self):
        frame, connection = self.link.share_connection_.call_args.args
        self.assertEqual(connection, self.link_id)
        return json.loads(frame)

    async def share(self, allowed=False):
        await share_chat(self.core, 88, 'qa', allow_replies=allowed)
        return self.packet()['export_token']

    async def notify(self):
        chat = await self.share(True)
        notify_shared_chat(self.core, 'qa', self.backend, 88, self.message)
        payload = self.packet()
        self.assertEqual(set(payload), {'notice', 'chat_token'})
        self.assertEqual(payload['chat_token'], chat)
        return payload['notice']

    async def test_export_offered_once_on_phone_with_no_file_or_content(self):
        grant = await self.share()
        other = asyncio.Queue()
        other.window_account = 'other'
        self.core.subscribers.insert(0, other)
        for _ in range(2):
            await answer_tv_request(self.core, self.link_id, grant, self.req)
        self.assertEqual(self.packet(), {'export_reply': self.req, 'accepted': True})
        self.assertTrue(other.empty())
        event = json.loads(self.view.get_nowait())
        self.assertEqual(event, {'type': 'companion_export_request', 'account': 'qa', 'data': {
            'source': 'apple_tv', 'account': 'qa', 'peer': 88, 'request_id': self.req}})
        self.assertTrue(self.view.empty())
        self.core.reply_from_notification.assert_not_awaited()

    async def test_old_tv_session_unknown_grant_and_new_share_cannot_offer(self):
        grant = await self.share()
        original = self.link.share_connection_.call_count
        await answer_tv_request(self.core, 'other', grant, self.req)
        self.assertEqual(self.link.share_connection_.call_count, original)
        await self.share()
        for token in (grant, str(uuid4())):
            await answer_tv_request(self.core, self.link_id, token, self.req)
            self.assertFalse(self.packet()['accepted'])
        self.assertTrue(self.view.empty())
        self.core.api_export_info.assert_not_awaited()

    async def test_watch_own_session_must_match_phone_and_stay_reachable(self):
        request = {'mode': 'own', 'account': 'watch:102', 'peer': 88, 'request_id': self.req}
        with self.assertRaises(ValueError):
            await watch_offer(self.core, request, lambda: True)
        request['account'] = 'watch:101'
        with self.assertRaises(ValueError):
            await watch_offer(self.core, request, lambda: False)
        result = await watch_offer(self.core, request, lambda: True)
        self.assertEqual(result, {'accepted': True})
        self.assertEqual(json.loads(self.view.get_nowait())['data']['source'], 'apple_watch')

    async def test_watch_bound_phone_account_protection_no_window_or_lock_during_lookup(self):
        req = {'mode': 'phone', 'account': 'old', 'peer': 88, 'request_id': self.req}
        with self.assertRaises(ValueError):
            await watch_offer(self.core, req, lambda: True)
        req['account'] = 'qa'
        self.core.api_export_info.side_effect = PermissionError('protected')
        with self.assertRaises(PermissionError):
            await watch_offer(self.core, req, lambda: True)
        self.core.api_export_info.side_effect = None
        auxiliary = asyncio.Queue()
        auxiliary.window_account = 'qa'
        self.core.subscribers = [auxiliary]
        with self.assertRaises(ValueError):
            await watch_offer(self.core, req, lambda: True)
        self.core.subscribers = [self.view]
        def lock(**_):
            self.core.locked = True
        self.core.api_export_info.side_effect = lock
        with self.assertRaises(ValueError):
            await watch_offer(self.core, req, lambda: True)
        self.assertTrue(self.view.empty())

    async def test_only_opted_in_chat_supplies_notice_without_content(self):
        await self.share()
        notify_shared_chat(self.core, 'qa', self.backend, 88, self.message)
        self.assertNotIn('notice', self.packet())
        await self.share(True)
        for key, backend, peer in [('other', self.backend, 88), ('qa', NS(), 88), ('qa', self.backend, 99)]:
            notify_shared_chat(self.core, key, backend, peer, self.message)
        for flag in ('outgoing', 'service', 'protected', 'ttl_period'):
            setattr(self.message, flag, True)
            notify_shared_chat(self.core, 'qa', self.backend, 88, self.message)
            setattr(self.message, flag, False)
        self.assertNotIn('notice', self.packet())
        notify_shared_chat(self.core, 'qa', self.backend, 88, self.message)
        token = self.packet()['notice']
        calls = self.link.share_connection_.call_count
        notify_shared_chat(self.core, 'qa', self.backend, 88, self.message)
        self.assertEqual(calls, self.link.share_connection_.call_count)
        self.assertIn(token, self.core._tv_notices)

    async def test_reply_uses_exact_phone_identity_chat_and_message_and_stable_key(self):
        token = await self.notify()
        for _ in range(2):
            await answer_tv_request(self.core, self.link_id, token, str(uuid4()), 'Prueba')
            self.assertEqual(self.packet()['status'], 'sent')
            args, kw = self.core.reply_from_notification.await_args
            self.assertEqual(args, (101, 88, 18, 'Prueba', 'tv:' + token))
            self.assertTrue(kw['still_authorized']())
        await answer_tv_request(self.core, self.link_id, token, self.req, 'Otra respuesta')
        self.assertEqual(self.packet()['status'], 'unavailable')
        self.assertEqual(self.core.reply_from_notification.await_count, 2)

    async def test_reply_cancelled_by_disconnect_before_engine_send(self):
        token = await self.notify()
        async def send(*args, still_authorized):
            self.link.connectionID.return_value = str(uuid4())
            self.assertFalse(still_authorized())
            return 'unavailable'
        self.core.reply_from_notification.side_effect = send
        calls = self.link.share_connection_.call_count
        await answer_tv_request(self.core, self.link_id, token, self.req, 'Prueba')
        self.assertEqual(self.link.share_connection_.call_count, calls)

    async def test_reply_failure_scope_preview_expiry_replay_grant_and_rescinded_permission(self):
        token = await self.notify()
        for key, value in [('locked', True), ('account', 'other'), ('in_background', True)]:
            previous = getattr(self.core, key)
            setattr(self.core, key, value)
            await answer_tv_request(self.core, self.link_id, token, self.req, 'Prueba')
            self.assertEqual(self.packet()['status'], 'unavailable')
            setattr(self.core, key, previous)
        self.core.prefs.values['notify_preview'] = False
        await answer_tv_request(self.core, self.link_id, token, self.req, 'Prueba')
        self.core.prefs.values.clear()
        self.core._tv_notices[token].expires = 0
        await answer_tv_request(self.core, self.link_id, token, self.req, 'Prueba')
        self.assertEqual(self.packet()['status'], 'unavailable')
        self.message.id += 1
        token = await self.notify()
        chat = await self.share(False)
        for capability in (token, chat):
            await answer_tv_request(self.core, self.link_id, capability, self.req, 'Prueba')
            self.assertEqual(self.packet()['status'], 'unavailable')
        self.core.reply_from_notification.assert_not_awaited()
