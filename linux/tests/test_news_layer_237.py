"""Layer 237 wire requests and news metadata, with no Telegram connection."""
import asyncio
from datetime import datetime, timezone
from unittest import IsolatedAsyncioTestCase, skipUnless
from unittest.mock import AsyncMock

from telethon import functions, types, utils

from tg_ascii.news_feed import _posts, news_page
from tg_ascii.news_settings import NewsActions, change_request, settings_json, hidden_channels, news_interests


@skipUnless(hasattr(types, 'FeedSettings'), 'Telethon with the layer 237 feed schema is required')
class Layer237(IsolatedAsyncioTestCase):
    def setUp(self):
        self.now = datetime.fromtimestamp(600, timezone.utc)
        self.channel = types.Channel(22, 'News', types.ChatPhotoEmpty(), self.now, broadcast=True, access_hash=42)
        self.peer = utils.get_peer_id(self.channel)
        self.a = types.Message(11, types.PeerChannel(22), date=self.now, message='First')
        self.b = types.Message(12, types.PeerChannel(22), date=self.now, message='Second')
        self.config = types.FeedSettings([7], exclude_archive=True, open_added=True, expanded_view=True,
                                         for_you_translate_to_lang='en', for_you_do_not_translate_langs=['es'])
        self.settings = settings_json(self.config)
        self.client = AsyncMock(return_value=True)
        self.client.get_input_entity.return_value = types.InputPeerChannel(22, 42)

    async def test_query_refresh_bits_and_interest_position_after_group(self):
        data = types.feed.ForYouFeed([types.FeedItemMessageGroup([self.a, self.b]),
                                      types.FeedItemInterestCategories(), types.FeedItemMessage(self.b)],
                                     [self.channel], [], recommendation_id=2 ** 60 + 1)
        self.client.return_value = data
        for query, refresh, flags in [('', False, 0), ('abc', False, 1), ('', True, 2), ('abc', True, 3)]:
            meta = {}
            page = await news_page(self.client, 'for_you', first=bool(query), query=query, refresh=refresh, metadata=meta)
            request = self.client.await_args.args[0]
            self.assertIsInstance(request, functions.feed.GetForYouRequest)
            self.assertEqual(bytes(request)[:8], (0x33b8e5eb).to_bytes(4, 'little') + flags.to_bytes(4, 'little'))
            self.assertEqual(page['interests_at'], 2)
            self.assertEqual(meta['ranks'], {(self.peer, 11): 1, (self.peer, 12): 1})
            self.assertNotIn('recommendation', page)
        self.assertEqual(self.client.await_count, 4)

    async def test_mutations_preserve_unmentioned_preferences_and_can_clear_vectors(self):
        self.assertEqual(self.settings, dict(section='added', expanded=True, translate_to='en',
                         skip_languages=['es'], include_archived=False, folder_ids=[7]))
        change = lambda **kwargs: change_request(self.settings, kwargs)
        self.assertFalse(change(section='for_you').open_added)
        self.assertFalse(change(expanded=False).expanded_view)
        self.assertEqual(change(selected=[1, 2, 1]).category_ids, [1, 2])
        self.assertIsNone(change(include_archived=True).settings.filter_ids)
        clear = change(folder_ids=[])
        self.assertEqual(clear.limit, 1)
        self.assertEqual(bytes(clear.settings)[4:8], (3).to_bytes(4, 'little'))
        self.assertIsNone(change(translate_to='').translate_to_lang)
        self.assertIsNone(change(translate_to='fr').do_not_translate_langs)
        reset = change(skip_languages=[])
        self.assertEqual(reset.translate_to_lang, 'en')
        self.assertEqual(bytes(reset)[4:8], (3).to_bytes(4, 'little'))
        for invalid in [dict(folder_ids=[True]), dict(expanded=1), dict(section='other'), dict(selected=[-1]),
                        dict(expanded=True, selected=[]), dict(translate_to='/xx'), dict(skip_languages=[None])]:
            with self.assertRaises(ValueError):
                change(**invalid)

    async def test_no_double_rating_and_event_retains_recommendation_after_reading_cache(self):
        actions = NewsActions(self.client)
        rows = [dict(peer=self.peer, id=11, media='video/mp4')]
        actions.register('for_you', rows, dict(recommendation=2 ** 60 + 1, ranks={(self.peer, 11): 2}), 'news')
        actions.register('for_you', rows, {})
        for action in ('more', 'less', 'open_media'):
            await actions.act('for_you', action, self.peer, 11)
        sent = [call.args[0] for call in self.client.await_args_list]
        self.assertEqual([type(q) for q in sent], [functions.feed.LikePostRequest, functions.feed.DislikePostRequest,
                                                   functions.messages.ReportFeedEventsRequest])
        event, = sent[-1].events
        self.assertEqual((event.surface, event.action, event.kind), ('search', 'open_media', 'video'))
        self.assertEqual((event.recommendation_id, event.recommendation_rank), (2 ** 60 + 1, 2))
        for q in sent:
            self.assertTrue(bytes(q))
        with self.assertRaises(ValueError):
            await actions.act('for_you', 'more', self.peer, 999)
        with self.assertRaises(ValueError):
            await actions.act('added', 'more', self.peer, 11)

    async def test_rating_fails_once_and_stale_call_cannot_send(self):
        actions = NewsActions(self.client)
        actions.register('for_you', [dict(peer=self.peer, id=11)], {})
        self.client.side_effect = asyncio.TimeoutError()
        with self.assertRaises(asyncio.TimeoutError):
            await actions.act('for_you', 'less', self.peer, 11)
        def stale():
            raise PermissionError()
        with self.assertRaises(PermissionError):
            await actions.act('for_you', 'more', self.peer, 11, check=stale)
        self.client.assert_awaited_once()

    async def test_all_read_uses_head_and_server_order_for_equal_seconds(self):
        mark = types.FeedPosition(self.now, types.PeerChannel(22), 11)
        top = types.FeedPosition(self.now, types.PeerChannel(8), 3)
        self.client.return_value = types.feed.FeedMessages(self.config, [self.a, self.b], [self.channel], [],
                                                           read_max_position=mark, max_position=top)
        page = await news_page(self.client, 'added', first=False)
        self.assertEqual([r['unread'] for r in page['rows']], [False, True])
        actions = NewsActions(self.client)
        actions.register('added', page['rows'], {})
        await actions.act('added', 'read_all', 0, 0)
        read = self.client.await_args.args[0]
        self.assertIsInstance(read, functions.feed.ReadFeedRequest)
        self.assertEqual(bytes(read.max_position), bytes(top))

    async def test_interests_hidden_search_and_unhide(self):
        category = types.feed.InterestCategory(5, 'Travel', '🚆', 2 ** 61)
        self.client.return_value = types.feed.InterestCategories([category], [5])
        self.assertEqual((await news_interests(self.client))['categories'][0]['emoji_id'], str(2 ** 61))
        hidden = types.feed.HiddenChannel(types.PeerChannel(22), 6)
        self.client.return_value = types.feed.HiddenChannels(1, [hidden], [self.channel], [], 'next')
        self.assertEqual(await hidden_channels(self.client, '', ' News '),
                         dict(channels=[dict(peer=self.peer, channel='News')], next='next'))
        self.assertEqual(self.client.await_args.args[0].query, 'News')
        self.client.return_value = True
        actions = NewsActions(self.client)
        for action in ('hide_channel', 'show_channel'):
            await actions.act('for_you', action, self.peer, 0)
            request = self.client.await_args.args[0]
            self.assertEqual((request.channel.channel_id, request.hidden), (22, action == 'hide_channel'))
            self.assertTrue(bytes(request))

    def test_expanded_preview_filters_unsafe_links_and_protected_media(self):
        self.a.views = 27
        self.a.media = types.MessageMediaDocument(document=types.Document(1, 2, b'', self.now, 'video/mp4', 42, 1,
                                                                          [types.DocumentAttributeVideo(45, 80, 90)]))
        link = types.WebPage(1, 'https://example.test/', 'example.test', 0, title='Page', description='About')
        self.b.media = types.MessageMediaWebPage(link)
        rows = _posts([self.a, self.b], {22: self.channel})
        self.assertEqual((rows[0]['views'], rows[0]['duration']), (27, 45))
        self.assertEqual((rows[1]['url'], rows[1]['link_description']), (link.url, 'About'))
        self.a.noforwards = True
        link.url = 'javascript:example()'
        rows = _posts([self.a, self.b], {22: self.channel})
        self.assertEqual(rows[0]['duration'], 0)
        self.assertTrue(rows[0]['protected'])
        self.assertNotIn('url', rows[1])
