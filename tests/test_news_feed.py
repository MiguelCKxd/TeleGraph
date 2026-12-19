from datetime import datetime, timezone
from unittest import IsolatedAsyncioTestCase, skipUnless
from unittest.mock import AsyncMock

from telethon import errors, functions, types
from tg_ascii.news_feed import news_page, news_ad_event


@skipUnless(hasattr(functions, 'feed'), 'Telethon with the Telegram news schema is required')
class NewsFeedTests(IsolatedAsyncioTestCase):
    def message(self, channel, ident):
        return types.Message(id=ident, peer_id=types.PeerChannel(channel),
                             date=datetime.fromtimestamp(123, timezone.utc), message='Synthetic')

    async def test_added_cursor_uses_oldest_and_preserves_channel_identity(self):
        rows = [self.message(12, 4), self.message(10, 4), self.message(10, 4)]
        feed = types.feed.FeedMessages(types.FeedSettings([]), rows, [], [])
        client = AsyncMock(side_effect=[feed, types.messages.SponsoredMessagesEmpty(), feed])
        first = await news_page(client, 'added', limit=3)
        self.assertEqual([(r['peer'],r['id']) for r in first['rows']], [(-1000000000012,4),(-1000000000010,4)])
        self.assertEqual(first['cursor'], [123,12,4])
        again = await news_page(client, 'added', first['cursor'], limit=3, first=False)
        self.assertFalse(again['more'])
        self.assertEqual([type(call.args[0]).__name__ for call in client.await_args_list],
                         ['GetFeedRequest','GetSponsoredMessagesRequest','GetFeedRequest'])
        self.assertEqual(client.await_args_list[-1].args[0].offset_position.peer.channel_id, 12)

    async def test_for_you_flattens_groups_without_changing_subjects_or_read_state(self):
        message = self.message(1, 26)
        feed = types.feed.ForYouFeed([types.FeedItemInterestCategories(), types.FeedItemMessage(message),
                                     types.FeedItemMessageGroup([message,self.message(1,27)])], [], [])
        client = AsyncMock(return_value=feed)
        rows = await news_page(client,'for_you',first=False)
        self.assertEqual([row['id'] for row in rows['rows']], [26,27])
        self.assertIsNone(rows['cursor'])
        self.assertEqual(type(client.await_args.args[0]), functions.feed.GetForYouRequest)
        client.assert_awaited_once()

    async def test_protected_and_spoiler_rows_never_offer_preview_or_sharing(self):
        message = self.message(10, 4)
        message.message = 'See 🎉surprise'
        message.entities = [types.MessageEntitySpoiler(4,10)]
        message.media = types.MessageMediaPhoto(spoiler=True)
        client = AsyncMock(return_value=types.feed.FeedMessages(types.FeedSettings([]), [message], [], []))
        row = (await news_page(client, 'added', first=False))['rows'][0]
        self.assertEqual(row['text'], 'See ' + '•' * 10)
        self.assertFalse(row['preview_safe'])
        self.assertFalse(row['can_share'])

    async def test_rows_carry_telegram_restrictions_only_when_present(self):
        plain, restricted = self.message(10, 4), self.message(10, 5)
        restricted.restriction_reason = [types.RestrictionReason('ios', 'porn', 'Not available on iOS.')]
        channel = types.Channel(10, 'Synthetic', types.ChatPhotoEmpty(), datetime.fromtimestamp(1, timezone.utc),
                                broadcast=True, access_hash=1,
                                restriction_reason=[types.RestrictionReason('all', 'terms', 'Blocked.')])
        client = AsyncMock(return_value=types.feed.FeedMessages(types.FeedSettings([]), [plain, restricted], [channel], []))
        rows = (await news_page(client, 'added', first=False))['rows']
        self.assertEqual(rows[0]['restrictions'], [['all', 'terms', 'Blocked.']])
        self.assertEqual(rows[1]['restrictions'], [['ios', 'porn', 'Not available on iOS.'], ['all', 'terms', 'Blocked.']])
        bare = AsyncMock(return_value=types.feed.FeedMessages(types.FeedSettings([]), [self.message(12, 6)], [], []))
        self.assertNotIn('restrictions', (await news_page(bare, 'added', first=False))['rows'][0])

    async def test_free_account_has_explicit_status(self):
        client = AsyncMock(side_effect=errors.PremiumAccountRequiredError(None))
        self.assertEqual(await news_page(client, 'added'), {'status':'premium_required'})
        client.assert_awaited_once()

    async def test_ads_are_returned_without_recording_an_impression(self):
        ad = types.SponsoredMessage('https://example.test/','Test','Synthetic','Open',random_id=b'abc', recommended=True)
        client = AsyncMock(side_effect=[types.feed.ForYouFeed([],[],[]),types.messages.SponsoredMessages([ad],[],[]),True,True])
        page = await news_page(client, 'for_you')
        self.assertEqual(page['sponsored'][0]['id'], '616263')
        self.assertTrue(page['sponsored'][0]['recommended'])
        self.assertEqual(client.await_count, 2)
        await news_ad_event(client,'616263')
        await news_ad_event(client,'616263',clicked=True)
        self.assertEqual([type(op.args[0]).__name__ for op in client.await_args_list[2:]],
                         ['ViewSponsoredMessageRequest','ClickSponsoredMessageRequest'])
