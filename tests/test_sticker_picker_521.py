"""Desktop sticker sections, account-local caching and confirmed Telegram operations."""
import asyncio
from types import SimpleNamespace as NS
import unittest
from unittest.mock import AsyncMock, Mock, patch

from telethon import functions
from tg_ascii.sticker_picker import (
    _FeedLayout, _PackFeed, _change_packs, _emoji_suffix, _library_page, _pack_key, _pack_link,
    _suggested_art, send_selected_sticker,
)


def pack(ident, **extra):
    return NS(id=ident, hash=extra.get('revision', 1), access_hash=ident+42, count=60,
              short_name=extra.get('name', 'Moon_'+str(ident)), emojis=extra.get('custom', False))


class PickerGeometry(unittest.TestCase):
    def test_headers_margins_and_sparse_last_rows_are_not_selectable(self):
        layout = _FeedLayout([0, 9, 20], 432, 80)
        self.assertEqual(layout.columns, 5)
        self.assertEqual(layout.starts, [0, 30, 220])
        self.assertEqual(layout.height, 570)
        self.assertIsNone(layout.hit(16, 40))
        self.assertIsNone(layout.hit(15, 80))
        self.assertIsNone(layout.hit(416, 80))
        self.assertEqual(layout.hit(16, 80), (1, 0))
        self.assertEqual(layout.hit(320, 175), (1, 8))
        self.assertEqual(layout.hit(399, 567), (2, 19))
        for section, count in enumerate([0, 9, 20]):
            for offset in range(count):
                x, y = layout.coordinates(section, offset)
                self.assertEqual(layout.hit(x+40, y+40), (section, offset))

    def test_virtual_extent_tracks_large_packs_without_per_item_records(self):
        layout = _FeedLayout([200] * 200, 400, 50)
        self.assertEqual(len(layout.starts), 200)
        self.assertEqual(layout.at(layout.height - 1), 199)
        self.assertEqual(layout.at(layout.starts[127]), 127)
        self.assertEqual(_FeedLayout([0, 1], 0, 80).columns, 1)

    def test_late_catalogue_keeps_recents_read_and_only_cancels_stale_work(self):
        first, obsolete = Mock(), Mock()
        view = NS(jobs={0: first, 2: obsolete}, packs=[None, 'favourites', pack(30)], cache={},
                  version=0, cancel_loads=Mock(), cancel_press=Mock(), errors=set(), layout=Mock(),
                  canvas=Mock(), _cells={}, _headers={}, _wanted=set())
        _PackFeed.set_packs(view, [None, 'favourites', pack(42)], ['recent', 'star', 'moon'])
        self.assertEqual(view.counts, [1, 1, 60])
        first.cancel.assert_not_called()
        obsolete.cancel.assert_called_once_with()
        self.assertNotEqual(_pack_key(pack(42)), _pack_key(pack(42, revision=2)))

    def test_cluster_at_caret_is_lossless(self):
        for value in ('❤️', '🤝🏽', '🇪🇸', '👨‍👨‍👦', '1️⃣'):
            self.assertEqual(_emoji_suffix('Hello ' + value), value)
        self.assertEqual(_emoji_suffix('🙂 a'), '')
        self.assertEqual(_emoji_suffix(''), '')

    def test_sharing_links_and_dynamic_order(self):
        self.assertEqual(_pack_link(pack(41)), 'https://t.me/addstickers/Moon_41')
        self.assertEqual(_pack_link(pack(41, custom=True)), 'https://t.me/addemoji/Moon_41')
        self.assertIsNone(_pack_link(pack(41, name='moon?redirect=example')))
        backend = NS(send_sticker=Mock(return_value='operation'))
        app = NS(busy=False, ui_account='a', active=1, service=NS(backend=backend),
                 preferences=NS(values={'dynamic_pack_order': True}), call=Mock())
        with patch('tg_ascii.sticker_picker.document_send_allowed', return_value=True):
            send_selected_sticker(app, Mock(), backend, 'a', 1, 44)
        backend.send_sticker.assert_called_once_with(1, 44, reply_to=None, update_order=True)


class LibraryOperations(unittest.IsolatedAsyncioTestCase):
    async def test_reorder_checks_server_and_never_uses_an_outdated_list(self):
        items = [pack(20), pack(43)]
        backend = NS(client=AsyncMock(return_value=True), sticker_packs=AsyncMock(return_value=items))
        with self.assertRaises(ValueError):
            await _change_packs(backend, 'reorder', items[:1], False)
        backend.client.assert_not_awaited()
        await _change_packs(backend, 'reorder', items[::-1], False)
        request = backend.client.await_args.args[0]
        self.assertIsInstance(request, functions.messages.ReorderStickerSetsRequest)
        self.assertEqual(request.order, [43, 20])

    async def test_archive_multiple_sets_and_reject_mixed_types(self):
        backend = NS(client=AsyncMock(return_value=True))
        items = [pack(400), pack(602)]
        await _change_packs(backend, 'archive', items, False)
        request = backend.client.await_args.args[0]
        self.assertIsInstance(request, functions.messages.ToggleStickerSetsRequest)
        self.assertEqual([item.id for item in request.stickersets], [400, 602])
        self.assertTrue(request.archive)
        with self.assertRaises(ValueError):
            await _change_packs(backend, 'uninstall', items, True)
        with self.assertRaises(ValueError):
            await _change_packs(backend, 'reorder', items * 2, False)
        self.assertEqual(backend.client.await_count, 1)

    async def test_featured_pagination_preserves_zero_as_a_real_cursor(self):
        featured = NS(sets=[NS(set=pack(123))], count=101)
        backend = NS(client=AsyncMock(return_value=featured))
        left, right = await asyncio.gather(*[_library_page(backend, 'featured', False) for _ in range(2)])
        self.assertEqual(left, right)
        self.assertEqual(left[1], 0)
        self.assertEqual(backend.client.await_count, 1)
        await _library_page(backend, 'featured', False, offset=0)
        self.assertIsInstance(backend.client.await_args.args[0], functions.messages.GetOldFeaturedStickersRequest)

    async def test_sticker_suggestions_can_be_limited_to_installed_sets(self):
        docs = [NS(id=i, attributes=[NS(stickerset=NS(id=i))]) for i in range(9)]
        backend = NS(client=AsyncMock(return_value=NS(stickers=docs)), sticker_packs=AsyncMock(return_value=[pack(7)]))
        self.assertEqual(await _suggested_art(backend, '🍪', False, True), [docs[7]])
        self.assertEqual(await _suggested_art(backend, '🍪', False), docs[:5])
        self.assertEqual(backend.client.await_count, 1)
