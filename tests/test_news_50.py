"""News races on a local event loop. No Telegram connection."""
import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, Mock, patch

from telethon import types

from tg_ascii_mobile.news import MobileNews


class Feed(MobileNews):
    account = 'one'
    stage = 'ready'
    locked = in_background = False
    _push_generation = 1
    text = staticmethod(str)
    NEWS_PREFETCH_DELAY = NEWS_ADS_GRACE = 0


def page(ident):
    return {'status': 'ok', 'rows': [dict(peer=-1000000000001, id=ident, text='Text', channel='Channel')]}


class NewsTests(IsolatedAsyncioTestCase):
    def setUp(self):
        self.core = Feed()
        self.core.root = Path(self.enterContext(TemporaryDirectory()))
        self.core.emit = Mock()
        self.client = AsyncMock()
        self.client.add_event_handler = Mock()
        self.core.backend = SimpleNamespace(client=self.client)
        self.reader = self.core._reader('one')
        self.reader.SETTINGS_GRACE = 0
        self.ads = self.enterContext(patch('tg_ascii.news_feed._sponsored', AsyncMock(return_value=([], {}))))
        self.read = self.enterContext(patch('tg_ascii.news_feed.news_page', AsyncMock()))

    async def test_news_timeout_reduces_the_first_batch_only(self):
        self.read.side_effect = [TimeoutError(), page(9)]
        result = await self.core.api_news_page('one', 'added')
        self.assertEqual(result['rows'][0]['id'], 9)
        self.assertEqual([call.args[3] for call in self.read.await_args_list], [20, 8])

    async def test_offline_head_has_no_ads_or_cursor_and_no_cross_session_reuse(self):
        self.core._keep_news('one', 'added', page(5)['rows'])
        self.read.side_effect = ConnectionError()
        result = await self.core.api_news_page('one', 'added')
        self.assertTrue(result['cached'])
        self.assertFalse(result['more'])
        self.assertNotIn('sponsored', result)
        self.assertEqual(result['rows'][0]['id'], 5)
        with self.assertRaises(ConnectionError):
            await self.core.api_news_page('one', 'added', first=False)
        self.read.side_effect = PermissionError()
        with self.assertRaises(PermissionError):
            await self.core.api_news_page('one', 'added')
        self.core.locked = True
        with self.assertRaises(PermissionError):
            await self.core.api_news_page('one', 'added')

    async def test_cancel_one_window_and_keep_other(self):
        entered, release = asyncio.Event(), asyncio.Event()

        async def hold(*args, **kwargs):
            entered.set()
            await release.wait()
            return page(1)

        self.read.side_effect = hold
        first = asyncio.create_task(self.core.api_news_page('one', 'added'))
        await entered.wait()
        second = asyncio.create_task(self.core.api_news_page('one', 'added'))
        await asyncio.sleep(0)
        first.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await first
        release.set()
        self.assertEqual((await second)['rows'], page(1)['rows'])
        self.read.assert_awaited_once()
        self.assertFalse(self.reader.inflight)

    async def test_refresh_replaces_the_read_in_flight_for_every_window(self):
        entered, release = asyncio.Event(), asyncio.Event()

        async def responses(*args, **kwargs):
            if not entered.is_set():
                entered.set()
                await release.wait()
                return page(1)
            return page(2)

        self.read.side_effect = responses
        old = asyncio.create_task(self.core.api_news_page('one', 'added'))
        await entered.wait()
        await self.core.api_news_page('one', 'added', refresh=True)
        other = await asyncio.wait_for(self.core.api_news_page('one', 'added'), 1)
        self.assertEqual(other['rows'], page(2)['rows'])
        release.set()
        with self.assertRaises(PermissionError):
            await old
        self.assertEqual((await self.core.api_news_kept('one', 'added'))['rows'], page(2)['rows'])

    async def test_account_changed_in_sponsor_cleanup(self):
        async def hang(*args):
            try:
                await asyncio.Future()
            finally:
                self.core.account = 'two'

        self.ads.side_effect = hang
        self.read.return_value = page(1)
        with self.assertRaises(PermissionError):
            await self.core.api_news_page('one', 'added')
        self.assertFalse(self.core._news_ads)

    async def test_a_filtered_page_advances_only_while_the_cursor_moves(self):
        cursor = [10, 1, 2]
        self.reader.hidden_peers.add(-1000000000002)
        hidden = dict(page(1), cursor=cursor, more=True)
        hidden['rows'][0]['peer'] = -1000000000002
        self.read.side_effect = [hidden, page(2)]
        result = await self.core.api_news_page('one', 'added')
        self.assertEqual(result['rows'], page(2)['rows'])
        self.assertEqual(self.read.await_args.args[2], cursor)
        empty = dict(status='ok', rows=[], cursor=cursor, more=True)
        self.read.side_effect = [empty, empty]
        self.assertEqual((await self.core.api_news_page('one', 'added'))['rows'], [])
        self.assertEqual(self.read.await_count, 4)

    async def test_second_recommendation_batch_does_not_replace_first(self):
        self.read.side_effect = [page(4), page(5)]
        await self.core.api_news_page('one', 'for_you')
        await self.core.api_news_page('one', 'for_you', first=False)
        self.assertEqual((await self.core.api_news_kept('one', 'for_you'))['rows'], page(4)['rows'])

    async def test_prefetch_skips_sponsors_and_isolates_a_failed_section(self):
        async def answer(client, section, *args, **kwargs):
            if section == 'added':
                raise ConnectionError
            return page(5)

        self.read.side_effect = answer
        self.core._keep_news('one', 'for_you', [])
        await self.core._prefetch_news('one')
        self.assertEqual((await self.core.api_news_kept('one', 'for_you'))['rows'], page(5)['rows'])
        self.ads.assert_not_awaited()

    async def test_slow_preferences_shared_and_delivered_once(self):
        release = asyncio.Event()

        async def hold(*args, **kwargs):
            await release.wait()
            return types.FeedSettings([], open_added=True)

        self.client.side_effect = hold
        calls = [self.core.api_news_settings('one') for _ in range(2)]
        self.assertEqual(await asyncio.gather(*calls), [{}, {}])
        task = self.reader.settings_task[1]
        release.set()
        result = await task
        self.assertEqual(result['section'], 'added')
        self.core.emit.assert_called_once_with('news_settings', result)
        self.assertEqual(await self.core.api_news_settings('one'), result)
        self.client.assert_awaited_once()

    async def test_stale_settings_never_publish_to_another_session(self):
        release = asyncio.Event()

        async def hold(*args, **kwargs):
            await release.wait()
            return types.FeedSettings([])

        self.client.side_effect = hold
        await self.core.api_news_settings('one')
        task = self.reader.settings_task[1]
        self.core.backend = None
        self.core.invalidate_news()
        release.set()
        with self.assertRaises(asyncio.CancelledError):
            await task
        self.core.emit.assert_not_called()
        self.assertFalse(self.reader.lock.locked())

    async def test_restrictions_changed_while_translating(self):
        async def change_policy(rows):
            self.core.backend._capability_config = {'ignore_restriction_reasons': []}

        with patch('tg_ascii_mobile.store_restrictions.STORE', 'appstore'):
            self.core.backend._capability_config = {'ignore_restriction_reasons': ['changed']}
            self.reader.translate = change_policy
            self.read.return_value = page(1)
            with self.assertRaises(PermissionError):
                await self.core.api_news_page('one', 'for_you')
            self.assertEqual(await self.core.api_news_kept('one', 'for_you'), {'rows': []})

    async def test_store_rejects_unfiltered_or_obsolete_cache(self):
        self.core._keep_news('one', 'added', page(1)['rows'])
        with patch('tg_ascii_mobile.store_restrictions.STORE', 'appstore'):
            self.assertEqual(await self.core.api_news_kept('one', 'added'), {'rows': []})
            self.core._keep_news('one', 'added', page(2)['rows'])
            self.assertEqual((await self.core.api_news_kept('one', 'added'))['rows'], page(2)['rows'])
            self.core.backend._capability_config = {'ignore_restriction_reasons': ['changed']}
            self.assertEqual(await self.core.api_news_kept('one', 'added'), {'rows': []})

    async def test_translation_reuses_channels_and_skips_an_unavailable_one(self):
        rows = [page(n)['rows'][0] for n in range(3)]
        rows[1]['peer'] -= 1
        self.reader.accept(types.FeedSettings([], for_you_translate_to_lang='es'))
        self.client.get_input_entity.side_effect = [types.InputPeerChannel(1, 8), ValueError()]
        self.client.return_value = types.messages.TranslateResult(
            [types.TextWithEntities(text, []) for text in ('Uno', 'Tres')])
        with patch('tg_ascii_mobile.news_language.to_translate', lambda rows, settings: rows):
            await self.reader.translate(rows)
        self.assertEqual(self.client.get_input_entity.await_count, 2)
        self.assertEqual([r['text'] for r in rows], ['Uno', 'Text', 'Tres'])
