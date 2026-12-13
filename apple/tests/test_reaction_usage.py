"""Ranking and privacy of quick reactions, without connecting to Telegram."""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock

from telethon import functions, types

from tg_ascii_mobile.reaction_usage import frequent, record, suggestions
from tg_ascii_mobile.core import Core


class QuickReactionTests(IsolatedAsyncioTestCase):
    def test_account_ranking_survives_restart_and_keeps_document_ids(self):
        with TemporaryDirectory() as directory:
            def account(name):
                return SimpleNamespace(client=SimpleNamespace(session=SimpleNamespace(filename=Path(directory) / name)))

            doc = 918273645546372819
            first = account('a.session')
            for value in ('🔥', str(doc), str(doc), '😭'):
                record(first, value)
            args = (['😭', '🔥', '❤️'], ['❤️', '🔥'], [doc, '🔥'])
            self.assertEqual(frequent(account('a.session'), *args), [str(doc), '😭', '🔥', '❤️'])
            self.assertEqual(frequent(account('b.session'), *args), ['❤️', '🔥', str(doc), '😭'])
            self.assertEqual((Path(directory) / 'a.reactions.json').stat().st_mode & 0o077, 0)

    def test_disallowed_reactions_do_not_occupy_slots(self):
        backend = SimpleNamespace()
        policy = dict(allowed=None, custom=True, premium=False, existing={42})
        self.assertEqual(frequent(backend, ['❤️', '😢'], ['❌', 43, 42], [42, '❤️'], policy), ['42', '❤️', '😢'])
        policy['allowed'] = {'😢'}
        self.assertEqual(frequent(backend, ['❤️', '😢'], ['❤️', 42], [], policy), ['😢'])
        policy['allowed'] = set()
        self.assertEqual(frequent(backend, ['❤️'], ['❤️'], [], policy), [])
        self.assertEqual(len(frequent(backend, list('abcdefghij'), [], [])), 7)

    async def test_server_suggestions_are_cached_and_fail_independently(self):
        async def rpc(request):
            if isinstance(request, functions.messages.GetTopReactionsRequest):
                raise TimeoutError
            return SimpleNamespace(reactions=[types.ReactionCustomEmoji(100), types.ReactionEmoji('❤️')])

        backend = SimpleNamespace(client=AsyncMock(side_effect=rpc))
        self.assertEqual(await suggestions(backend), [[], [100, '❤️']])
        self.assertEqual(await suggestions(backend), [[], [100, '❤️']])
        self.assertEqual(backend.client.await_count, 3)

    async def test_only_confirmed_additions_count(self):
        async def action(response):
            return await response
        backend = SimpleNamespace(react=AsyncMock(side_effect=[
            {'queued': True}, {'message': {'reactions': [['😭', 1, False]]}},
            {'message': {'reactions': [['🔥', 1, True]]}}]))
        core = SimpleNamespace(backend=backend, _action=action, loop=SimpleNamespace(create_task=lambda _: None),
                               refresh_message=lambda peer, ident: None)
        for value in ['😭', '😭', '🔥']:
            await Core.api_react(core, 1, 5, value)
        self.assertEqual(backend._mobile_reaction_counts, {'🔥': 1})
