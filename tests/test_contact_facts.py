import asyncio
from datetime import datetime, timezone
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock

from telethon import errors, functions as f, types as t
from tg_ascii import takeout_slot
from tg_ascii.contact_facts import contact_facts, display_rows, forget_saved_dates
from tg_ascii.secret_chats import SecretChatManager, secret_peer_id

DAY = datetime(2020, 5, 6, 12, tzinfo=timezone.utc)
LATER = datetime(2023, 10, 4, 12, tzinfo=timezone.utc)


class Client:
    def __init__(self):
        self.session = SimpleNamespace(takeout_id=None)
        self.get_me = AsyncMock(return_value=t.InputPeerUser(55, 10))
        self.user = t.User(7, contact=True, mutual_contact=True, phone='34123456789')
        self.get_entity = AsyncMock(return_value=self.user)
        self.records = [t.SavedPhoneContact('+34 123-456-789', 'Ana', '', DAY)]
        self.messages = [t.MessageService(1, t.PeerUser(7), DAY, t.MessageActionContactSignUp()),
                         t.Message(2, t.PeerUser(7), date=LATER, message='')]
        self.calls = []
        self.failure = None

    async def __call__(self, request, **kwargs):
        self.calls.append(request)
        if isinstance(request, f.account.InitTakeoutSessionRequest):
            assert request.contacts and not (request.files or request.message_users)
            return t.account.Takeout(91)
        assert request.takeout_id == 91
        if isinstance(request.query, f.contacts.GetSavedRequest):
            if self.failure:
                raise self.failure
            return self.records
        assert isinstance(request.query, f.account.FinishTakeoutSessionRequest)
        return True

    async def iter_messages(self, user, *, reverse):
        assert reverse and user.id == 7
        for message in self.messages:
            yield message


class FactsTests(unittest.IsolatedAsyncioTestCase):
    async def test_real_takeout_and_oldest_ordinary_message_even_without_text(self):
        client = Client()
        facts = await contact_facts(client, 7)
        self.assertEqual(facts, {'mutual_contact': True, 'saved_contact_at': int(DAY.timestamp()),
                                 'first_message_at': int(LATER.timestamp())})
        self.assertTrue(client.calls[-1].query.success)
        self.assertEqual(len(display_rows(facts)), 3)
        client.messages = []
        self.assertIsNone((await contact_facts(client, 7))['first_message_at'])
        self.assertEqual(len(client.calls), 3)
        forget_saved_dates(client)
        client.records.append(t.SavedPhoneContact(client.user.phone, '', '', LATER))
        self.assertIsNone((await contact_facts(client, 7))['saved_contact_at'])

    async def test_concurrent_cards_share_one_export_and_other_accounts_get_their_own_dates(self):
        a, b = Client(), Client()
        results = await asyncio.gather(contact_facts(a, 7), contact_facts(a, 7))
        self.assertEqual(results[0], results[1])
        self.assertEqual(len(a.calls), 3)
        b.records = []
        self.assertIsNone((await contact_facts(b, 7))['saved_contact_at'])

    async def test_a_reauthorized_client_does_not_reuse_another_accounts_phone_dates(self):
        client = Client()
        self.assertIsNotNone((await contact_facts(client, 7))['saved_contact_at'])
        client.get_me.return_value = t.InputPeerUser(99, 22)
        client.records = []
        self.assertIsNone((await contact_facts(client, 7))['saved_contact_at'])

    async def test_takeout_error_or_busy_keeps_history_and_leaves_existing_export_alone(self):
        client = Client()
        client.failure = errors.FloodWaitError(request=None, capture=120)
        for _ in range(2):
            facts = await contact_facts(client, 7)
            self.assertIsNone(facts['saved_contact_at'])
            self.assertEqual(facts['first_message_at'], int(LATER.timestamp()))
        self.assertEqual(len(client.calls), 3)
        self.assertFalse(client.calls[-1].query.success)
        self.assertTrue(takeout_slot.claim(client, 55))
        try:
            forget_saved_dates(client)
            await contact_facts(client, 7)
            self.assertEqual(len(client.calls), 3)
        finally:
            takeout_slot.release(55)

    async def test_history_error_keeps_saved_date_and_filtered_profiles_do_no_work(self):
        client = Client()
        def unavailable(*args, **kwargs):
            raise OSError()
        client.iter_messages = unavailable
        self.assertEqual((await contact_facts(client, 7))['saved_contact_at'], int(DAY.timestamp()))
        for flags in ({'bot': True}, {'is_self': True}, {'deleted': True}):
            self.assertEqual(await contact_facts(client, 7, user=t.User(7, **flags)), {})
        self.assertEqual(await contact_facts(client, -1234), {})
        self.assertEqual(len(client.calls), 3)

    async def test_unknown_relationship_or_hidden_phone_does_not_export(self):
        client = Client()
        for flags, mutual in (({}, None), ({'contact': True}, False)):
            facts = await contact_facts(client, 7, user=t.User(7, **flags))
            self.assertIs(facts['mutual_contact'], mutual)
            self.assertNotIn('saved_contact_at', facts)
        self.assertFalse(client.calls)

    async def test_secret_history_is_local_and_excludes_expired_and_service_rows(self):
        manager = Mock(spec=SecretChatManager)
        session = SimpleNamespace(user_id=7, messages=[{'date': 1, 'service': True}, {'date': 3}])
        manager.session_for_peer.return_value = session
        manager.first_message_date.side_effect = lambda peer: SecretChatManager.first_message_date(manager, peer)
        client = Client()
        client.iter_messages = Mock(side_effect=AssertionError('cloud history'))
        facts = await contact_facts(client, secret_peer_id(77), manager)
        self.assertEqual(facts['first_message_at'], 3)
        manager._prune_expired_sync.assert_called_once()
