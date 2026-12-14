"""News settings, account isolation and preview requests with synthetic MTProto replies."""
import tempfile
from datetime import datetime, timezone
from importlib.util import find_spec
from pathlib import Path
from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase, skipUnless
from unittest.mock import AsyncMock, Mock, patch

from telethon import functions, types, utils

from tg_ascii_mobile.news import MobileNews
from tg_ascii_mobile.news_language import batches, to_translate


class NewsFixture(MobileNews):
    account = 'one'
    stage = 'ready'
    locked = False
    in_background = False
    _push_generation = 1
    text = staticmethod(str)


@skipUnless(hasattr(types, 'FeedSettings'), 'Requires Telethon layer 237')
class AccountNews(IsolatedAsyncioTestCase):
    def setUp(self):
        self.core = NewsFixture()
        self.core.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.core.emit = Mock()
        self.client = AsyncMock()
        self.client.add_event_handler = Mock()
        self.client.get_input_entity.return_value = types.InputPeerChannel(23, 8)
        self.core.backend = SimpleNamespace(client=self.client, folders=AsyncMock(return_value=[
            SimpleNamespace(id=4, title=types.TextWithEntities('Viajes', []))]))
        now = datetime.fromtimestamp(144, timezone.utc)
        self.channel = types.Channel(23, 'News', types.ChatPhotoEmpty(), now, broadcast=True, access_hash=8)
        self.peer = utils.get_peer_id(self.channel)
        self.message = types.Message(21, types.PeerChannel(23), date=now, message='Example')
        self.row = dict(peer=self.peer, id=21, channel='News', text='Example', unread=True)
        self.config = types.FeedSettings([4], open_added=True)

    async def test_external_settings_accepted_only_for_active_account(self):
        interests = types.feed.InterestCategories([types.feed.InterestCategory(1, 'Travel')], [1])
        self.client.side_effect = [self.config, interests, self.config]
        prefs = await self.core.api_news_settings('one', details=True)
        self.assertEqual(prefs['folders'], [dict(id=4, title='Viajes')])
        self.assertEqual(prefs['selected'], [1])
        self.assertEqual(prefs['section'], 'added')
        await self.core.api_news_settings('one')
        self.client.add_event_handler.assert_called_once()
        callback = self.client.add_event_handler.call_args.args[0]
        self.core._keep_news('one', 'for_you', [self.row])
        change = types.UpdateForYouSettings(types.FeedSettings([], expanded_view=True))
        self.core.account = 'two'
        await callback(change)
        self.core.emit.assert_not_called()
        self.core.account = 'one'
        await callback(change)
        await callback(change)
        self.core.emit.assert_called_once()
        name, settings = self.core.emit.call_args.args
        self.assertEqual(name, 'news_settings')
        self.assertTrue(settings['expanded'])
        self.assertFalse(self.core._news_kept('one', 'for_you').exists())

    async def test_changes_get_server_reply_and_interests_clear_only_for_you(self):
        self.client.side_effect = [self.config, types.feed.FeedMessages(types.FeedSettings([]), [], [], []), True]
        result = await self.core.api_news_update('one', dict(folder_ids=[]))
        self.assertEqual(result['folder_ids'], [])
        self.assertIsInstance(self.client.await_args.args[0], functions.feed.GetFeedRequest)
        for tab in ('added', 'for_you'):
            self.core._keep_news('one', tab, [self.row])
        result = await self.core.api_news_update('one', dict(selected=[]))
        self.assertEqual(result['selected'], [])
        self.assertTrue(self.core._news_kept('one', 'added').exists())
        self.assertFalse(self.core._news_kept('one', 'for_you').exists())

    async def test_change_during_entity_resolution_prevents_mutation(self):
        self.core._keep_news('one', 'for_you', [self.row])
        await self.core.api_news_kept('one', 'for_you')
        async def replace_account(peer):
            self.core.account = 'two'
            return types.InputPeerChannel(23, 8)
        self.client.get_input_entity.side_effect = replace_account
        with self.assertRaises(PermissionError):
            await self.core.api_news_action('one', 'for_you', 'less', self.peer, 21)
        self.client.assert_not_awaited()

    async def test_preview_uses_only_history_and_filters_before_display(self):
        self.core._keep_news('one', 'added', [self.row])
        await self.core.api_news_kept('one', 'added')
        self.client.return_value = types.messages.Messages([self.message], [], [self.channel], [])
        with self.assertRaises(ValueError):
            await self.core.api_news_preview('one', self.peer, 99)
        result = await self.core.api_news_preview('one', self.peer, 21)
        self.assertEqual(result['rows'][0]['text'], 'Example')
        self.message.restriction_reason = [types.RestrictionReason('ios', 'restricted', 'Unavailable')]
        with patch('tg_ascii_mobile.store_restrictions.STORE', 'appstore'):
            self.assertEqual(await self.core.api_news_preview('one', self.peer, 21), dict(rows=[]))
        for call in self.client.await_args_list:
            self.assertIsInstance(call.args[0], functions.messages.GetHistoryRequest)

    async def test_ratings_filters_and_mark_read_persist_in_first_page_caches(self):
        self.client.return_value = True
        for tab in ('for_you', 'added'):
            self.core._keep_news('one', tab, [self.row, dict(self.row, id=22)])
            await self.core.api_news_kept('one', tab)
        await self.core.api_news_action('one', 'for_you', 'less', self.peer, 21)
        self.client.return_value = types.feed.FeedMessages(self.config, [self.message], [], [])
        await self.core.api_news_action('one', 'added', 'read_all')
        self.assertIsInstance(self.client.await_args.args[0], functions.feed.ReadFeedRequest)
        self.client.return_value = True
        for tab in ('for_you', 'added'):
            rows = (await self.core.api_news_kept('one', tab))['rows']
            self.assertEqual([(r['id'], r['unread']) for r in rows], [(22, tab != 'added')])
        with self.assertRaises(ValueError):
            await self.core.api_news_action('one', 'for_you', 'hide_channel', self.peer - 1)
        await self.core.api_news_action('one', 'for_you', 'hide_channel', self.peer)
        await self.core.api_news_action('one', 'for_you', 'show_channel', self.peer)
        for tab in ('for_you', 'added'):
            self.assertEqual((await self.core.api_news_kept('one', tab))['rows'], [])

    async def test_search_does_not_replace_cache_and_never_asks_for_ads(self):
        self.core._keep_news('one', 'for_you', [dict(self.row, id=12)])
        self.client.return_value = types.feed.ForYouFeed([types.FeedItemMessage(self.message)], [self.channel], [])
        result = await self.core.api_news_page('one', 'for_you', query=' example ', refresh=True)
        self.assertEqual(result['rows'][0]['id'], 21)
        self.assertEqual(self.client.await_args.args[0].query, 'example')
        self.assertEqual((await self.core.api_news_kept('one', 'for_you'))['rows'][0]['id'], 12)
        self.client.assert_awaited_once()

    async def test_translate_uses_ids_keeps_original_and_survives_timeout(self):
        feed = types.feed.ForYouFeed([types.FeedItemMessage(self.message)], [self.channel], [])
        self.client.side_effect = [types.FeedSettings([], for_you_translate_to_lang='es'), feed,
                                   types.messages.TranslateResult([types.TextWithEntities('Ejemplo', [])]),
                                   feed, TimeoutError()]
        await self.core.api_news_settings('one')
        with patch('tg_ascii_mobile.news_language.to_translate', lambda rows, settings: rows):
            row, = (await self.core.api_news_page('one', 'for_you', first=False))['rows']
            self.assertEqual((row['text'], row['original']), ('Ejemplo', 'Example'))
            request = self.client.await_args.args[0]
            self.assertIsInstance(request, functions.feed.TranslatePostsRequest)
            self.assertEqual((request.to_lang, request.posts[0].msg_id), ('es', 21))
            self.assertNotIn(b'Example', bytes(request))
            row, = (await self.core.api_news_page('one', 'for_you', first=False))['rows']
            self.assertEqual(row['text'], 'Example')
            self.assertNotIn('original', row)

    def test_translation_count_and_utf16_budget(self):
        posts = [dict(text='🍊' * 15999)] + [dict(text='abc')] * 22
        self.assertEqual([len(g) for g in batches(posts)], [1, 20, 2])

    @skipUnless(find_spec('langdetect'), 'Requires the mobile language profiles')
    def test_language_exclusions_and_protected_content(self):
        english = dict(text='A little story about the people who live near the beautiful little city.')
        rows = [english, dict(english, protected=True), dict(text='¿Qué es lo que estamos haciendo hoy? Vamos al parque.'),
                dict(text='Voici un exemple de nouvelle en français.'), dict(text='•• secret')]
        self.assertEqual(to_translate(rows, dict(translate_to='es', skip_languages=['fr-CA'])), [english])
