"""Offline checks with the real TL constructors shipped by TeleGraph."""
import asyncio
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import time
from types import SimpleNamespace as Record
from unittest import IsolatedAsyncioTestCase, TestCase
from unittest.mock import AsyncMock

from telethon import functions, types
from tg_ascii.message_tools import entity_spans, formatted_entities
from tg_ascii.preferences import Preferences
from tg_ascii_mobile.core import Core, text_format_ranges
from tg_ascii_mobile.presentation import validated


def pack(ident, **kwargs):
    return types.StickerSet(ident, 45, 'Set', 'Set_' + str(ident), 3, -321, **kwargs)


class Formats(TestCase):
    def test_positions_and_modes(self):
        for position in ('menu', 'above', 'below'):
            for mode in ('always', 'keyboard', 'typing', 'selection'):
                settings = validated(dict(format_position=position, format_visibility=mode))
                self.assertEqual((settings['format_position'], settings['format_visibility']), (position, mode))
        base = validated({})
        self.assertEqual(base['tab_overflow'], 'custom')
        self.assertEqual(base['format_position'], 'below')
        self.assertEqual(base['format_visibility'], 'selection')
        self.assertEqual(base['header_left'] + base['header_right'], '')
        self.assertFalse(base['dynamic_pack_order'])
        options = validated(dict(header_left='edit,edit,wrong', header_right='edit,camera,compose',
                                 tab_overflow='more', sticker_suggestions='installed', large_emoji=False))
        self.assertEqual(options['header_left'], 'edit')
        self.assertEqual(options['header_right'], 'camera,compose')
        self.assertEqual(options['tab_overflow'], 'more')
        self.assertEqual(options['sticker_suggestions'], 'installed')
        self.assertFalse(options['large_emoji'])

    def test_dates_and_code_round_trip(self):
        text = '😀 mañana\na = 5'
        for flags in ('', ':1', ':2', ':10', ':52'):
            spans = [(2, 8, 'date', '1750000000' + flags), (9, len(text), 'pre', 'swift')]
            result = formatted_entities(text, spans)
            self.assertTrue(all(bytes(item) for item in result))
            self.assertIsInstance(result[0], types.MessageEntityFormattedDate)
            self.assertEqual(bool(result[0].short_time), flags in (':2', ':10'))
            self.assertEqual(entity_spans(text, result)[0], spans)
            self.assertEqual(text_format_ranges(text, result)[0], [3, 9, 'date', '1750000000' + flags])
            self.assertEqual(Core.outgoing_format(text, spans, ())[0], [list(item) for item in spans])

    def test_invalid_date_entities(self):
        for argument, length in [('1:7', 1), ('1:24', 1), ('1:6', 1), ('1:1', 32), ('-1', 1), ('1', 128),
                                 (str(int(time.time()) + 1100 * 86400), 4)]:
            with self.assertRaises(ValueError):
                formatted_entities('x' * length, [(0, length, 'date', argument)])
        with self.assertRaises(ValueError):
            formatted_entities('xx', [(0, 2, 'bold', ''), (1, 2, 'date', '1')])


class Library(IsolatedAsyncioTestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.core = Core(Path(folder.name), 'Android')
        self.addCleanup(self.core.loop.close)
        self.core.prefs = Preferences(Path(folder.name))
        self.core.locked = False
        self.client = AsyncMock()
        self.client._self_id = 88
        self.backend = Record(client=self.client, sticker_packs=AsyncMock(), sticker_documents=AsyncMock())
        self.core.accounts = Record(current='a', services={'a': Record(backend=self.backend)})
        self.a = pack(9007199254740997, thumb_version=5, thumb_dc_id=3)
        self.b = pack(324)
        self.backend.sticker_packs.return_value = [self.a, self.b]
        self.ids = [str(self.a.id), '324']

    async def test_covers_are_available_before_opening_a_pack(self):
        data = await self.core.api_sticker_packs()
        row = data[0]
        self.assertEqual(row['cover'], 'pack_9007199254740997_-321')
        self.assertEqual(row['short_name'], self.a.short_name)
        self.client.download_file.return_value = b'RIFF1234WEBP'
        values = await asyncio.gather(*(self.core.sticker_cover(row['cover']) for _ in range(8)))
        self.assertEqual(len(set(values)), 1)
        self.assertEqual(values[0].read_bytes(), self.client.download_file.return_value)
        self.client.download_file.assert_awaited_once()
        self.backend.sticker_documents.assert_not_called()
        with self.assertRaises(LookupError):
            await self.core.sticker_cover(row['cover'] + '0')
        with self.assertRaises(ValueError):
            await self.core.sticker_cover('pack_../../other')

    async def test_catalogue_and_archive(self):
        result = Record(count=80, sets=[Record(set=pack(i)) for i in range(1, 41)], unread=[1, 2])
        self.client.return_value = result
        data = await self.core.api_sticker_library('a', 'archived')
        self.assertEqual(data['next'], '40')
        self.assertEqual(data['count'], 80)
        await self.core.api_sticker_library('a', 'archived', offset=data['next'])
        self.assertEqual(self.client.await_args.args[0].offset_id, 40)
        await self.core.api_sticker_library('a', 'featured', query='Duck')
        self.assertEqual(self.client.await_args.args[0].q, 'Duck')
        data = await self.core.api_sticker_library('a', 'featured')
        self.assertEqual(data['unread'], 2)
        self.assertIsInstance(self.client.await_args.args[0], functions.messages.GetFeaturedStickersRequest)

    async def test_installed_only_and_custom(self):
        doc = Record(id=1, attributes=[types.DocumentAttributeSticker('😀', types.InputStickerSetID(324, 1))])
        other = Record(id=2, attributes=[types.DocumentAttributeSticker('😀', types.InputStickerSetID(21, 1))])
        self.client.return_value = Record(stickers=[doc, other])
        self.assertEqual(len(await self.core.api_sticker_suggestions('a', '😀')), 2)
        self.assertEqual(len(await self.core.api_sticker_suggestions('a', '😀', installed=True)), 1)
        self.client.return_value = types.EmojiList(0, [1])
        self.backend.custom_emoji_documents = AsyncMock(return_value=[doc])
        self.assertEqual(len(await self.core.api_sticker_suggestions('a', '😀', custom=True)), 1)
        self.assertEqual(await self.core.api_sticker_suggestions('a', 'hola'), [])

    async def test_mutations_require_owner_and_valid_selection(self):
        await self.core.api_sticker_packs()
        for ids, owner, custom in [(self.ids, 'b', False), (self.ids, 'a', True), (['324'], 'a', False),
                                   (['324', '324'], 'a', False), ([], 'a', False)]:
            with self.assertRaises((ValueError, LookupError)):
                await self.core.api_sticker_manage('reorder', owner, custom=custom, ids=ids)
        self.client.assert_not_awaited()
        self.client.return_value = True
        await self.core.api_sticker_manage('reorder', 'a', ids=self.ids[::-1])
        self.assertEqual(self.client.await_args.args[0].order, [324, self.a.id])
        for action in ('archive', 'unarchive', 'uninstall'):
            await self.core.api_sticker_manage(action, 'a', ids=self.ids)
            rpc = self.client.await_args.args[0]
            self.assertTrue(getattr(rpc, action))
            self.assertTrue(bytes(rpc))
            self.assertEqual([x.id for x in rpc.stickersets], [self.a.id, 324])
        await self.core.api_sticker_manage('install', 'a', ids=['324'])
        self.assertFalse(self.client.await_args.args[0].archived)
        await self.core.api_sticker_manage('clear_recent', 'a')
        self.assertIsInstance(self.client.await_args.args[0], functions.messages.ClearRecentStickersRequest)

    async def test_account_changed_during_load(self):
        async def change(*args):
            self.core.accounts.current = 'b'
            return [self.a]
        self.backend.sticker_packs.side_effect = change
        with self.assertRaises(ValueError):
            await self.core.api_sticker_packs()
        self.assertFalse(getattr(self.core, 'pack_store', None))

    async def test_config_requests_coalesce_and_writes_are_serial(self):
        self.client.return_value = Record(reactions_default=types.ReactionEmoji('❤️'))
        await asyncio.gather(*(self.core.api_sticker_library('a', 'settings') for _ in range(20)))
        self.client.assert_awaited_once()
        running = []
        async def change(value):
            self.assertFalse(running)
            running.append(value)
            await asyncio.sleep(.01)
            running.pop()
            return True
        self.backend.set_default_reaction = AsyncMock(side_effect=change)
        values = ['🤩', '😀', '🙂']
        await asyncio.gather(*(self.core.api_set_default_reaction(value, 'a') for value in values))
        self.assertEqual(self.backend.set_default_reaction.await_count, 3)
        self.assertEqual(self.core.default_reaction('a'), values[-1])
        self.assertFalse(running)
        await self.core.api_sticker_library('a', 'settings')
        self.assertEqual(self.client.await_count, 2)

    async def test_reaction_sync_and_local_override(self):
        self.client.return_value = Record(reactions_default=types.ReactionEmoji('❤️'))
        self.assertEqual((await self.core.api_sticker_library('a', 'settings'))['current'], '❤️')
        self.backend.set_default_reaction = AsyncMock(return_value=False)
        await self.core.api_set_default_reaction('🌍', 'a')
        self.core.prefs = Preferences(self.core.root)
        self.assertEqual((await self.core.api_sticker_library('a', 'settings'))['current'], '🌍')
        self.backend.set_default_reaction.return_value = True
        await self.core.api_set_default_reaction('😀', 'a')
        self.client.return_value = Record(reactions_default=types.ReactionCustomEmoji(self.a.id))
        self.assertEqual((await self.core.api_sticker_library('a', 'settings'))['current'], self.ids[0])

    async def test_reminder_forwards_only_to_saved_messages(self):
        self.client.get_input_entity.return_value = types.InputPeerUser(5, 6)
        self.client.return_value = Record(updates=[types.UpdateNewScheduledMessage(Record(id=23))])
        when = int(time.time()) + 600
        await self.core.api_date_reminder('a', 5, '8', str(when), 86400, True)
        request = self.client.await_args.args[0]
        self.assertTrue(bytes(request))
        self.assertEqual(request.id, [8])
        self.assertIsInstance(request.to_peer, types.InputPeerSelf)
        self.assertEqual(request.schedule_date, datetime.fromtimestamp(when, timezone.utc))
        self.assertEqual(request.schedule_repeat_period, 86400)
        self.assertTrue(request.silent)
        await self.core.api_note_reminder('a', 88, 'Hola', when, spans=[[0, 4, 'bold', '']])
        note = self.client.await_args.args[0]
        self.assertIsInstance(note.peer, types.InputPeerSelf)
        self.assertIsInstance(note.entities[0], types.MessageEntityBold)
        self.assertTrue(bytes(note))
        with self.assertRaises(ValueError):
            await self.core.api_note_reminder('a', 12, 'Hola', when)
        for args in [('b', 5, 1, when), ('a', 5, 1, 1), ('a', 5, 1, when, 1)]:
            with self.assertRaises(ValueError):
                await self.core.api_date_reminder(*args)
        self.assertEqual(self.client.await_count, 2)
