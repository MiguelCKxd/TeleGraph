"""Feed RPC boundaries with synthetic accounts. No Telegram sessions."""
import asyncio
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
        self.core.backend = SimpleNamespace(client=object())
        self.page = AsyncMock(return_value={'status': 'ok', 'rows': [],
                                           'sponsored': [{'id': '1234'}]})
        self.event = AsyncMock()
        self.enterContext(patch('tg_ascii.news_feed.news_page', self.page))
        self.enterContext(patch('tg_ascii.news_feed.news_ad_event', self.event))

    async def test_first_and_next_use_only_requested_section(self):
        await self.core.api_news_page('one', 'added')
        await self.core.api_news_page('one', 'added', [12, 4, 6], 12, False)
        self.assertEqual(self.page.await_args_list[0].args, (self.core.backend.client, 'added', None, 20, True))
        self.assertEqual(self.page.await_args_list[1].args, (self.core.backend.client, 'added', [12, 4, 6], 12, False))
        self.event.assert_not_called()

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
                async def reply(*_args):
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
        async def hold(*_args):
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
