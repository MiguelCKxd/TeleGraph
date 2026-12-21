"""5.1: what the chat screen needs from the core to show what Telegram shows."""
import asyncio
from datetime import UTC, datetime, timedelta
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, Mock, patch

from telethon.tl import types as t

from tg_ascii.backend import Chat, Message
from tg_ascii.message_tools import STYLES
from tg_ascii_mobile import message_extras, send_rules
from tg_ascii_mobile.core import (Core, code_language, first_unread, keyboard_json, newer_messages, outgoing_entities,
                                  reply_keyboard_json, text_format_ranges)
from tg_ascii_mobile.peer_style import PeerStyles

NOW = datetime(2026, 12, 18, 12, tzinfo=UTC)


def channel(**flags):
    return t.Channel(id=5, title='Python News', photo=t.ChatPhotoEmpty(), date=NOW, **flags)


def rights(**flags):
    return t.ChatBannedRights(until_date=flags.pop('until_date', None), **flags)


def message(ident, out=False, **fields):
    return Message(ident, 'Ana', fields.pop('text', 'hola'), '12:00', out, date=NOW, **fields)


class CodeBlocks(unittest.TestCase):
    def test_incoming_code_blocks_keep_their_language_in_utf16_ranges(self):
        text = '😀 hi\nprint(1)'
        entities = [t.MessageEntityBold(3, 2), t.MessageEntityPre(6, 8, 'python')]
        ranges = text_format_ranges(text, entities)
        self.assertIn([3, 5, 'bold', ''], ranges)
        self.assertIn([6, 14, 'pre', 'python'], ranges)
        self.assertEqual(text_format_ranges('x = 1', [t.MessageEntityPre(0, 5, '')]), [[0, 5, 'pre', '']])

    def test_outgoing_code_blocks_become_pre_entities(self):
        entities = outgoing_entities('code\nbold', [[0, 4, 'pre', 'js'], [5, 9, 'bold', '']])
        self.assertEqual([type(item) for item in entities], [t.MessageEntityPre, t.MessageEntityBold])
        self.assertEqual((entities[0].offset, entities[0].length, entities[0].language), (0, 4, 'js'))
        with self.assertRaises(ValueError):  # nothing may overlap a code block, as with inline code
            outgoing_entities('code here', [[0, 9, 'pre', ''], [0, 4, 'bold', '']])

    def test_sending_falls_back_to_inline_code_while_the_shared_core_lacks_blocks(self):
        formats, _ = Core.outgoing_format('a = 1', [[0, 5, 'pre', 'python']], ())
        self.assertEqual(formats, [[0, 5, 'pre', 'python']] if 'pre' in STYLES else [[0, 5, 'code', '']])
        kept, _ = Core.outgoing_format('a = 1', [[0, 5, 'pre', 'python']], (), keep_pre=True)
        self.assertEqual(kept, [[0, 5, 'pre', 'python']])

    def test_language_is_one_short_word(self):
        self.assertEqual(code_language(' c++ '), 'c++')
        self.assertEqual(code_language('two words'), '')
        self.assertEqual(len(code_language('x' * 99)), 32)


class EditKeepsFormatting(IsolatedAsyncioTestCase):
    def core(self):
        return SimpleNamespace(backend=Mock(), account='owner', outgoing_format=Core.outgoing_format, _action=AsyncMock())

    async def test_the_new_text_keeps_the_formatting_sent_with_it(self):
        core = self.core()
        await Core.api_edit(core, 201, 7, 'Hola mundo\nx = 1', custom=[],
                            formats=[[0, 4, 'bold', ''], [5, 10, 'link', 'https://example.org'], [11, 16, 'pre', 'py']])
        entities = core.backend.edit_existing.call_args.kwargs['entities']
        self.assertEqual([type(item) for item in entities], [t.MessageEntityBold, t.MessageEntityTextUrl, t.MessageEntityPre])
        self.assertEqual(entities[2].language, 'py')

    async def test_empty_formats_remove_every_style(self):
        core = self.core()
        await Core.api_edit(core, 201, 7, 'plain', formats=[])
        core.backend.edit_existing.assert_called_with(201, 7, 'plain', entities=[])

    async def test_without_formats_older_apps_edit_as_before(self):
        core = self.core()
        await Core.api_edit(core, 201, 7, 'plain')
        core.backend.edit_existing.assert_called_with(201, 7, 'plain')

    async def test_invalid_formatting_is_refused_before_editing(self):
        core = self.core()
        for formats in ([[0, 99, 'bold', '']], [[0, 2, 'blink', '']], [[0, 4, 'bold', ''], [2, 6, 'italic', '']]):
            with self.assertRaises(ValueError):
                await Core.api_edit(core, 201, 7, 'abcdefgh', formats=formats)
        core.backend.edit_existing.assert_not_called()



class MessageExtras(unittest.TestCase):
    def test_forward_views_signature_bot_and_quote_come_from_what_telegram_sent(self):
        bot = t.User(9, username='gif', bot=True)
        raw = t.Message(id=1, peer_id=t.PeerChannel(5), date=NOW, message='x', views=10432, post_author='Ana',
                        fwd_from=t.MessageFwdHeader(date=NOW, from_id=t.PeerChannel(7)), via_bot_id=9,
                        reply_to=t.MessageReplyHeader(reply_to_msg_id=3, quote_text='see  you\nat eight'))
        raw._forward = SimpleNamespace(chat=channel(), sender=None)
        raw._via_bot = bot
        self.assertEqual(message_extras.extras(SimpleNamespace(), raw), {
            'forward_from': 'Python News', 'views': 10432, 'post_author': 'Ana', 'via_bot': 'gif',
            'reply_quote': 'see you at eight'})

    def test_hidden_or_unresolved_senders_still_have_a_name(self):
        hidden = t.Message(id=1, peer_id=t.PeerUser(2), date=NOW, message='x',
                           fwd_from=t.MessageFwdHeader(date=NOW, from_name='Hidden Person'))
        self.assertEqual(message_extras.extras(SimpleNamespace(), hidden), {'forward_from': 'Hidden Person'})
        cached = t.Message(id=1, peer_id=t.PeerUser(2), date=NOW, message='x',
                           fwd_from=t.MessageFwdHeader(date=NOW, from_id=t.PeerUser(44)))
        self.assertEqual(message_extras.extras(SimpleNamespace(names={44: 'Eva'}), cached), {'forward_from': 'Eva'})
        plain = t.Message(id=1, peer_id=t.PeerUser(2), date=NOW, message='x', via_bot_id=9)
        self.assertEqual(message_extras.extras(SimpleNamespace(), plain), {})  # bot unknown: omitted

    def test_the_wrapped_conversion_keeps_them_on_the_message(self):
        class Backend:
            def message(self, msg):
                return message(msg.id, forwarded=True)
        message_extras.install(Backend)
        message_extras.install(Backend)  # once
        raw = t.Message(id=4, peer_id=t.PeerUser(2), date=NOW, message='x', views=3,
                        fwd_from=t.MessageFwdHeader(date=NOW, from_name='Hidden'))
        item = Backend().message(raw)
        self.assertEqual(message_extras.of(item), {'forward_from': 'Hidden', 'views': 3})
        self.assertEqual(message_extras.of(message(5)), {})


class ReplyKeyboards(unittest.TestCase):
    def markup(self, **flags):
        return t.ReplyKeyboardMarkup([t.KeyboardButtonRow([t.KeyboardButton('Yes', t.ButtonTypeDefault()), t.KeyboardButton('No', t.ButtonTypeDefault())]),
                                      t.KeyboardButtonRow([t.KeyboardButton('Phone', t.ButtonTypeRequestPhone())])], **flags)

    def test_reply_keyboards_come_apart_from_the_buttons_under_the_message(self):
        markup = self.markup(resize=True, single_use=True, placeholder='Pick one')
        data = reply_keyboard_json(message(1, reply_markup=markup))['reply_keyboard']
        self.assertEqual([[button['text'] for button in row] for row in data['rows']], [['Yes', 'No'], ['Phone']])
        self.assertEqual([data['rows'][0][1][key] for key in ('kind', 'row', 'column', 'supported')], ['text', 0, 1, True])
        self.assertEqual(data['rows'][0][0]['signature'], bytes(t.KeyboardButton('Yes', t.ButtonTypeDefault())).hex())
        self.assertEqual((data['resize'], data['single_use'], data['persistent'], data['placeholder']),
                         (True, True, False, 'Pick one'))
        self.assertIsNone(keyboard_json(markup))  # older apps keep drawing nothing for it

    def test_hide_force_reply_and_selective_keyboards(self):
        self.assertEqual(reply_keyboard_json(message(1, reply_markup=t.ReplyKeyboardHide())),
                         {'reply_keyboard': {'hide': True}})
        self.assertEqual(reply_keyboard_json(message(1, reply_markup=t.ReplyKeyboardForceReply(placeholder='Name?'))),
                         {'reply_keyboard': {'force_reply': True, 'placeholder': 'Name?'}})
        self.assertEqual(reply_keyboard_json(message(1, reply_markup=self.markup(), keyboard_applicable=False)), {})
        inline = t.ReplyInlineMarkup([t.KeyboardButtonRow([t.KeyboardButton('Go', t.InlineButtonTypeCallback(b'1'))])])
        self.assertEqual(reply_keyboard_json(message(1, reply_markup=inline)), {})
        self.assertEqual(reply_keyboard_json(message(1)), {})


class SendRules(unittest.TestCase):
    def check(self, entity, can_send, restriction='', full=None):
        rules = send_rules.rules(entity, full, now=NOW.timestamp())
        self.assertEqual((rules['can_send'], rules['send_restriction']), (can_send, restriction))
        return rules

    def test_channels_need_the_right_to_post(self):
        self.check(channel(broadcast=True), False, send_rules.CHANNEL)
        self.check(channel(broadcast=True, creator=True), True)
        self.check(channel(broadcast=True, admin_rights=t.ChatAdminRights(post_messages=True)), True)
        self.check(channel(broadcast=True, admin_rights=t.ChatAdminRights(edit_messages=True)), False, send_rules.CHANNEL)
        self.check(channel(broadcast=True, left=True), False)  # «Join» instead

    def test_groups_follow_their_restrictions_and_admins_are_above_them(self):
        closed = rights(send_messages=True)
        self.check(channel(megagroup=True, default_banned_rights=closed), False, send_rules.GROUP)
        self.check(channel(megagroup=True, banned_rights=closed), False, send_rules.RESTRICTED)
        self.check(channel(megagroup=True, banned_rights=rights(send_messages=True, until_date=NOW - timedelta(1))), True)
        self.check(channel(megagroup=True, default_banned_rights=closed, admin_rights=t.ChatAdminRights()), True)
        self.check(t.Chat(3, 'Old', t.ChatPhotoEmpty(), 4, NOW, 1, default_banned_rights=closed), False, send_rules.GROUP)
        self.check(t.Chat(3, 'Old', t.ChatPhotoEmpty(), 4, NOW, 1, deactivated=True), False, send_rules.UNAVAILABLE)
        self.check(channel(megagroup=True, gigagroup=True), False, send_rules.GROUP)

    def test_private_chats_and_unknown_chats_can_write(self):
        self.check(t.User(8, first_name='Eva'), True)
        self.check(t.User(8, deleted=True), False, send_rules.UNAVAILABLE)
        self.check(None, True)

    def test_slow_mode_reads_the_full_record_only_where_it_applies(self):
        group = channel(megagroup=True, slowmode_enabled=True)
        self.assertTrue(send_rules.needs_full(group))
        self.assertFalse(send_rules.needs_full(channel(megagroup=True, slowmode_enabled=True, creator=True)))
        self.assertFalse(send_rules.needs_full(channel(megagroup=True)))
        full = SimpleNamespace(slowmode_seconds=30, slowmode_next_send_date=NOW + timedelta(seconds=12))
        rules = self.check(group, True, full=full)
        self.assertEqual((rules['slow_mode'], rules['slow_mode_until']), (30, int(NOW.timestamp()) + 12))
        self.assertEqual(self.check(group, True)['slow_mode'], 0)

    def test_every_restriction_is_translated(self):
        from tg_ascii_mobile.translations_mobile_51_send import KEYS, LABELS
        self.assertEqual(KEYS, send_rules.KEYS)
        self.assertTrue(all(len(words) == len(send_rules.KEYS) for words in LABELS.values()))
        self.assertEqual(LABELS['es'][0], 'Solo los administradores pueden publicar en este canal.')


class Header(IsolatedAsyncioTestCase):
    def core(self, entity, full=None):
        client = AsyncMock(return_value=SimpleNamespace(full_chat=full))
        backend = SimpleNamespace(client=client, chat_header=AsyncMock(return_value={'status': '', 'activity_entity': entity}))
        core = SimpleNamespace(account='owner', backend=backend, locked=False, prefs=None, text=lambda value: value,
                               emit=Mock())
        core.send_rules = lambda *args: Core.send_rules(core, *args)
        core.open_send_rules = lambda *args: Core.open_send_rules(core, *args)
        return core

    async def test_the_header_says_whether_one_can_write(self):
        core = self.core(channel(broadcast=True))
        await Core.refresh_header(core, -1005)
        data = core.emit.call_args.args[1]
        self.assertEqual({key: data[key] for key in ('can_send', 'send_restriction', 'slow_mode', 'can_join')},
                         {'can_send': False, 'send_restriction': send_rules.CHANNEL, 'slow_mode': 0, 'can_join': False})
        core.backend.client.assert_not_called()  # no full record needed
        self.assertEqual(core.open_send_rules(-1005, None),
                         {'can_send': False, 'send_restriction': send_rules.CHANNEL, 'slow_mode': 0})

    async def test_slow_mode_is_read_once_per_opening(self):
        full = SimpleNamespace(slowmode_seconds=60, slowmode_next_send_date=None)
        core = self.core(channel(megagroup=True, slowmode_enabled=True), full)
        await Core.refresh_header(core, -1005)
        self.assertEqual(core.emit.call_args.args[1]['slow_mode'], 60)
        self.assertEqual(core.backend.client.await_count, 1)
        core.backend.client.side_effect = ConnectionError
        await Core.refresh_header(core, -1005)
        self.assertEqual(core.emit.call_args.args[1]['slow_mode'], 0)  # the composer is never lost for it
        self.assertTrue(core.emit.call_args.args[1]['can_send'])

    def test_an_opening_without_a_header_yet_uses_the_chat_entity(self):
        core = self.core(None)
        rules = core.open_send_rules(-1005, Chat(-1005, 'News', kind='channel', entity=channel(broadcast=True)))
        self.assertEqual(rules['send_restriction'], send_rules.CHANNEL)
        self.assertTrue(core.open_send_rules(9, None)['can_send'])


class Unread(unittest.TestCase):
    def test_first_unread_is_found_from_where_reading_stopped(self):
        page = [message(10), message(11, out=True), message(12), message(13)]
        self.assertEqual(first_unread(page, 2, 11), 12)
        self.assertEqual(first_unread(page, 1, 12), 13)
        self.assertIsNone(first_unread(page, 0, 11))
        self.assertIsNone(first_unread(page, 9, 20))  # the count is stale: nothing newer here
        self.assertIsNone(first_unread(page[2:], 9, 5))  # the first unread one is older than this page
        self.assertEqual(first_unread(page[2:], 2, 5), 12)  # …unless the page holds every unread one
        self.assertEqual(first_unread(page, 2), 12)  # without the read mark: the last «unread» incoming ones
        self.assertIsNone(first_unread(page, 5))

    def core(self):
        core = SimpleNamespace(account='owner', backend=SimpleNamespace())
        for name in ('open_unread', 'unread_after_open', 'note_read_inbox'):
            setattr(core, name, getattr(Core, name).__get__(core))
        return core

    def test_the_opening_and_its_first_history_say_where_reading_stopped(self):
        core = self.core()
        core.note_read_inbox(7, 11)
        chat = Chat(7, 'Ana', unread=2)
        self.assertEqual(core.open_unread(7, chat, [message(10)]),
                         {'unread': 2, 'read_inbox_max_id': 11, 'first_unread': None, 'unread_above': True})
        fresh = [message(10), message(11), message(12), message(13)]
        self.assertEqual(core.unread_after_open(7, fresh),
                         {'unread': 2, 'read_inbox_max_id': 11, 'first_unread': 12, 'unread_above': False})
        self.assertEqual(core.unread_after_open(7, fresh), {})  # only once
        core.note_read_inbox(7, 13)
        core.note_read_inbox(7, 12)  # never backwards
        self.assertEqual(core.open_unread(7, Chat(7, 'Ana'), fresh),
                         {'unread': 0, 'read_inbox_max_id': 13, 'first_unread': None, 'unread_above': False})
        self.assertEqual(core.unread_after_open(7, fresh), {})

    def test_another_account_does_not_take_the_boundary(self):
        core = self.core()
        core.open_unread(7, Chat(7, 'Ana', unread=1), [])
        core.account = 'other'
        self.assertEqual(core.unread_after_open(7, [message(1)]), {})


class OpenAnswer(IsolatedAsyncioTestCase):
    async def test_the_opening_answer_carries_unread_and_sending_state(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        env = patch.dict(os.environ)
        env.start()
        self.addCleanup(env.stop)
        core = Core(folder.name, 'iOS')
        core.loop.close()
        core.loop = asyncio.get_running_loop()
        core.emit = Mock()
        core.chats = [Chat(-1005, 'News', unread=3, kind='channel', entity=channel(broadcast=True))]
        core.histories[-1005] = [message(1), message(2), message(3)]
        answer = await core.api_open(-1005)
        self.assertEqual({key: answer[key] for key in ('unread', 'read_inbox_max_id', 'first_unread', 'can_send')},
                         {'unread': 3, 'read_inbox_max_id': None, 'first_unread': 1, 'can_send': False})
        self.assertEqual(core.chats[0].unread, 0)


class Newer(IsolatedAsyncioTestCase):
    async def test_telegram_is_asked_for_the_messages_after_an_id_oldest_first(self):
        raws = [t.Message(id=ident, peer_id=t.PeerUser(7), date=NOW, message=str(ident), out=ident == 22)
                for ident in (21, 22)]
        backend = SimpleNamespace(client=SimpleNamespace(get_messages=AsyncMock(return_value=list(reversed(raws)))),
                                  resolve_missing_senders=AsyncMock(), read_max={7: 22},
                                  message=lambda raw: message(raw.id, out=raw.out))
        page = await newer_messages(backend, 7, 20, 61)
        self.assertEqual([item.id for item in page], [21, 22])
        self.assertTrue(page[1].read)
        backend.client.get_messages.assert_awaited_with(7, limit=61, min_id=20, reverse=True)

    async def test_reading_forward_joins_the_chat_copy_and_says_when_it_reached_the_end(self):
        async def page(request):
            return await request
        core = SimpleNamespace(account='owner', backend=Mock(), locked=False, histories={7: [message(19), message(20)]},
                               history_page=lambda peer, request: page(request),
                               peer_styles=SimpleNamespace(rows=lambda core, peer, items: [item.id for item in items]),
                               translation_state=lambda peer, items: {})
        core.check_active_account = lambda account: Core.check_active_account(core, account)
        found = AsyncMock(return_value=[message(21), message(22), message(23)])
        with patch('tg_ascii_mobile.core.newer_messages', found):
            answer = await Core.api_newer(core, 7, 20, limit=2)
            self.assertEqual(answer, {'messages': [21, 22], 'more': True})
            self.assertEqual(found.await_args.args[1:], (7, 20, 3))
            self.assertEqual([item.id for item in core.histories[7]], [19, 20, 21, 22])
            found.return_value = [message(23)]
            self.assertEqual(await Core.api_newer(core, 7, 22), {'messages': [23], 'more': False})
            found.return_value = [message(31)]
            await Core.api_newer(core, 7, 30)  # not continuous with the copy: it stays as it is
            self.assertEqual([item.id for item in core.histories[7]], [19, 20, 21, 22, 23])


class ReplyPreview(unittest.TestCase):
    def test_a_reply_header_carries_the_original_words_and_kind(self):
        core = SimpleNamespace(text=lambda value: value)
        header = PeerStyles()._header(core, message(3, text='[Photo]', raw_text='  see you\n at   eight ',
                                                    media_kind='image'))
        self.assertEqual((header['reply_text'], header['reply_kind']), ('see you at eight', 'image'))
        header = PeerStyles()._header(core, message(3, raw_text='x' * 500))
        self.assertEqual(len(header['reply_text']), 120)
        self.assertNotIn('reply_kind', header)
        self.assertNotIn('reply_text', PeerStyles()._header(core, message(3, raw_text='', media_kind='sticker')))


class MessageJson(IsolatedAsyncioTestCase):
    async def test_new_fields_reach_the_message_json(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        env = patch.dict(os.environ)
        env.start()
        self.addCleanup(env.stop)
        core = Core(folder.name, 'iOS')
        core.loop.close()
        item = message(8, forwarded=True, reply_markup=t.ReplyKeyboardHide())
        item.chat_extras = {'forward_from': 'Python News', 'views': 5}
        data = core.message_json(item)
        self.assertEqual((data['forward_from'], data['views'], data['forwarded']), ('Python News', 5, True))
        self.assertEqual(data['reply_keyboard'], {'hide': True})
        self.assertEqual(data['date'], NOW.timestamp())
        self.assertNotIn('post_author', data)



class ChatList(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        env = patch.dict(os.environ)
        env.start()
        self.addCleanup(env.stop)
        self.core = core = Core(folder.name, 'iOS')
        core.loop.close()
        core.loop = asyncio.get_running_loop()
        core.accounts = SimpleNamespace(current='one', services={'one': SimpleNamespace(backend=SimpleNamespace())})
        core.emit_event = Mock()

    def test_message_facts_give_the_short_name_and_the_mention(self):
        raw = t.Message(id=1, peer_id=t.PeerChannel(5), date=NOW, message='x', mentioned=True)
        raw._sender = t.User(8, first_name='Ana', last_name='García')
        self.assertEqual(message_extras.list_facts(raw), {'author': 'Ana', 'mentioned': True})
        raw._sender = channel()
        self.assertEqual(message_extras.list_facts(SimpleNamespace(sender=channel())), {'author': 'Python News'})

    def test_statistics_require_server_permission_and_a_statistics_dc(self):
        from tg_ascii.capability_cache import remember
        chat = Chat(-1000000000005, 'Group', kind='group', entity=channel(megagroup=True, creator=True))
        self.assertTrue(self.core.chat_json(chat)['can_admin'])
        self.assertFalse(self.core.chat_json(chat)['can_view_stats'])
        for allowed, dc, shown in [(True, None, False), (True, 4, True), (False, 4, False)]:
            remember(self.core.backend, chat.entity, SimpleNamespace(can_view_stats=allowed, stats_dc=dc))
            self.assertEqual(self.core.chat_json(chat)['can_view_stats'], shown)

    def test_rows_show_the_author_badges_and_marks(self):
        core = self.core
        group = Chat(-1005, 'Club', kind='group', entity=channel(megagroup=True, verified=True))
        person = Chat(8, 'Eva', entity=t.User(8, first_name='Eva', scam=True))
        core.chats = [group, person]
        item = message(3)
        item.list_facts = {'author': 'Ana'}
        core.remember_preview(-1005, item)
        core.remember_preview(8, message(4))
        core.dialog_badges()[-1005] = (2, 1)
        row = core.chat_json(group)
        self.assertEqual({key: row[key] for key in ('author', 'mentions', 'reactions', 'verified', 'scam', 'fake')},
                         {'author': 'Ana', 'mentions': 2, 'reactions': 1, 'verified': True, 'scam': False, 'fake': False})
        other = core.chat_json(person)
        self.assertEqual((other['author'], other['mentions'], other['scam']), (None, 0, True))  # private: no author
        core.remember_preview(-1005, message(5, out=True))
        self.assertIsNone(core.chat_json(group)['author'])  # one's own message
        core.remember_preview(-1005, message(6, service=True))
        self.assertIsNone(core.chat_json(group)['author'])
        core.remember_preview(-1005, message(7))
        self.assertEqual(core.chat_json(group)['author'], 'Ana')  # the converted sender's name without facts

    async def test_reading_history_preserves_independent_mention_and_reaction_counts(self):
        core = self.core
        core.chats = [Chat(-1005, 'Club', unread=3, kind='group', entity=channel(megagroup=True))]
        core.dialog_badges()[-1005] = (1, 4)
        core.accounts.services['two'] = SimpleNamespace(backend=SimpleNamespace())
        core.accounts.current = 'two'
        self.assertEqual(core.dialog_badges(), {})
        core.accounts.current = 'one'
        core.backend.mark_read = AsyncMock()
        core.histories[-1005] = [message(1)]
        with patch.object(Core, 'refresh_history', AsyncMock()), patch.object(Core, 'refresh_header', AsyncMock()):
            await core.api_open(-1005, read=False)
            self.assertEqual(core.dialog_badges(), {-1005: (1, 4)})  # a preview reads nothing
            await core.api_read(-1005)
        self.assertEqual(core.dialog_badges(), {-1005: (1, 4)})

    def test_the_archive_summary_follows_the_list(self):
        core = self.core
        core.stage = 'ready'
        core.chats = [Chat(1, 'A', unread=2, archived=True, muted=True), Chat(2, 'B', archived=True),
                      Chat(3, 'C', unread=5)]
        self.assertEqual(core.archived_unread(), {'chats': 1, 'unmuted': False, 'total': 2})
        core.emit('chats', [])
        self.assertEqual([call.args for call in core.emit_event.call_args_list],
                         [('chats', []), ('archived_unread', {'chats': 1, 'unmuted': False, 'total': 2})])
        core.emit_event.reset_mock()
        core.emit('chat', {'id': 3})
        self.assertEqual([call.args[0] for call in core.emit_event.call_args_list], ['chat'])  # unchanged: not repeated
        core.chats[1].unread_mark = True
        core.emit('chat_patch', {'id': 2})
        self.assertEqual(core.emit_event.call_args_list[-1].args, ('archived_unread', {'chats': 2, 'unmuted': True, 'total': 2}))


class ChatListLoad(IsolatedAsyncioTestCase):
    async def test_the_list_load_keeps_badges_authors_and_read_marks_without_more_requests(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        env = patch.dict(os.environ)
        env.start()
        self.addCleanup(env.stop)
        core = Core(folder.name, 'iOS')
        core.loop.close()
        core.loop = asyncio.get_running_loop()
        core.emit_event = Mock()
        last = t.Message(id=40, peer_id=t.PeerChannel(5), date=NOW, message='hola')
        dialogs = [SimpleNamespace(id=-1005, message=last, dialog=SimpleNamespace(
            read_inbox_max_id=38, unread_mentions_count=2, unread_reactions_count=0))]

        async def iter_dialogs(*args, **kwargs):
            for item in dialogs:
                yield item

        class Backend:
            def __init__(self):
                self.client = SimpleNamespace(iter_dialogs=iter_dialogs, request=AsyncMock())

            def message(self, raw):
                item = message(raw.id)
                item.list_facts = {'author': 'Ana'}
                return item

            async def chats(self):
                async for _ in self.client.iter_dialogs():
                    pass
                return [Chat(-1005, 'Club', unread=2, kind='group', entity=channel(megagroup=True))]
        backend = Backend()
        core.accounts = SimpleNamespace(current='one', services={'one': SimpleNamespace(backend=backend)})
        await core._refresh_chats(backend)
        row = core.chat_json(core.chats[0])
        self.assertEqual((row['author'], row['mentions'], row['reactions']), ('Ana', 2, 0))
        self.assertEqual(backend.read_inbox, {-1005: 38})
        backend.client.request.assert_not_called()


def voice_document(waveform=None, voice=True):
    return t.Document(id=1, access_hash=2, file_reference=b'', date=NOW, mime_type='audio/ogg', size=10, dc_id=2,
                      attributes=[t.DocumentAttributeAudio(duration=3, voice=voice, waveform=waveform)])


def mp4(path, width, height, matrix=(1, 0, 0, 1)):
    """A minimal MP4 with one video track whose tkhd says its size and rotation."""
    import struct
    a, b, c, d = (value << 16 for value in matrix)
    tkhd = (bytes(4) + bytes(36) + struct.pack('>9i', a, b, 0, c, d, 0, 0, 0, 1 << 30)
            + struct.pack('>II', width << 16, height << 16))
    box = lambda kind, body: struct.pack('>I', 8 + len(body)) + kind + body
    path.write_bytes(box(b'ftyp', b'isom') + box(b'moov', box(b'trak', box(b'tkhd', tkhd))))
    return path


class PendingMedia(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def item(self, paths, **fields):
        from tg_ascii.outbox import Pending
        return Pending(account='one', peer=7, paths=[str(path) for path in paths], **fields)

    def test_each_file_says_its_key_kind_and_shown_size(self):
        from PIL import Image
        photo = self.folder / 'a1-photo.jpg'
        exif = Image.Exif()
        exif[0x0112] = 6  # taken sideways: shown 300 wide, 400 high
        Image.new('RGB', (400, 300)).save(photo, exif=exif)
        portrait = mp4(self.folder / 'b2-clip.mp4', 1920, 1080, (0, 1, -1, 0))
        landscape = mp4(self.folder / 'c3-clip.mov', 1280, 720)
        paper = self.folder / 'd4-notes.pdf'
        paper.write_bytes(b'%PDF-1.4')
        data = Core.outbox_media(self.item([photo, portrait, landscape, paper]))
        self.assertEqual([(item['key'], item['kind'], item['w'], item['h']) for item in data['media']],
                         [('a1-photo.jpg', 'photo', 300, 400), ('b2-clip.mp4', 'video', 1080, 1920),
                          ('c3-clip.mov', 'video', 1280, 720), ('d4-notes.pdf', 'file', 0, 0)])
        self.assertEqual(data['total'], sum(item['size'] for item in data['media']))
        self.assertEqual((data['progress'], data['sent']), (-1, 0))

    def test_the_upload_reports_its_bytes(self):
        paper = self.folder / 'e5-big.bin'
        paper.write_bytes(bytes(1000))
        item = self.item([paper], state='sending')
        item.progress = 40
        self.assertEqual({key: Core.outbox_media(item)[key] for key in ('progress', 'sent', 'total')},
                         {'progress': 40, 'sent': 400, 'total': 1000})
        item.state = 'failed'  # a failed send shows no ring
        self.assertEqual(Core.outbox_media(item)['progress'], -1)

    def test_voice_and_round_messages_and_a_missing_file(self):
        from tg_ascii_mobile.video_notes import VIDEO_NOTE
        voice = self.folder / 'f6-voice.ogg'
        voice.write_bytes(b'OggS')
        self.assertEqual(Core.outbox_media(self.item([voice], voice=2.0))['media'][0]['kind'], 'voice')
        round_video = mp4(self.folder / 'g7-round.mp4', 384, 384)
        media = Core.outbox_media(self.item([round_video], photo_quality=VIDEO_NOTE))['media'][0]
        self.assertEqual((media['kind'], media['w'], media['h']), ('round', 384, 384))
        gone = Core.outbox_media(self.item([self.folder / 'h8-gone.jpg']))['media'][0]
        self.assertEqual(gone, {'key': 'h8-gone.jpg', 'kind': 'photo', 'w': 0, 'h': 0, 'size': 0})

    def test_upload_steps_do_not_repaint_the_chat_row(self):
        item = SimpleNamespace(key=1, state='sending', error='')
        core = SimpleNamespace(account='one', emit=Mock(), patch_chat=Mock(),
                               outbox_items=lambda account, peer: {'items': [dict(vars(item))]})
        for _ in range(3):
            Core.outbox_changed(core, 'one', 7)
        self.assertEqual((core.emit.call_count, core.patch_chat.call_count), (3, 1))
        item.state = 'failed'
        Core.outbox_changed(core, 'one', 7)
        self.assertEqual(core.patch_chat.call_count, 2)


class VoiceMessages(IsolatedAsyncioTestCase):
    def test_the_waveform_is_decoded_to_levels(self):
        from telethon.utils import encode_waveform
        from tg_ascii_mobile.core import audio_json, waveform_json
        levels = bytes([0, 31, 16, 8] * 25)
        voice = message(1, media_kind='audio', media=t.MessageMediaDocument(document=voice_document(encode_waveform(levels))))
        self.assertEqual(audio_json(voice)['waveform'], list(levels))
        song = message(2, media_kind='audio', media=t.MessageMediaDocument(document=voice_document(b'x', voice=False)))
        self.assertNotIn('waveform', audio_json(song))
        self.assertEqual(waveform_json(None), [])
        self.assertEqual(waveform_json(b''), [])

    def test_only_an_unplayed_voice_or_round_message_has_the_dot(self):
        def raw(media, **fields):
            return t.Message(id=3, peer_id=t.PeerUser(7), date=NOW, message='', media=media, **fields)
        voice = t.MessageMediaDocument(document=voice_document())
        self.assertTrue(message_extras.extras(None, raw(voice, media_unread=True))['media_unread'])
        self.assertNotIn('media_unread', message_extras.extras(None, raw(voice, media_unread=False)))
        self.assertNotIn('media_unread', message_extras.extras(None, raw(None, media_unread=True)))  # a mention

    async def test_playing_clears_the_dot_once_and_tells_telegram(self):
        played = message(4, media_kind='audio')
        played.chat_extras = {'media_unread': True, 'views': 3}
        mine = message(5, out=True, media_kind='audio')
        mine.chat_extras = {'media_unread': True}
        core = SimpleNamespace(account='one', backend=SimpleNamespace(), histories={7: [played, mine]},
                               open_discussion=None, discussion_messages={}, emit=Mock(),
                               peer_styles=SimpleNamespace(rows=lambda core, peer, items: [item.id for item in items]))
        core.check_active_account = lambda account: Core.check_active_account(core, account)
        mark = AsyncMock()
        with patch('tg_ascii_mobile.core.mark_contents_read', mark):
            self.assertEqual(await Core.api_played(core, 7, 4), {'played': True})
            self.assertEqual(await Core.api_played(core, 7, 4), {'played': False})
            self.assertEqual(await Core.api_played(core, 7, 5), {'played': False})  # one's own: no dot to clear
        self.assertEqual(played.chat_extras, {'views': 3})
        core.emit.assert_called_once_with('edit', {'peer': 7, 'message': 4})
        mark.assert_awaited_once_with(core.backend, 7, 4)


class LinkPreviewPhoto(unittest.TestCase):
    def test_the_card_knows_the_photo_size(self):
        photo = t.Photo(id=1, access_hash=2, file_reference=b'', date=NOW, dc_id=2,
                        sizes=[t.PhotoSize('m', 320, 180, 10), t.PhotoSize('x', 1280, 720, 99)])
        page = SimpleNamespace(url='https://example.test', site_name='', title='', description='', photo=photo)
        card = Core.webpage_json(SimpleNamespace(text=lambda value: value), page)
        self.assertEqual((card['w'], card['h']), (1280, 720))
        page.photo = None
        self.assertEqual(Core.webpage_json(SimpleNamespace(text=lambda value: value), page)['w'], 0)


class HeaderFallback(IsolatedAsyncioTestCase):
    def core(self, chats, backend):
        core = SimpleNamespace(account='owner', backend=backend, locked=False, prefs=None, stage='ready',
                               text=lambda value: value, emit=Mock(), chats=chats)
        for name in ('send_rules', 'open_send_rules', 'header_fallback'):
            setattr(core, name, getattr(Core, name).__get__(core))
        return core

    async def test_a_failed_header_still_says_what_is_known(self):
        backend = SimpleNamespace(chat_header=AsyncMock(side_effect=ConnectionError))
        news = Chat(-1005, 'News', kind='channel', entity=channel(broadcast=True))
        core = self.core([news], backend)
        await Core.refresh_header(core, -1005)
        data = core.emit.call_args.args[1]
        self.assertEqual(core.emit.call_args.args[0], 'header')
        self.assertTrue(data['fallback'])
        self.assertTrue(data['status'])
        self.assertEqual((data['can_send'], data['send_restriction'], data['slow_mode_until']),
                         (False, send_rules.CHANNEL, 0))

    async def test_without_a_connection_and_for_an_unknown_chat(self):
        person = Chat(7, 'Ana', entity=t.User(id=7, first_name='Ana', status=t.UserStatusRecently()))
        core = self.core([person], None)
        await Core.refresh_header(core, 7)
        data = core.emit.call_args.args[1]
        self.assertTrue(data['status'] and data['can_send'] and data['fallback'])
        core.locked = True
        core.emit.reset_mock()
        await Core.refresh_header(core, 7)
        core.emit.assert_not_called()  # a locked app shows nothing
        core.locked = False
        self.assertEqual(core.header_fallback(99)['status'], '')
        group = Chat(-9, 'Club', kind='group')
        core.chats.append(group)
        self.assertTrue(core.header_fallback(-9)['status'])

    async def test_a_superseded_query_sends_nothing(self):
        gate = asyncio.Event()

        async def header(peer):
            await gate.wait()
            raise ConnectionError
        core = self.core([], SimpleNamespace(chat_header=header))
        first = asyncio.create_task(Core.refresh_header(core, 7))
        await asyncio.sleep(0)
        core._header_requests[('owner', 7)] = object()  # a newer query took over
        gate.set()
        await first
        core.emit.assert_not_called()


class UnreadAbove(IsolatedAsyncioTestCase):
    def core(self, backend):
        async def page(peer, request):
            return await request
        core = SimpleNamespace(account='owner', backend=backend, locked=False, histories={}, chats=[],
                               history_page=page, translation_state=lambda peer, items: {},
                               peer_styles=SimpleNamespace(rows=lambda core, peer, items: [item.id for item in items]))
        for name in ('open_unread', 'unread_after_open', 'note_read_inbox', 'learn_read_inbox', 'check_active_account',
                     'check_backend_context'):
            setattr(core, name, getattr(Core, name).__get__(core))
        return core

    async def test_an_opening_whose_unread_messages_begin_earlier_opens_there(self):
        backend = SimpleNamespace(older_messages=AsyncMock(return_value=[message(ident) for ident in range(1, 31)]))
        core = self.core(backend)
        core.note_read_inbox(7, 30)
        newest = [message(ident) for ident in range(200, 260)]
        self.assertTrue(core.open_unread(7, Chat(7, 'Ana', unread=150), newest)['unread_above'])
        core.note_read_inbox(7, 259)  # the opening marks the chat as read
        after = AsyncMock(return_value=[message(ident) for ident in range(31, 72)])
        with patch('tg_ascii_mobile.core.newer_messages', after):
            answer = await Core.api_unread(core, 7, limit=40)
        self.assertEqual(answer['messages'], list(range(11, 71)))  # 20 read ones, then 40 unread ones
        self.assertEqual((answer['first_unread'], answer['read_inbox_max_id'], answer['unread'], answer['more']),
                         (31, 30, 150, True))
        backend.older_messages.assert_awaited_with(7, 31)
        self.assertEqual(after.await_args.args[1:], (7, 30, 41))
        self.assertEqual([item.id for item in core.histories[7]], list(range(11, 71)))

    async def test_an_unknown_mark_is_asked_before_the_opening_reads_the_chat(self):
        backend = SimpleNamespace(older_messages=AsyncMock(return_value=[]))
        core = self.core(backend)
        core.open_unread(7, Chat(7, 'Ana', unread=5), [])
        with patch('tg_ascii_mobile.core.read_inbox_of', AsyncMock(return_value=0)) as ask:
            await core.learn_read_inbox(7, backend)
            await core.learn_read_inbox(7, backend)  # known now: asked once
        self.assertEqual(ask.await_count, 1)
        self.assertEqual(core.unread_after_open(7, [])['read_inbox_max_id'], 0)
        with patch('tg_ascii_mobile.core.newer_messages', AsyncMock(return_value=[message(1, out=True), message(2)])):
            answer = await Core.api_unread(core, 7)
        backend.older_messages.assert_not_awaited()  # nothing read yet: the chat's beginning
        self.assertEqual((answer['messages'], answer['first_unread'], answer['more']), ([1, 2], 2, False))

    async def test_a_secret_chat_without_a_mark_answers_an_empty_page(self):
        core = self.core(SimpleNamespace())
        with patch('tg_ascii.secret_chats.is_secret_peer', return_value=True):
            answer = await Core.api_unread(core, 7)
        self.assertEqual((answer['messages'], answer['first_unread'], answer['unread_above']), ([], None, False))


if __name__ == '__main__':
    unittest.main()
