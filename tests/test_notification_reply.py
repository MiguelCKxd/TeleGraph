from types import SimpleNamespace as NS
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, Mock, patch

from telethon import errors, types
from tg_ascii_mobile.notification_reply import offer_banner_reply, reply_to_banner, revoke_deleted_banners, send_reply


class NotificationReplyTests(IsolatedAsyncioTestCase):
    def setUp(self):
        self.target = types.User(id=2, first_name='QA')
        self.original = types.Message(id=7, peer_id=types.PeerUser(2), message='Synthetic', out=False)
        self.client = AsyncMock()
        self.client.get_me.return_value = types.User(id=42, first_name='Owner')
        self.client.get_entity.return_value = self.target
        self.client.get_messages.return_value = self.original
        self.client.get_input_entity.return_value = types.InputPeerUser(2, 0)
        self.core = NS(accounts=NS(identities={'other': 43, 'fixture': 42}), locked=False,
                       stage='ready', prefs=NS(values={}), _push_logging_out=set(),
                       push_clients=lambda: {'fixture': self.client})
        self.args = (42, 2, 7, 'Respuesta de prueba 🦊', 'notification-42')

    async def test_reply_and_idempotent_transport(self):
        self.assertEqual(await send_reply(self.core, *self.args), 'sent')
        request = self.client.await_args.args[0]
        self.assertEqual((request.peer.user_id, request.reply_to.reply_to_msg_id, request.message),
                         (2, 7, self.args[3]))
        self.client.side_effect = errors.RandomIdDuplicateError(request)
        self.assertEqual(await send_reply(self.core, *self.args), 'sent')
        self.assertEqual(self.client.await_args.args[0].random_id, request.random_id)

    async def test_no_other_account_peer_or_outgoing_message(self):
        for account, peer, msg in [(43, 2, 7), (42, 3, 7), (42, 2, 9)]:
            self.assertEqual(await send_reply(self.core, account, peer, msg, 't', 'a'), 'unavailable')
        self.original.peer_id = types.PeerChat(2)
        self.assertEqual(await send_reply(self.core, *self.args), 'unavailable')
        self.original.peer_id = types.PeerUser(2)
        self.original.out = True
        self.assertEqual(await send_reply(self.core, *self.args), 'unavailable')
        self.client.assert_not_awaited()

    async def test_recheck_lock_account_and_companion_grant_before_send(self):
        for cause in ('locked', 'account', 'grant'):
            self.setUp()
            grant = [True]
            def changed(*args, **kwargs):
                if cause == 'locked':
                    self.core.locked = True
                elif cause == 'account':
                    self.core.accounts.identities['fixture'] = 999
                else:
                    grant[0] = False
                return self.original
            self.client.get_messages.side_effect = changed
            result = await send_reply(self.core, *self.args, still_authorized=lambda: grant[0])
            self.assertEqual(result, 'locked' if cause == 'locked' else 'unavailable')
            self.client.assert_not_awaited()

    async def test_no_send_for_missing_message_empty_action_or_offline(self):
        self.assertEqual(await send_reply(self.core, 42, 2, 7, '   ', 'action'), 'invalid')
        self.assertEqual(await send_reply(self.core, 42, 2, 7, 'test', ''), 'invalid')
        self.client.get_messages.return_value = None
        self.assertEqual(await send_reply(self.core, *self.args), 'unavailable')
        self.client.get_messages.side_effect = OSError()
        self.assertEqual(await send_reply(self.core, *self.args), 'offline')
        self.client.assert_not_awaited()

    async def test_cold_chooser_attaches_only_notified_account(self):
        self.core.stage = 'choose_account'
        self.core.connect_saved_push_account = AsyncMock()
        self.assertEqual(await send_reply(self.core, *self.args), 'sent')
        self.core.connect_saved_push_account.assert_awaited_once_with('fixture')

    async def test_banner_capability_selects_receipt_owner_and_is_consumed(self):
        self.core.account = 'other'
        self.core.reply_from_notification = AsyncMock(return_value='sent')
        token = offer_banner_reply(self.core, 'fixture', 42, 2, 7)
        self.assertEqual(await reply_to_banner(self.core, token, 'Prueba 🦊'), 'sent')
        args = self.core.reply_from_notification.await_args
        self.assertEqual(args.args, (42, 2, 7, 'Prueba 🦊', token))
        self.assertEqual(await reply_to_banner(self.core, token, 'Repetir'), 'unavailable')
        self.core.reply_from_notification.assert_awaited_once()

    async def test_banner_capability_expires_revokes_and_has_bounded_storage(self):
        self.core.account = 'fixture'
        self.core.reply_from_notification = AsyncMock(return_value='offline')
        with patch('time.monotonic', return_value=100):
            tokens = [offer_banner_reply(self.core, 'fixture', 42, 2, n) for n in range(1, 18)]
            self.assertEqual(len(self.core._notice_replies), 16)
            self.assertEqual(await reply_to_banner(self.core, tokens[0], 'QA'), 'unavailable')
            self.core.locked = True
            self.assertEqual(await reply_to_banner(self.core, tokens[-1], 'QA'), 'locked')
            self.core.locked = False
            self.core.account = 'other'
            self.assertEqual(await reply_to_banner(self.core, tokens[-1], 'QA'), 'unavailable')
            self.core.account = 'fixture'
            self.assertEqual(await reply_to_banner(self.core, tokens[-1], 'QA'), 'offline')
        with patch('time.monotonic', return_value=401):
            self.assertEqual(await reply_to_banner(self.core, tokens[-1], 'QA'), 'unavailable')
        self.core.reply_from_notification.assert_awaited_once()

    async def test_recognized_offline_session_retries_without_resurrecting_logged_out_users(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as root:
            session = Path(root) / 'fixture'
            self.core.accounts.services = {'fixture': NS(session_path=session, offline_start=True)}
            self.core.stage = 'error'
            self.assertEqual(await send_reply(self.core, *self.args), 'unavailable')
            session.with_suffix('.session').touch()
            self.assertEqual(await send_reply(self.core, *self.args), 'offline')
            self.core.stage = 'ready'
            self.core.push_clients = lambda: {}
            self.assertEqual(await send_reply(self.core, *self.args), 'offline')
            self.core._push_logging_out.add('fixture')
            self.assertEqual(await send_reply(self.core, *self.args), 'unavailable')
            self.client.assert_not_awaited()

    async def test_deletion_only_revokes_banners_for_the_matching_account_and_id_space(self):
        self.core.account = 'fixture'
        self.core.emit = Mock()
        direct = offer_banner_reply(self.core, 'fixture', 42, 2, 7)
        channel = offer_banner_reply(self.core, 'fixture', 42, -1000000000009, 7)
        other = offer_banner_reply(self.core, 'other', 43, 2, 7)
        unrelated = offer_banner_reply(self.core, 'fixture', 42, 2, 8)
        revoke_deleted_banners(self.core, 'fixture', None, [7])
        self.core.emit.assert_called_once_with('notice_revoked', [direct])
        self.assertEqual(await reply_to_banner(self.core, direct, 'QA'), 'unavailable')
        revoke_deleted_banners(self.core, 'fixture', -1000000000009, [7])
        self.assertEqual(set(self.core._notice_replies), {other, unrelated})
        self.core.emit.assert_called_with('notice_revoked', [channel])
