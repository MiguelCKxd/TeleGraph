"""5.1.1: «Reenviado de X» opens the original chat or channel at the original message (forward_origin.py), with
Telegram's notices when the account is hidden or the channel private; in iOS and Android (Clásico and Moderno) and
the Web, with what VoiceOver and TalkBack say, translated in every language."""
import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase, TestCase
from unittest.mock import AsyncMock

from telethon import errors, types, utils
from tg_ascii.backend import Chat
from tg_ascii_mobile import forward_origin, strings, translations_mobile_511_forward as texts
from tg_ascii_mobile.core import Core

ROOT = Path(__file__).resolve().parents[1]
ME = 500
HERE = utils.get_peer_id(types.PeerChannel(45))
CHANNEL = types.PeerChannel(80)
SOURCE = utils.get_peer_id(CHANNEL)
HINT = 'Open the original message'


def header(**fields):
    return types.MessageFwdHeader(date=None, **fields)


def channel(ident=80, **fields):
    values = dict(id=ident, title='Canal', photo=types.ChatPhotoEmpty(), date=None, broadcast=True, access_hash=7)
    values.update(fields)
    return types.Channel(**values)


def resolved(entity):
    peer = utils.get_peer_id(entity)
    kind = 'user' if isinstance(entity, types.User) else 'channel' if getattr(entity, 'broadcast', False) else 'group'
    member = None if kind == 'user' else not getattr(entity, 'left', False)
    return Chat(peer, utils.get_display_name(entity), kind=kind, member=member, entity=entity)


class ForwardOriginTests(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.core = Core(Path(directory.name), 'iOS')
        self.core.loop.close()
        self.core.loop = asyncio.get_running_loop()
        self.messages = {}
        self.entities = {}
        self.backend = SimpleNamespace(client=SimpleNamespace(_self_id=ME), names={})

        async def checked_message(peer, ident):
            found = self.messages.get((peer, ident))
            if isinstance(found, Exception):
                raise found
            if found is None:
                raise ValueError('This message is no longer available in this chat.')
            return found

        async def resolve_chat(value):
            key = value if isinstance(value, str) else utils.get_peer_id(value)
            found = self.entities.get(key)
            if isinstance(found, Exception):
                raise found
            if found is None:
                raise ValueError('Could not find the input entity')
            return resolved(found)

        self.backend.checked_message = AsyncMock(side_effect=checked_message)
        self.backend.resolve_chat = AsyncMock(side_effect=resolve_chat)
        self.core.accounts = SimpleNamespace(current='first', services={
            'first': SimpleNamespace(backend=self.backend), 'second': SimpleNamespace(backend=SimpleNamespace())})

    def forwarded(self, peer, ident, fwd, forward=None):
        self.messages[peer, ident] = SimpleNamespace(id=ident, fwd_from=fwd, forward=forward)

    async def test_a_channel_post_opens_the_channel_at_that_post_even_unjoined(self):
        self.forwarded(HERE, 10, header(from_id=CHANNEL, channel_post=123))
        self.entities[SOURCE] = channel(left=True, username='canal')
        self.messages[SOURCE, 123] = SimpleNamespace(id=123)
        answer = await self.core.api_forward_origin(HERE, 10, account='first')
        self.assertEqual(answer['message'], 123)
        self.assertEqual(answer['chat']['id'], SOURCE)
        self.assertEqual(answer['chat']['kind'], 'channel')
        # Not joined: the same chat as a t.me link or an @username gives, which opens as a preview with «Join».
        self.assertEqual(answer['chat'], self.core.chat_json(resolved(self.entities[SOURCE])))
        self.backend.checked_message.assert_any_await(SOURCE, 123)

    async def test_a_chat_already_in_the_list_is_used_as_it_is(self):
        self.forwarded(HERE, 10, header(from_id=CHANNEL, channel_post=5))
        self.messages[SOURCE, 5] = SimpleNamespace(id=5)
        self.core.chats = [Chat(SOURCE, 'Mi canal', kind='channel', member=True, entity=channel())]
        answer = await self.core.api_forward_origin(HERE, 10, account='first')
        self.assertEqual((answer['chat']['name'], answer['message']), ('Mi canal', 5))
        self.backend.resolve_chat.assert_not_awaited()

    async def test_saved_messages_open_the_chat_it_was_saved_from(self):
        group = types.PeerChat(33)
        person = types.User(id=77, first_name='Ana', access_hash=1)
        self.entities[utils.get_peer_id(group)] = types.Chat(33, 'Familia', types.ChatPhotoEmpty(), 3, None, 1)
        self.entities[77] = person
        self.forwarded(ME, 4, header(from_id=types.PeerUser(77), saved_from_peer=group, saved_from_msg_id=900))
        answer = await self.core.api_forward_origin(ME, 4, account='first')
        self.assertEqual((answer['chat']['id'], answer['message']), (utils.get_peer_id(group), 900))
        # Elsewhere a group's message ids are this account's own: only the person's chat opens, at no message.
        self.forwarded(HERE, 4, header(from_id=types.PeerUser(77), saved_from_peer=group, saved_from_msg_id=900))
        answer = await self.core.api_forward_origin(HERE, 4, account='first')
        self.assertEqual((answer['chat']['id'], answer['message']), (77, None))

    async def test_a_saved_channel_post_opens_where_it_was_saved_from(self):
        self.forwarded(ME, 6, header(from_id=types.PeerUser(77), saved_from_peer=CHANNEL, saved_from_msg_id=31))
        self.entities[SOURCE] = channel(username='canal')
        self.messages[SOURCE, 31] = SimpleNamespace(id=31)
        answer = await self.core.api_forward_origin(ME, 6, account='first')
        self.assertEqual((answer['chat']['id'], answer['message']), (SOURCE, 31))

    async def test_a_hidden_sender_shows_telegrams_notice(self):
        self.forwarded(HERE, 11, header(from_name='Alguien'))
        answer = await self.core.api_forward_origin(HERE, 11, account='first')
        self.assertEqual(answer, {'notice': forward_origin.HIDDEN, 'reason': 'hidden'})
        self.backend.resolve_chat.assert_not_awaited()

    async def test_a_private_channel_shows_that_it_is_private(self):
        self.forwarded(HERE, 12, header(from_id=CHANNEL, channel_post=9))
        # Not known to this session at all.
        answer = await self.core.api_forward_origin(HERE, 12, account='first')
        self.assertEqual(answer, {'notice': forward_origin.PRIVATE_CHANNEL, 'reason': 'private'})
        # Known, but Telegram refuses to show its messages.
        self.entities[SOURCE] = channel(left=True)
        self.messages[SOURCE, 9] = errors.ChannelPrivateError(None)
        answer = await self.core.api_forward_origin(HERE, 12, account='first')
        self.assertEqual(answer, {'notice': forward_origin.PRIVATE_CHANNEL, 'reason': 'private'})
        # A group says so as a group.
        self.entities[SOURCE] = channel(left=True, broadcast=False, megagroup=True)
        answer = await self.core.api_forward_origin(HERE, 12, account='first')
        self.assertEqual(answer['notice'], forward_origin.PRIVATE_GROUP)
        # Banned from it: Telegram's ChannelForbidden.
        self.entities[SOURCE] = types.ChannelForbidden(80, 7, 'Canal', broadcast=True)
        self.assertEqual((await self.core.api_forward_origin(HERE, 12, account='first'))['reason'], 'private')

    async def test_a_username_from_the_header_reaches_a_channel_the_session_cannot(self):
        self.forwarded(HERE, 13, header(from_id=CHANNEL, channel_post=2),
                       forward=SimpleNamespace(chat=channel(username='canal', min=True), sender=None))
        self.entities['@canal'] = channel(username='canal', left=True)
        self.messages[SOURCE, 2] = SimpleNamespace(id=2)
        answer = await self.core.api_forward_origin(HERE, 13, account='first')
        self.assertEqual((answer['chat']['id'], answer['message']), (SOURCE, 2))

    async def test_a_deleted_original_still_opens_its_channel(self):
        self.forwarded(HERE, 14, header(from_id=CHANNEL, channel_post=404))
        self.entities[SOURCE] = channel(username='canal')
        answer = await self.core.api_forward_origin(HERE, 14, account='first')
        self.assertEqual((answer['chat']['id'], answer['message']), (SOURCE, None))

    async def test_a_slow_or_broken_connection_shows_a_notice_not_an_error(self):
        # Reading the forwarded message itself: timing out or losing the connection is «not available».
        for failure in (asyncio.TimeoutError(), ConnectionError('reset')):
            self.messages[HERE, 17] = failure
            answer = await self.core.api_forward_origin(HERE, 17, account='first')
            self.assertEqual(answer['reason'], 'unavailable', failure)
        # Checking the channel post: the channel still opens, without jumping to the post.
        self.forwarded(HERE, 18, header(from_id=CHANNEL, channel_post=405))
        self.entities[SOURCE] = channel(username='canal')
        for failure in (asyncio.TimeoutError(), ConnectionError('reset')):
            self.messages[SOURCE, 405] = failure
            answer = await self.core.api_forward_origin(HERE, 18, account='first')
            self.assertEqual((answer['chat']['id'], answer['message']), (SOURCE, None), failure)

    async def test_not_forwarded_gone_or_secret_say_it_is_not_available(self):
        self.messages[HERE, 15] = SimpleNamespace(id=15, fwd_from=None)
        for peer, ident in ((HERE, 15), (HERE, 16), (-2000000000001, 1)):
            answer = await self.core.api_forward_origin(peer, ident, account='first')
            self.assertEqual(answer['reason'], 'unavailable', (peer, ident))

    async def test_the_account_changing_on_the_way_is_refused(self):
        self.forwarded(HERE, 17, header(from_id=CHANNEL, channel_post=1))

        async def switching(value):
            self.core.accounts.current = 'second'
            return resolved(channel())
        self.backend.resolve_chat = AsyncMock(side_effect=switching)
        with self.assertRaisesRegex(ValueError, 'account'):
            await self.core.api_forward_origin(HERE, 17, account='first')
        with self.assertRaisesRegex(ValueError, 'account'):
            await self.core.api_forward_origin(HERE, 17, account='first')


class Origin(TestCase):
    def test_header_rules(self):
        user = types.PeerUser(9)
        self.assertEqual(forward_origin.origin(None, HERE, ME), (None, None))
        self.assertEqual(forward_origin.origin(header(from_id=CHANNEL, channel_post=3), HERE, ME), (CHANNEL, 3))
        self.assertEqual(forward_origin.origin(header(from_id=user), HERE, ME), (user, None))
        self.assertEqual(forward_origin.origin(header(from_name='X'), HERE, ME), (None, None))
        saved = header(from_id=user, saved_from_peer=user, saved_from_msg_id=8)
        self.assertEqual(forward_origin.origin(saved, ME, ME), (user, 8))
        self.assertEqual(forward_origin.origin(saved, HERE, ME), (user, None))


def read(path):
    return (ROOT / path).read_text(encoding='utf-8')


class Interfaces(TestCase):
    def test_every_interface_opens_it_from_the_header(self):
        self.assertIn('api.forwardOrigin(', read('native/ios/App/TGConversation.swift'))
        self.assertIn('api.forwardOrigin(', read('native/android/App/TGConversation.kt'))
        for path in ('native/ios/App/TGChatView.swift', 'native/ios/App/TGModernChatView.swift'):
            self.assertIn('.tgForwardHeader(store, open: forward)', read(path), path)
            self.assertIn('conversation.openForwardOrigin(message.id', read(path), path)
        for path in ('native/android/App/TGChatView.kt', 'native/android/App/TGModernChatView.kt'):
            self.assertIn('tgForwardHeader(store, forward, menu)', read(path), path)
            self.assertIn('store.conversation.openForwardOrigin(message.id)', read(path), path)
        self.assertIn(f'store.t("{HINT}")', read('native/ios/App/TGChatExtras.swift'))
        self.assertIn(f'store.t("{HINT}")', read('native/android/App/TGChatExtras.kt'))
        web = read('src/tg_ascii_mobile/web/app.js')
        self.assertIn("api('forward_origin'", web)
        self.assertIn(f"t('{HINT}')", web)


class Texts(TestCase):
    def test_keys_are_requested_by_every_interface(self):
        self.assertIn(HINT, strings.NATIVE_LIST_KEYS)
        self.assertEqual(set(texts.KEYS), {forward_origin.HIDDEN, forward_origin.PRIVATE_CHANNEL,
                                           forward_origin.PRIVATE_GROUP, HINT})
        for path in ('src/tg_ascii_mobile/web_keys.json', 'native/ios/App/TGStore.swift', 'native/android/App/TGStore.kt'):
            self.assertIn(f'"{HINT}"', read(path), path)

    def test_translated_in_every_language(self):
        for language, words in texts.LABELS.items():
            self.assertEqual(len(words), len(texts.KEYS), language)
            self.assertTrue(all(word.strip() for word in words), language)
            self.assertEqual(len(set(words)), len(words), language)
        strings.install()
        from tg_ascii.translations import CATALOGUES
        spanish = CATALOGUES['es']
        self.assertEqual(spanish[forward_origin.HIDDEN], 'La cuenta fue ocultada por el usuario.')
        self.assertEqual(spanish[forward_origin.PRIVATE_CHANNEL], 'Este canal es privado.')
        self.assertEqual(spanish[HINT], 'Abrir el mensaje original')
        self.assertEqual(CATALOGUES['ro-MD'][HINT], CATALOGUES['ro'][HINT])
