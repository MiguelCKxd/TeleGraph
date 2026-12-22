"""Composer identity picker through the mobile endpoint and synthetic Telegram RPCs."""
from datetime import datetime, timezone
from types import SimpleNamespace as NS
from unittest import IsolatedAsyncioTestCase
from unittest.mock import Mock

from telethon import functions as f, types as t, utils
from tg_ascii import send_as
from tg_ascii_mobile.core import Core


GROUP = t.PeerChannel(203)
PEER = utils.get_peer_id(GROUP)
ME = 11
READ = f.channels.GetSendAsRequest
FULL = f.channels.GetFullChannelRequest
WRITE = f.messages.SaveDefaultSendAsRequest


class Telegram:
    _self_id = ME

    def __init__(self):
        self.me = t.User(ME, first_name='Ada', access_hash=800, premium=False)
        self.group = t.Channel(GROUP.channel_id, 'Team', t.ChatPhotoEmpty(),
                               datetime.now(timezone.utc), megagroup=True, access_hash=801)
        self.authors = [t.SendAsPeer(t.PeerUser(ME)), t.SendAsPeer(GROUP)]
        self.default = None
        self.requests = []
        self.after_read = lambda: None
        self.fail = None
        self.refuse = False

    async def get_input_entity(self, peer):
        if peer != PEER:
            raise AssertionError('Unexpected destination')
        return utils.get_input_peer(self.group)

    async def __call__(self, request):
        self.requests.append(request)
        if isinstance(request, READ):
            self.after_read()
            if self.fail:
                raise self.fail
            return NS(users=[self.me], chats=[self.group], peers=self.authors)
        if isinstance(request, FULL):
            return NS(full_chat=NS(default_send_as=self.default))
        if isinstance(request, WRITE):
            if self.refuse:
                return False
            self.default = utils.get_peer(request.send_as)
            return True
        raise AssertionError(type(request).__name__)

    @property
    def operations(self):
        return list(map(type, self.requests))


class ComposerIdentity(IsolatedAsyncioTestCase):
    def setUp(self):
        self.client = Telegram()
        self.backend = NS(client=self.client)
        # No session files, event pumps, app startup or network.
        self.core = core = Core.__new__(Core)
        core.accounts = NS(current='one', services={'one': NS(backend=self.backend)})
        core.locked = core.in_background = False
        core.stage = 'ready'
        core.chats = [NS(id=PEER, entity=self.client.group, kind='group')]
        core._send_rules = {('one', PEER): {'can_send': True}}
        core.patch_chat = Mock()

    async def show(self, args=None, *, account='one', peer=PEER, topic=8):
        return await self.core.api_telegram_panel(account, 'identity', peer, topic,
                                                  {'picker': True} if args is None else args)

    def verify_rows(self, page, selected):
        self.assertEqual(page['sender_id'], selected)
        rows = page['rows']
        self.assertEqual([r['avatar'] for r in rows], [ME, PEER])
        self.assertEqual([r['avatar'] for r in rows if r['selected']], [selected])
        self.assertEqual([r['title'] for r in rows], ['Ada', 'Team'])
        self.assertEqual(len({r['action']['args']['token'] for r in rows}), 2)
        for row in rows:
            self.assertTrue(row['detail'])
            self.assertEqual(row['action']['page'], 'identity')
            self.assertEqual(set(row['action']['args']), {'picker', 'token'})
            self.assertIs(row['action']['args']['picker'], True)
        return [r['action']['args'] for r in rows]

    async def test_only_one_author_never_shows_a_picker(self):
        self.client.authors.pop()
        self.assertEqual((await self.show())['rows'], [])
        self.assertEqual(self.client.operations, [READ])

    async def test_premium_gate_and_recheck_after_losing_premium(self):
        self.client.authors[1].premium_required = True
        self.assertEqual((await self.show())['rows'], [])
        self.client.me.premium = True
        self.backend._composer_authors.clear()
        group = self.verify_rows(await self.show(), ME)[1]
        self.client.me.premium = False
        with self.assertRaises(PermissionError):
            await self.show(group)
        self.assertNotIn(WRITE, self.client.operations)

    async def test_read_only_default_short_cache_and_one_off_choice(self):
        self.client.default = GROUP
        original = self.verify_rows(await self.show(), PEER)
        other = self.verify_rows(await self.show(topic=9), PEER)
        self.assertNotEqual(original, other)
        self.assertEqual(self.client.operations, [READ, FULL])
        self.assertNotIn('_send_authors', vars(self.backend))
        send_as.choose(self.backend, PEER, ME, 'Ada', once=True)
        self.verify_rows(await self.show(), ME)
        self.assertEqual(self.backend._single_authors, {PEER})
        self.assertEqual(self.client.operations, [READ, FULL])
        self.core.patch_chat.assert_not_called()

    async def test_selection_rechecks_and_renews_tokens(self):
        self.backend._capability_full = {PEER: NS(default_send_as=t.PeerUser(ME))}
        first = self.verify_rows(await self.show(), ME)
        self.assertEqual(self.client.operations, [READ])
        saved = await self.show(first[1])
        self.assertIs(saved['done'], True)
        second = self.verify_rows(saved, PEER)
        self.assertEqual(self.client.operations, [READ, READ, WRITE])
        self.assertEqual(utils.get_peer_id(self.client.requests[-1].peer), PEER)
        self.assertEqual(self.client.default, GROUP)
        self.assertEqual(send_as.selection(self.backend, PEER), (PEER, 'Team'))
        self.core.patch_chat.assert_called_once_with(PEER)
        self.assertTrue(all(token not in first for token in second))
        with self.assertRaises(ValueError):
            await self.show(first[1])
        self.verify_rows(await self.show(second[0]), ME)
        self.assertEqual(self.client.operations, [READ, READ, WRITE, READ, WRITE])

    async def test_token_scoped_to_account_chat_and_topic(self):
        target = self.verify_rows(await self.show(), ME)[1]
        for wrong in ({'account': 'other'}, {'peer': PEER-1}, {'topic': 9}, {'topic': None}):
            with self.subTest(wrong=wrong), self.assertRaises(ValueError):
                await self.show(target, **wrong)
        self.core.accounts.services['other'] = NS(backend=NS(client=self.client))
        self.core.accounts.current = 'other'
        with self.assertRaises(ValueError):
            await self.show(target, account='other')
        self.assertEqual(self.client.operations, [READ, FULL])

    async def test_invalid_or_read_only_context_never_requests_authors(self):
        for wrong in ({'peer': ME}, {'peer': -5}, {'topic': True}, {'topic': 0},
                      {'topic': 2**31}, {'args': {'picker': True, 'choose': PEER}}):
            with self.subTest(wrong=wrong), self.assertRaises(ValueError):
                await self.show(**wrong)
        self.core.locked = True
        with self.assertRaises(ValueError):
            await self.show()
        self.core.locked = False
        self.core.in_background = True
        with self.assertRaises(PermissionError):
            await self.show()
        self.core.in_background = False
        self.core._send_rules['one', PEER]['can_send'] = False
        self.assertEqual((await self.show())['rows'], [])
        self.assertEqual(self.client.operations, [])

    async def test_write_rights_revoked_during_revalidation(self):
        target = self.verify_rows(await self.show(), ME)[1]
        self.client.after_read = lambda: self.core._send_rules['one', PEER].update(can_send=False)
        with self.assertRaises(PermissionError):
            await self.show(target)
        self.assertEqual(self.client.operations, [READ, FULL, READ])
        self.core.patch_chat.assert_not_called()

    async def test_new_restricted_chat_entity_during_revalidation(self):
        target = self.verify_rows(await self.show(), ME)[1]
        hidden = NS()
        self.core.restriction = lambda *items: 'Hidden' if any(x is hidden for x in items) else None
        self.client.after_read = lambda: setattr(self.core.chats[0], 'entity', hidden)
        with self.assertRaises(PermissionError):
            await self.show(target)
        self.assertEqual(self.client.operations, [READ, FULL, READ])
        self.core.patch_chat.assert_not_called()

    async def test_account_changed_during_revalidation_prevents_write(self):
        target = self.verify_rows(await self.show(), ME)[1]
        self.client.after_read = lambda: setattr(self.core.accounts, 'current', 'other')
        with self.assertRaises(ValueError):
            await self.show(target)
        self.assertEqual(self.client.operations, [READ, FULL, READ])
        self.core.patch_chat.assert_not_called()

    async def test_connection_error_then_refusal_never_publish_a_local_selection(self):
        self.client.fail = ConnectionError('offline')
        with self.assertRaises(ConnectionError):
            await self.show()
        self.client.fail = None
        target = self.verify_rows(await self.show(), ME)[1]
        self.client.refuse = True
        with self.assertRaises(ValueError):
            await self.show(target)
        with self.assertRaises(ValueError):
            await self.show(target)
        self.assertEqual(self.client.operations.count(WRITE), 1)
        self.assertEqual(send_as.selection(self.backend, PEER), (None, ''))
        self.core.patch_chat.assert_not_called()
