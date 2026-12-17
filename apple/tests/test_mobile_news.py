"""Feed RPC boundaries with synthetic accounts. No Telegram sessions."""
import asyncio
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, patch

from tg_ascii_mobile.news import MobileNews


class Fixture(MobileNews):
    account = 'one'
    stage = 'ready'
    locked = False
    in_background = False
    _push_generation = 1
    text = staticmethod(str)


class MobileNewsTests(IsolatedAsyncioTestCase):
    def setUp(self):
        self.core = Fixture()
        self.core.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.core.backend = SimpleNamespace(client=object())
        self.page = AsyncMock(return_value={'status': 'ok', 'rows': [],
                                           'sponsored': [{'id': '1234'}]})
        self.event = AsyncMock()
        # 4.3: the sponsored posts are read beside the page (news_page is asked for the posts only).
        self.ads = AsyncMock(return_value=([{'id': '1234'}], {}))
        self.enterContext(patch('tg_ascii.news_feed._sponsored', self.ads))
        self.enterContext(patch('tg_ascii.news_feed.news_page', self.page))
        self.enterContext(patch('tg_ascii.news_feed.news_ad_event', self.event))

    async def test_first_and_next_use_only_requested_section(self):
        await self.core.api_news_page('one', 'added')
        await self.core.api_news_page('one', 'added', [12, 4, 6], 12, False)
        self.assertEqual(self.page.await_args_list[0].args, (self.core.backend.client, 'added', None, 20, False))
        self.assertEqual(self.ads.await_count, 1)
        self.assertEqual(self.page.await_args_list[1].args, (self.core.backend.client, 'added', [12, 4, 6], 12, False))
        self.event.assert_not_called()

    async def test_posts_bring_their_blurred_preview_as_text(self):
        # 4.1: the tiny JPEG Telegram sends with each post goes as base64; a large or odd one is left out.
        self.page.return_value = {'status': 'ok', 'sponsored': [], 'rows': [
            {'text': 'a', 'channel': 'c', 'thumbnail': b'\xff\xd8jpeg'},
            {'text': 'b', 'channel': 'c', 'thumbnail': b'x' * 9000},
            {'text': 'c', 'channel': 'c'}]}
        rows = (await self.core.api_news_page('one', 'added'))['rows']
        self.assertEqual({k: v for k, v in self.page.await_args.kwargs.items() if k != 'keep'}, {'embedded_previews': True})
        self.assertEqual(rows[0]['preview'], '/9hqcGVn')
        self.assertNotIn('preview', rows[1])
        self.assertTrue(all('thumbnail' not in row for row in rows))

    async def test_the_newest_posts_stay_for_next_time_and_go_with_the_account(self):
        # 4.1: the first page of a section is kept (with the account's data) and shown at once next time.
        self.page.return_value = {'status': 'ok', 'sponsored': [], 'rows': [
            {'peer': -100, 'id': n, 'text': str(n), 'channel': 'c'} for n in range(1, 30)]}
        self.assertEqual(await self.core.api_news_kept('one', 'added'), {'rows': []})
        await self.core.api_news_page('one', 'added')
        kept = (await self.core.api_news_kept('one', 'added'))['rows']
        self.assertEqual([row['id'] for row in kept], list(range(1, 21)))
        self.assertEqual(await self.core.api_news_kept('one', 'for_you'), {'rows': []})
        # A later page does not replace it.
        await self.core.api_news_page('one', 'added', [1, 2, 3], 20, False)
        self.assertEqual(len((await self.core.api_news_kept('one', 'added'))['rows']), 20)
        # A damaged file is simply nothing kept; another account or a closed app reads nothing.
        (self.core.root / 'mobile' / 'news-one-added.json').write_text('{', encoding='utf-8')
        self.assertEqual(await self.core.api_news_kept('one', 'added'), {'rows': []})
        with self.assertRaises(PermissionError):
            await self.core.api_news_kept('two', 'added')
        with self.assertRaises(ValueError):
            await self.core.api_news_kept('one', 'other')
        self.core.forget_news('one')
        self.assertFalse(list((self.core.root / 'mobile').glob('news-one-*')))

    async def test_closed_or_wrong_account_before_request(self):
        for key, value in [('locked', True), ('account', 'two'), ('stage', 'phone'), ('in_background', True)]:
            with self.subTest(key=key), patch.object(self.core, key, value), self.assertRaises(PermissionError):
                await self.core.api_news_page('one', 'added')
        self.page.assert_not_called()

    async def test_stale_results_never_populate_ad_allowance(self):
        def switch_account():
            self.core.account = 'two'
        def replace_backend():
            self.core.backend = SimpleNamespace(client=object())
        for change in (switch_account, replace_backend, self.core.invalidate_news):
            self.core.account = 'one'
            with self.subTest(change=change):
                async def reply(*_args, **_kwargs):
                    change()
                    return {'sponsored': [{'id': '1234'}]}
                self.page.side_effect = reply
                with self.assertRaises(PermissionError):
                    await self.core.api_news_page('one', 'added')
                with self.assertRaises(PermissionError):
                    await self.core.api_news_ad_event(self.core.account, 'added', '1234')
        self.event.assert_not_called()

    async def test_only_issued_ad_for_this_account_and_section(self):
        await self.core.api_news_page('one', 'for_you')
        for args in [('two', 'for_you', '1234'), ('one', 'added', '1234'), ('one', 'for_you', '9876'),
                     ('one', 'for_you', '1234', 1)]:
            with self.subTest(args=args), self.assertRaises(PermissionError):
                await self.core.api_news_ad_event(*args)
        self.event.assert_not_called()
        for clicked in (False, True):
            self.assertTrue(await self.core.api_news_ad_event('one', 'for_you', '1234', clicked))
            self.event.assert_awaited_with(self.core.backend.client, '1234', clicked=clicked)
        self.core.invalidate_news()
        with self.assertRaises(PermissionError):
            await self.core.api_news_ad_event('one', 'for_you', '1234')

    async def test_cancelled_transport_cancels_the_page(self):
        started, stopped = asyncio.Event(), asyncio.Event()
        async def hold(*_args, **_kwargs):
            started.set()
            try:
                await asyncio.Future()
            finally:
                stopped.set()
        self.page.side_effect = hold
        task = asyncio.create_task(self.core.api_news_page('one', 'added'))
        await started.wait()
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task
        self.assertTrue(stopped.is_set())


class NewsTranslationTests(IsolatedAsyncioTestCase):
    async def test_news_page_literals_and_dynamic_labels_reach_catalogue(self):
        from tg_ascii import i18n
        from tg_ascii_mobile.core import Core

        # loadStrings sends generated section/state labels separately from the scanned JS literals.
        dynamic = ['Añadidos', 'Para ti', 'Noticias requiere Telegram Premium.']
        expected = ['Added', 'For you', 'News requires Telegram Premium.', 'Sponsor information',
                    'Show this post on Apple TV?']
        keys = [*dynamic, 'Información del patrocinador', '¿Mostrar esta publicación en Apple TV?']
        for lang, values in [('en', expected), ('es', keys)]:
            with self.subTest(lang=lang), patch.object(i18n, '_language', lang):
                result = await Core.api_strings(None, keys=dynamic, include_web=True)
                self.assertEqual([result[key] for key in keys], values)


class News43(IsolatedAsyncioTestCase):
    """4.3, point 3: slow sponsored posts never hold the feed back, and the first page is read ahead."""
    def setUp(self):
        self.core = Fixture()
        self.core.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.core.backend = SimpleNamespace(client=object())
        self.core.NEWS_ADS_GRACE = 0.05
        self.page = AsyncMock(return_value={'status': 'ok', 'rows': [{'peer': -1, 'id': 1, 'text': 't', 'channel': 'c'}]})
        self.enterContext(patch('tg_ascii.news_feed.news_page', self.page))

    async def test_posts_come_without_waiting_for_slow_ads(self):
        stalled = asyncio.Event()

        async def slow(*args):
            await stalled.wait()
            return [{'id': 'ab'}], {}
        with patch('tg_ascii.news_feed._sponsored', slow):
            result = await asyncio.wait_for(self.core.api_news_page('one', 'added'), 1)
        self.assertEqual(result['sponsored'], [])
        self.assertEqual(len(result['rows']), 1)

    async def test_prefetch_keeps_both_sections_and_skips_fresh_ones(self):
        self.core.NEWS_PREFETCH_DELAY = 0
        self.core.loop = asyncio.get_running_loop()
        with patch('tg_ascii.news_feed._sponsored', AsyncMock(return_value=([], {}))):
            self.core.prefetch_news_soon('one')
            await self.core._news_prefetch
            self.assertEqual(self.page.await_count, 2)
            self.assertEqual(len((await self.core.api_news_kept('one', 'for_you'))['rows']), 1)
            self.core.prefetch_news_soon('one')
            await self.core._news_prefetch
        self.assertEqual(self.page.await_count, 2)  # kept a moment ago: not read again

    async def test_prefetch_stops_for_another_account(self):
        self.core.NEWS_PREFETCH_DELAY = 0
        self.core.loop = asyncio.get_running_loop()
        self.core.prefetch_news_soon('two')
        await self.core._news_prefetch
        self.page.assert_not_called()
