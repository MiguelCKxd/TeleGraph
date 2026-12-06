"""3.5 (11): stories on the watches. The phone answers the same small requests the Apple Watch's own
connection does, for the account that asked, with a preview small enough for the watch link."""
import asyncio
import base64
import datetime as dt
import importlib.util
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, Mock, patch

from telethon import functions, types
from tg_ascii_mobile import watch_stories
from tg_ascii_mobile.core import Core

NOW = dt.datetime(2026, 12, 6, 12, tzinfo=dt.timezone.utc)
ROOT = Path(__file__).resolve().parents[1]


def photo(*sizes):
    return types.MessageMediaPhoto(photo=types.Photo(1, 2, b'', NOW, list(sizes), 2))


class WatchStoryRequestTests(IsolatedAsyncioTestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.core = Core(Path(temporary.name), 'iOS')
        self.core.loop.close()
        self.client = AsyncMock()
        self.client.get_peer_id.return_value = 99
        self.client.get_input_entity.side_effect = lambda peer: types.InputPeerUser(int(peer), 0)
        self.core.accounts = SimpleNamespace(current='qa', services={'qa': SimpleNamespace(backend=SimpleNamespace(client=self.client))})
        self.core.stage = 'ready'
        self.core.feature = Mock(return_value=True)
        self.core.text = str

    def sent(self, kind):
        return [call.args[0] for call in self.client.await_args_list if call.args and isinstance(call.args[0], kind)]

    async def test_list_is_compact_and_grouped(self):
        item = types.StoryItem(3, NOW, NOW, photo(), caption='x' * 500)
        self.client.return_value = types.stories.AllStories(
            1, 'state', [types.PeerStories(types.PeerUser(14), [item], max_read_id=1)], [],
            [types.User(14, first_name='Ana')], types.StoriesStealthMode())
        answer = await self.core.watch_request({'op': 'stories', 'account': 'qa'})
        self.assertEqual(answer['account'], 'qa')
        groups = answer['groups']
        self.assertEqual([(g['peer'], g['name'], g['unread']) for g in groups], [(14, 'Ana', True)])
        self.assertEqual(set(groups[0]['stories'][0]), {'id', 'kind', 'caption', 'date', 'reaction', 'views'})
        self.assertEqual(len(groups[0]['stories'][0]['caption']), watch_stories.CAPTION)

    async def test_preview_uses_the_largest_thumbnail_that_fits(self):
        small = types.PhotoSize('s', 90, 160, 3000)
        middle = types.PhotoSize('m', 320, 568, 30000)
        large = types.PhotoSize('y', 1080, 1920, 300000)
        self.assertIs(watch_stories.preview_thumb(photo(small, large, middle)), middle)
        self.assertIs(watch_stories.preview_thumb(photo(large)), large)
        item = types.StoryItem(3, NOW, NOW, photo(small, middle, large), caption='Hola')
        self.client.return_value = SimpleNamespace(stories=[item])
        self.client.download_media.return_value = b'jpeg'
        answer = await self.core.watch_request({'op': 'story_preview', 'account': 'qa', 'peer': 14, 'id': 3})
        self.assertEqual(answer, {'image': base64.b64encode(b'jpeg').decode(), 'caption': 'Hola'})
        self.assertIs(self.client.download_media.await_args.kwargs['thumb'], middle)
        self.client.download_media.return_value = b'x' * (watch_stories.PREVIEW + 1)
        self.assertNotIn('image', await self.core.watch_request({'op': 'story_preview', 'account': 'qa', 'peer': 14, 'id': 3}))

    async def test_seen_react_and_reply(self):
        self.assertEqual(await self.core.watch_request({'op': 'story_seen', 'account': 'qa', 'peer': 14, 'id': 3}), {'ok': True})
        self.assertEqual(self.sent(functions.stories.ReadStoriesRequest)[0].max_id, 3)
        self.assertEqual(await self.core.watch_request({'op': 'story_react', 'account': 'qa', 'peer': 14, 'id': 3, 'emoji': '🔥'}),
                         {'reaction': '🔥'})
        with self.assertRaises(ValueError):
            await self.core.watch_request({'op': 'story_react', 'account': 'qa', 'peer': 14, 'id': 3, 'emoji': 'texto'})
        await self.core.watch_request({'op': 'story_reply', 'account': 'qa', 'peer': 14, 'id': 3, 'text': 'Bonita'})
        self.assertEqual(self.sent(functions.messages.SendMessageRequest)[0].reply_to, types.InputReplyToStory(types.InputPeerUser(14, 0), 3))

    async def test_requests_for_another_account_are_refused(self):
        for op in watch_stories.OPS:
            with self.subTest(op=op), self.assertRaisesRegex(ValueError, 'account changed'):
                await self.core.watch_request({'op': op, 'account': 'other', 'peer': 14, 'id': 3})
        self.client.assert_not_awaited()

    async def test_disabled_stories_are_refused(self):
        self.core.feature = Mock(return_value=False)
        with self.assertRaises(PermissionError):
            await self.core.watch_request({'op': 'stories', 'account': 'qa'})

    def test_apple_watch_package_ships_the_story_modules(self):
        script = (ROOT / 'tools' / 'add_watch_target.py').read_text()
        self.assertIn("'watch_stories.py', 'story_actions.py'", script)
        own = (ROOT / 'watch' / 'python' / 'tgwatch' / '__init__.py').read_text()
        self.assertIn('from .watch_stories import watch_stories_request', own)


class WearStoryScreenTests(IsolatedAsyncioTestCase):
    def groups(self):
        return [{'peer': 14, 'name': 'Ana', 'own': False, 'kind': 'user', 'unread': True, 'read_max': 1,
                 'stories': [{'id': 1, 'kind': 'photo', 'caption': '', 'date': 0, 'reaction': None, 'views': None},
                             {'id': 2, 'kind': 'photo', 'caption': 'Hola', 'date': 0, 'reaction': None, 'views': None}]},
                {'peer': -100, 'name': 'Canal', 'own': False, 'kind': 'channel', 'unread': False, 'read_max': 9,
                 'stories': [{'id': 9, 'kind': 'video', 'caption': '', 'date': 0, 'reaction': None, 'views': None}]}]

    def test_story_opens_at_first_new_one_marks_it_seen_and_moves_on(self):
        from tg_ascii_watch.app import TgAsciiWatch
        app = SimpleNamespace(active_account='qa', navigation=0, story_groups=self.groups(), run=Mock(),
                              loop=SimpleNamespace(create_task=lambda coro: coro.close()),
                              page=Mock(), button=Mock(), label=Mock(), text_input=Mock(), draw_stories=Mock(),
                              fresh_stories=TgAsciiWatch.fresh_stories)
        app.open_story = lambda *args: TgAsciiWatch.open_story(app, *args)
        app.react_story = Mock()
        import tg_ascii_watch.app as wear
        with patch.object(wear, 'toga', SimpleNamespace(ImageView=Mock(), Box=Mock(), Image=Mock())):
            app.open_story(0)
            self.assertEqual(app.screen, 'story')
            request = app.run.call_args.kwargs['request']
            self.assertEqual((request['op'], request['id']), ('story_seen', 2))
            self.assertEqual(app.story_groups[0]['read_max'], 2)
            self.assertFalse(app.story_groups[0]['unread'])
            app.run.reset_mock()
            app.open_story(0, 2)            # past Ana's last story: the channel's first one
            self.assertEqual(app.run.call_count, 0)  # the channel's story was already seen
            app.open_story(1, 1)            # past the last account: back to the list
            app.draw_stories.assert_called_once_with()
