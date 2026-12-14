"""4.3, point 10: a long press on a reaction lists who reacted, as Telegram does."""
import asyncio
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase, TestCase
from unittest.mock import AsyncMock

from telethon.tl import functions, types
from tg_ascii_mobile import reaction_list

ROOT = Path(__file__).resolve().parents[1]
ANA, BRUNO, CHANNEL = 101, 102, 1003
CUSTOM = 5368324170671202286  # a custom emoji's document id
WHEN = datetime(2026, 12, 12, 7, 23, tzinfo=timezone.utc)


def answer(next_offset=None):
    users = [types.User(id=ANA, first_name='Ana', last_name='García'), types.User(id=BRUNO, first_name='Bruno')]
    reactions = [
        types.MessagePeerReaction(peer_id=types.PeerUser(ANA), date=WHEN, reaction=types.ReactionEmoji('👍'), my=True),
        types.MessagePeerReaction(peer_id=types.PeerUser(BRUNO), date=WHEN, reaction=types.ReactionCustomEmoji(CUSTOM)),
        types.MessagePeerReaction(peer_id=types.PeerUser(999), date=WHEN, reaction=types.ReactionEmpty()),
    ]
    return types.messages.MessageReactionsList(count=3, reactions=reactions, chats=[], users=users, next_offset=next_offset)


class Entries(TestCase):
    def test_people_with_their_reaction_and_date(self):
        rows = reaction_list.entries(answer())
        self.assertEqual([row['name'] for row in rows], ['Ana García', 'Bruno'])
        self.assertEqual(rows[0]['value'], '👍')
        self.assertTrue(rows[0]['mine'])
        self.assertEqual(rows[1]['value'], str(CUSTOM))
        self.assertEqual(rows[0]['date'], WHEN.timestamp())

    def test_unknown_person_shows_its_number(self):
        reply = types.messages.MessageReactionsList(count=1, chats=[], users=[], reactions=[
            types.MessagePeerReaction(peer_id=types.PeerUser(ANA), date=WHEN, reaction=types.ReactionEmoji('🔥'))])
        self.assertEqual(reaction_list.entries(reply)[0]['name'], str(ANA))

    def test_wanted_reaction(self):
        self.assertIsNone(reaction_list.wanted(None))
        self.assertIsNone(reaction_list.wanted(''))
        self.assertEqual(reaction_list.wanted('👍'), types.ReactionEmoji('👍'))
        self.assertEqual(reaction_list.wanted(str(CUSTOM)), types.ReactionCustomEmoji(CUSTOM))


class Request(IsolatedAsyncioTestCase):
    async def test_asks_telegram_for_one_page(self):
        client = AsyncMock(return_value=answer('next-page'))
        client.get_input_entity = AsyncMock(return_value=types.InputPeerUser(ANA, 0))
        page = await reaction_list.reaction_list(client, ANA, 42, value='👍', offset='', limit=500)
        request = client.call_args.args[0]
        self.assertIsInstance(request, functions.messages.GetMessageReactionsListRequest)
        self.assertEqual(request.id, 42)
        self.assertEqual(request.limit, reaction_list.LIMIT)
        self.assertEqual(request.reaction, types.ReactionEmoji('👍'))
        self.assertIsNone(request.offset)
        self.assertEqual(page['next'], 'next-page')
        self.assertEqual(page['total'], 3)
        self.assertEqual(len(page['people']), 2)


class Screens(TestCase):
    def read(self, path):
        return (ROOT / path).read_text(encoding='utf-8')

    def test_api_and_both_apps(self):
        self.assertIn('def api_reaction_list(', self.read('src/tg_ascii_mobile/core.py'))
        self.assertIn('func reactionList(', self.read('native/ios/Generated/TGAPI.swift'))
        self.assertIn('suspend fun reactionList(', self.read('native/android/generated/TGApi.kt'))
        self.assertIn('TGReactors.swift', self.read('tools/configure_glass.py'))
        ios, android = self.read('native/ios/App/TGReactors.swift'), self.read('native/android/App/TGReactors.kt')
        for source in (ios, android):
            self.assertIn('This reaction is from the pack', source)
        self.assertIn('struct TGReactorsSheet', ios)
        self.assertIn('fun TGReactorsSheet(', android)

    def test_long_press_on_reactions(self):
        self.assertIn('onLongPressGesture', self.read('native/ios/App/TGChatView.swift'))
        self.assertIn('TGReactionChip.value(at:', self.read('native/ios/App/TGMessageMenu.swift'))
        self.assertIn('TGReactionChip.endsHold()', self.read('native/ios/App/TGModernChatView.swift'))
        for path in ('native/android/App/TGChatView.kt', 'native/android/App/TGModernChatView.kt'):
            self.assertIn('showReactors(message.albumReactor', self.read(path))

    def test_text_is_translated(self):
        from tg_ascii_mobile import strings, translations_mobile_43a
        self.assertIn('This reaction is from the pack', strings.NATIVE_CHAT_KEYS)
        self.assertIn('This reaction is from the pack', translations_mobile_43a.KEYS)
        self.assertEqual(translations_mobile_43a.LABELS['es'][2], 'Esta reacción es del pack')
