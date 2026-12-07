"""3.5.1: news pages survive transient errors and failing sponsored posts. No Telegram sessions."""
import asyncio
from unittest import IsolatedAsyncioTestCase
from unittest.mock import patch

from telethon import errors

from tg_ascii import news_feed


class Client:
    def __init__(self, script):
        self.script, self.calls = script, []

    async def __call__(self, request, flood_sleep_threshold=None):
        self.calls.append(type(request).__name__)
        outcome = self.script[type(request).__name__].pop(0)
        if isinstance(outcome, BaseException):
            raise outcome
        if callable(outcome):
            return await outcome()
        return outcome


class Empty:
    messages = ()
    chats = ()
    min_position = None


def _server_error():
    return errors.ServerError(request=None, message='RPC_CALL_FAIL', code=500)


def _flood(seconds):
    exc = errors.FloodWaitError(request=None, capture=seconds)
    return exc


class NewsFeedResilienceTests(IsolatedAsyncioTestCase):
    def setUp(self):
        self.enterContext(patch.object(news_feed.asyncio, 'sleep', self.no_sleep))

    @staticmethod
    async def no_sleep(*_):
        return None

    async def test_transient_server_error_is_retried(self):
        client = Client({'GetFeedRequest': [_server_error(), Empty()],
                         'GetSponsoredMessagesRequest': [Empty()]})
        page = await news_feed.news_page(client, 'added')
        self.assertEqual(page['status'], 'ok')
        self.assertEqual(client.calls.count('GetFeedRequest'), 2)

    async def test_failing_sponsored_posts_do_not_hide_the_feed(self):
        client = Client({'GetFeedRequest': [Empty()],
                         'GetSponsoredMessagesRequest': [_server_error(), _server_error()]})
        page = await news_feed.news_page(client, 'added')
        self.assertEqual((page['status'], page['sponsored'], page['ad_policy']), ('ok', [], {}))

    async def test_short_flood_wait_is_absorbed(self):
        for_you = type('ForYou', (), {'items': [], 'chats': ()})()
        client = Client({'GetForYouRequest': [_flood(2), for_you],
                         'GetSponsoredMessagesRequest': [Empty()]})
        page = await news_feed.news_page(client, 'for_you')
        self.assertEqual(page['status'], 'ok')

    async def test_long_flood_wait_reaches_the_user(self):
        client = Client({'GetFeedRequest': [_flood(120)], 'GetSponsoredMessagesRequest': [Empty()]})
        with self.assertRaises(errors.FloodWaitError):
            await news_feed.news_page(client, 'added')

    async def test_premium_required_still_reported_and_ads_cancelled(self):
        async def slow():
            await asyncio.Event().wait()
        client = Client({'GetFeedRequest': [errors.PremiumAccountRequiredError(request=None)],
                         'GetSponsoredMessagesRequest': [slow]})
        page = await news_feed.news_page(client, 'added')
        self.assertEqual(page, {'status': 'premium_required'})

    async def test_hung_request_times_out_then_retries(self):
        async def hang():
            await asyncio.Event().wait()
        client = Client({'GetFeedRequest': [hang, Empty()], 'GetSponsoredMessagesRequest': [Empty()]})
        with patch.object(news_feed, 'ATTEMPT_TIMEOUT', .05):
            page = await news_feed.news_page(client, 'added')
        self.assertEqual(page['status'], 'ok')
