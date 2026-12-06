"""News on the watches, with synthetic feeds and no signed-in client."""
import asyncio
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, patch

from telethon import types, utils

from tg_ascii_mobile.watch_news import watch_news_request


class WatchNewsTests(IsolatedAsyncioTestCase):
    def setUp(self):
        self.host = SimpleNamespace()
        self.client = AsyncMock()
        self.fetch = self.enterContext(patch('tg_ascii.news_feed.news_page', new_callable=AsyncMock))
        self.event = self.enterContext(patch('tg_ascii.news_feed.news_ad_event', new_callable=AsyncMock))
        self.peer = utils.get_peer_id(types.PeerChannel(32))
        self.rows = [dict(peer=self.peer, id=i+1, channel='Local', text='a'*275, media='', preview_safe=True)
                     for i in range(10)]

    def page(self, rows, more=False, cursor=None, ads=(), **policy):
        return dict(status='ok', rows=rows, more=more, cursor=cursor, sponsored=ads, ad_policy=policy)

    async def request(self, op='news', **params):
        body = dict(op=op, visit='v', section='added')
        body.update(params)
        return await watch_news_request(self.host, self.client, 'one', body)

    async def test_pages_are_short_idempotent_and_forward_exact_cursor(self):
        pos = [400, 32, 4]
        self.fetch.side_effect = [self.page(self.rows[:6], True, pos),
                                  self.page(self.rows[5:])]
        initial = await self.request()
        self.assertEqual(len(initial['rows']), 6)
        self.assertEqual(len(initial['rows'][0]['text']), 220)
        self.assertEqual(initial, await self.request())
        following = await self.request(step=1)
        self.assertEqual([r['id'] for r in following['rows']], [7, 8, 9, 10])
        self.assertFalse(following['more'])
        self.fetch.assert_awaited_with(self.client, 'added', pos, limit=6, first=False)
        self.event.assert_not_called()

    async def test_recommendations_drain_group_then_stop_for_repeated_batch(self):
        self.fetch.return_value = self.page(self.rows, True)
        first = await self.request(section='for_you')
        second = await self.request(section='for_you', step=1)
        self.assertEqual((len(first['rows']), len(second['rows']), self.fetch.await_count), (6, 4, 1))
        empty = await self.request(section='for_you', step=2)
        self.assertEqual(empty['rows'], [])
        self.assertFalse(empty['more'])
        self.fetch.assert_awaited_with(self.client, 'for_you', None, limit=6, first=False)

    async def test_gate_transport_retry_and_invalid_positions(self):
        self.fetch.side_effect = [OSError('offline'), {'status': 'premium_required'}]
        with self.assertRaises(OSError):
            await self.request()
        again = await self.request()
        self.assertEqual((again['status'], again['rows'], again['more']), ('premium_required', [], False))
        for step in (False, 3, -1):
            with self.subTest(step=step), self.assertRaises(ValueError):
                await self.request(step=step)
        with self.assertRaises(ValueError):
            await self.request(section='for_you', step=1)

    async def test_replaced_visit_and_account_cannot_read_or_replay(self):
        self.fetch.return_value = self.page(self.rows[:1])
        await self.request()
        for client, owner in ((self.client, 'two'), (AsyncMock(), 'one')):
            with self.assertRaises(ValueError):
                await watch_news_request(self.host, client, owner, dict(op='news_source',visit='v',peer=self.peer,id=1))
        await self.request(visit='next')
        await self.request('news_close', visit='v')
        self.assertEqual(self.host._watch_news.visit, 'next')
        await self.request('news_close', visit='next')
        with self.assertRaises(ValueError):
            await self.request('news_source', visit='next', peer=self.peer, id=1)

    async def test_pending_response_after_close_is_discarded(self):
        started, release = asyncio.Event(), asyncio.Event()
        async def delayed(*_, **kwargs):
            started.set()
            await release.wait()
            return self.page(self.rows[:1])
        self.fetch.side_effect = delayed
        task = asyncio.create_task(self.request())
        await started.wait()
        await self.request('news_close')
        release.set()
        with self.assertRaises(ValueError):
            await task

    async def test_ad_spacing_visibility_click_and_unknown_id(self):
        ad = dict(id='abcd',url='https://example.invalid/ad',button='Open',title='Test',text='Fixture',recommended=True)
        self.fetch.return_value = self.page(self.rows[:2], ads=[ad], first_after_posts=1)
        self.assertEqual(len((await self.request())['rows']), 1)
        self.assertEqual((await self.request(step=1))['ad'], ad)
        self.event.assert_not_called()
        with self.assertRaises(ValueError):
            await self.request('news_ad', id='bad')
        await asyncio.gather(self.request('news_ad', id='abcd'), self.request('news_ad', id='abcd'))
        self.event.assert_awaited_once_with(self.client, 'abcd', clicked=False)
        result = await self.request('news_ad', id='abcd', clicked=True)
        self.assertEqual(result['url'], ad['url'])
        self.event.assert_awaited_with(self.client, 'abcd', clicked=True)
        self.assertEqual(len((await self.request(step=2))['rows']), 1)
        with self.assertRaises(ValueError):
            await self.request('news_ad', id='abcd')

    async def test_source_checks_channel_id_masks_spoilers_and_skips_protected_thumbs(self):
        self.fetch.return_value = self.page(self.rows[:1])
        await self.request()
        with self.assertRaises(ValueError):
            await self.request('news_source', peer=self.peer, id=2)
        self.client.get_entity.assert_not_called()
        channel = types.Channel(id=32,title='Local',photo=types.ChatPhotoEmpty(),
                                date=datetime.now(timezone.utc),broadcast=True)
        self.client.get_entity.return_value = channel
        message = types.Message(id=1,peer_id=types.PeerChannel(32),date=channel.date,message='🌙 secreto',
                                entities=[types.MessageEntitySpoiler(offset=3,length=7)])
        self.client.get_messages.return_value = message
        visible = await self.request('news_source',peer=self.peer,id=1)
        self.assertEqual(visible['text'], '🌙 •••••••')
        self.client.download_media.assert_not_called()
        message.peer_id = types.PeerChannel(44)
        self.assertEqual((await self.request('news_source',peer=self.peer,id=1))['status'], 'unavailable')
        message.peer_id, message.entities = types.PeerChannel(32), []
        message.media = types.MessageMediaPhoto(photo=types.Photo(id=88,access_hash=1,file_reference=b'',
                    date=channel.date,sizes=[types.PhotoSize(type='s',w=80,h=80,size=100)],dc_id=1))
        for protected in (True, False):
            channel.noforwards = protected
            self.client.download_media.return_value = b'\xff\xd8fake'
            selected = await self.request('news_source',peer=self.peer,id=1)
            self.assertEqual('image' in selected, not protected)
        self.client.download_media.reset_mock()
        self.host.prefs = SimpleNamespace(values={'photo_previews': False})
        self.assertNotIn('image', await self.request('news_source',peer=self.peer,id=1,thumbnail=True))
        self.client.download_media.assert_not_awaited()
        self.host.prefs = None
        self.client.download_media.return_value = b'\xff\xd8' + b'x' * 24000
        self.assertNotIn('image', await self.request('news_source',peer=self.peer,id=1))


class NewsWatchTransportTests(IsolatedAsyncioTestCase):
    async def test_phone_dispatch_binds_feed_to_current_account_and_invalidates_on_lock(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import Mock
        from tg_ascii_mobile.core import Core

        with TemporaryDirectory() as root:
            core = Core(Path(root), 'iOS')
            self.addCleanup(core.loop.close)
            backend = SimpleNamespace(client=AsyncMock())
            core.accounts = SimpleNamespace(current='a', services={'a': SimpleNamespace(backend=backend)})
            core.stage = 'ready'
            core.native_invalidate_watch_news = Mock()
            request = {'op': 'news', 'section': 'added', 'visit': 'one'}
            with patch('tg_ascii.news_feed.news_page', new_callable=AsyncMock) as fetch:
                fetch.return_value = {'status': 'premium_required'}
                self.assertEqual((await core.watch_request(request))['account'], 'a')
                with self.assertRaises(ValueError):
                    await core.watch_request({**request, 'account': 'b'})
                core.locked = True
                core.emit('lock', True)
                core.native_invalidate_watch_news.assert_called_once()
                self.assertIsNone(core._watch_news)
                self.assertIn('error', await core.watch_request(request))
                self.assertEqual(fetch.await_count, 1)

    async def test_standalone_dispatch_confines_client_and_closes_without_connecting(self):
        import importlib.util
        import os
        from pathlib import Path
        import sys
        from tg_ascii_mobile import watch_news

        folder = Path(__file__).resolve().parents[1] / 'watch/python/tgwatch'
        spec = importlib.util.spec_from_file_location('qa_tgwatch', folder / '__init__.py',
                                                      submodule_search_locations=[str(folder)])
        module = importlib.util.module_from_spec(spec)
        self.enterContext(patch.dict(sys.modules, {'qa_tgwatch': module, 'qa_tgwatch.watch_news': watch_news}))
        self.enterContext(patch.dict(os.environ))
        spec.loader.exec_module(module)
        client = AsyncMock()
        client._self_id = 123
        module._client = client
        request = {'op': 'news', 'section': 'added', 'visit': 'one'}
        with patch.object(module, '_ensure_client', AsyncMock(return_value=client)) as connect:
            with patch('tg_ascii.news_feed.news_page', new_callable=AsyncMock) as fetch:
                fetch.return_value = {'status': 'premium_required'}
                self.assertEqual((await module._handle(request))['account'], 'watch:123')
                with self.assertRaises(PermissionError):
                    await module._handle({**request, 'account': 'watch:456'})
                async def replace(*args, **kwargs):
                    module._client = AsyncMock()
                    return {'status': 'premium_required'}
                fetch.side_effect = replace
                with self.assertRaises(PermissionError):
                    await module._handle({**request, 'visit': 'two'})
                connect.reset_mock()
                await module._handle({'op': 'news_close', 'visit': 'two'})
                connect.assert_not_called()
                self.assertIsNone(module._watch_news)
