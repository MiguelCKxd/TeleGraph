"""Measure the mobile feed against synthetic Telegram responses. No session or network.

From the mobile branch, use the same dependencies as tools/run_tests.sh.
PYTHONPATH=build/test-packages:src:$CORE "$PYTHON" tools/benchmark_news.py
"""
import asyncio
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from statistics import median
import tempfile
from time import perf_counter
from types import SimpleNamespace

from telethon import functions, types
from tg_ascii_mobile.news import MobileNews
from tg_ascii_mobile.watch_news import WatchNews


class Client:
    def __init__(self):
        now = datetime.fromtimestamp(1700000000, timezone.utc)
        self.calls = Counter()
        self.settings = types.FeedSettings([], open_added=True)
        self.channels = [types.Channel(i, f'Canal {i}', types.ChatPhotoEmpty(), now, broadcast=True)
                         for i in range(1, 2001)]
        self.posts = [types.Message(1, types.PeerChannel(c.id), date=now, message='Noticias de hoy. ' * 45)
                      for c in self.channels[-20:]]

    def add_event_handler(self, *_):
        pass

    async def __call__(self, request, **_):
        self.calls[type(request).__name__] += 1
        if isinstance(request, functions.feed.GetSettingsRequest):
            await asyncio.sleep(.8)
            return self.settings
        if isinstance(request, functions.feed.GetSponsoredMessagesRequest):
            await asyncio.sleep(.9)
            return SimpleNamespace(messages=[])
        await asyncio.sleep(.12)
        if isinstance(request, functions.feed.GetFeedRequest):
            return types.feed.FeedMessages(self.settings, self.posts, self.channels, [])
        if isinstance(request, functions.feed.GetForYouRequest):
            return types.feed.ForYouFeed([types.FeedItemMessage(p) for p in self.posts], self.channels, [])
        raise AssertionError(type(request))


class Fixture(MobileNews):
    account = 'one'
    stage = 'ready'
    locked = in_background = False
    _push_generation = 1
    text = staticmethod(str)
    NEWS_PREFETCH_DELAY = 0

    def __init__(self, root, client):
        self.backend = SimpleNamespace(client=client)
        self.root = Path(root)
        self.loop = asyncio.get_running_loop()

    def emit(self, *_):
        pass


async def run():
    result = {}
    client = Client()
    with tempfile.TemporaryDirectory() as root:
        core = Fixture(root, client)
        start = perf_counter()
        await asyncio.gather(core.api_news_settings('one'), core.api_news_settings('one'))
        result['settings_ms'] = (perf_counter() - start) * 1000
        result['settings_requests'] = client.calls['GetSettingsRequest']
        start = perf_counter()
        pages = await asyncio.gather(core.api_news_page('one', 'added'), core.api_news_page('one', 'added'))
        assert all(len(p['rows']) == 20 for p in pages)
        result['page_ms'] = (perf_counter() - start) * 1000
        result['page_requests'] = client.calls['GetFeedRequest']
        result['sponsored_requests'] = client.calls['GetSponsoredMessagesRequest']
        start = perf_counter()
        assert len((await core.api_news_kept('one', 'added'))['rows']) == 20
        result['cached_ms'] = (perf_counter() - start) * 1000
        core.forget_news('one')
        start = perf_counter()
        core.prefetch_news_soon('one')
        await core._news_prefetch
        result['prefetch_ms'] = (perf_counter() - start) * 1000
        for section in ('added', 'for_you'):
            assert len((await core.api_news_kept('one', section))['rows']) == 20
    watch_client = Client()
    view = WatchNews('qa', 'account', watch_client, 'added')
    host = SimpleNamespace(_watch_news=view)
    start = perf_counter()
    first = await view.page(host, watch_client, 0)
    assert first['rows']
    result['watch_ms'] = (perf_counter() - start) * 1000
    return result


async def main():
    samples = [await run() for _ in range(5)]
    for key in samples[0]:
        print(key, round(median(s[key] for s in samples), 3))


if __name__ == '__main__':
    asyncio.run(main())
