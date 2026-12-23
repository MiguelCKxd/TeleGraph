"""4.3, point 9: albums as Telegram sends them. More than 10 files go out as consecutive albums of up to 10;
the written text goes on the first file and a caption set on one photo in the editor stays on that photo."""
import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase, TestCase
from unittest.mock import AsyncMock, MagicMock

from telethon.tl import functions, types
from tg_ascii.outbox import Outbox, build_operation
from tg_ascii.message_tools import MessageTools
from tg_ascii_mobile.album_captions import AlbumCaptions, album_delivery
from tg_ascii_mobile.core import Core

PHOTOS = 23  # three albums: 10 + 10 + 3


class AlbumSending(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.core = Core(self.root, 'iOS')
        self.core.loop.close()
        self.core.loop = asyncio.get_running_loop()
        backend = SimpleNamespace(save_draft=AsyncMock(), fetch_drafts=AsyncMock(return_value={}), _protected_drafts=set())
        self.core.accounts = SimpleNamespace(current='first', services={'first': SimpleNamespace(backend=backend)})
        self.core.stage = 'ready'
        self.host = SimpleNamespace(demo=False, closed=True, service=SimpleNamespace(root=self.root))
        self.core.outbox = Outbox(self.host)
        self.keys = []
        for index in range(PHOTOS):
            path = self.core.staging_path(f'photo{index}.jpg')
            path.write_bytes(b'photo %d' % index)
            self.keys.append(path.name)

    async def asyncTearDown(self):
        for task in list(self.core.draft_jobs.values()):
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)

    async def test_all_albums_have_one_commit_and_a_failed_commit_enqueues_nothing(self):
        from unittest.mock import patch
        from tg_ascii import preferences
        async def submit():
            return await self.core.api_send_files(10, self.keys, caption='album', account='first')
        with patch.object(preferences, 'write_json', side_effect=OSError('full')):
            with self.assertRaises(OSError):
                await submit()
        self.assertEqual(self.core.outbox.items, [])
        self.assertEqual(Outbox(self.host).items, [])
        with patch.object(preferences, 'write_json', wraps=preferences.write_json) as write:
            await submit()
        self.assertEqual(sum(call.args[0] == self.core.outbox.path for call in write.call_args_list), 1)
        self.assertEqual([len(item.paths) for item in Outbox(self.host).items], [10, 10, 3])

    async def test_more_than_ten_go_as_several_albums(self):
        captions = [''] * PHOTOS
        captions[3] = 'la cuarta'
        captions[10] = 'empieza el segundo'
        captions[12] = 'una del segundo'
        result = await self.core.api_send_files(10, self.keys, caption='Hola', account='first', captions=captions)
        items = Outbox(self.host).items
        self.assertEqual([len(item.paths) for item in items], [10, 10, 3])
        self.assertEqual(result['keys'], [item.key for item in self.core.outbox.items])
        self.assertEqual(items[0].text, 'Hola')
        # The next album's text is its own first photo's caption; what was written is not repeated.
        self.assertEqual(items[1].text, 'empieza el segundo')
        self.assertEqual(items[2].text, '')
        self.assertIsNone(items[1].reply_to)
        own = self.core.album_captions.for_paths(items[0].paths)
        self.assertEqual(own[3], 'la cuarta')
        self.assertEqual(self.core.album_captions.for_paths(items[1].paths)[2], 'una del segundo')

    async def test_captions_reach_the_album_request(self):
        await self.core.api_send_files(10, self.keys[:3], caption='Hola', account='first', captions=['', 'dos', ''])
        item = Outbox(self.host).items[0]
        tools = MessageTools.__new__(MessageTools)
        tools.client = SimpleNamespace(send_file=AsyncMock(return_value=[]))
        tools.message = MagicMock()
        await build_operation(album_delivery(tools, item, self.core.album_captions), item)
        self.assertEqual(tools.client.send_file.await_args.kwargs['caption'], ['Hola', 'dos', ''])

    async def test_forum_topic_albums_get_the_captions_too(self):
        client = AsyncMock()
        delivery = album_delivery(SimpleNamespace(client=client), SimpleNamespace(paths=['a', 'b']),
                                  SimpleNamespace(for_paths=lambda paths: ['', 'segunda']))
        media = types.InputMediaEmpty()
        request = functions.messages.SendMultiMediaRequest(
            types.InputPeerSelf(), [types.InputSingleMedia(media, message='uno'), types.InputSingleMedia(media, message='')])
        await delivery.client(request)
        self.assertEqual([single.message for single in client.await_args.args[0].multi_media], ['uno', 'segunda'])

    async def test_nothing_changes_without_own_captions(self):
        backend = object()
        captions = AlbumCaptions(self.root / 'mobile')
        self.assertIs(album_delivery(backend, SimpleNamespace(paths=['a', 'b']), captions), backend)
        self.assertIs(album_delivery(backend, SimpleNamespace(paths=['a']), captions), backend)
        await self.core.api_send_files(10, self.keys[:2], caption='Hola', account='first')
        self.assertFalse((self.root / 'mobile' / 'album-captions.json').exists())


ROOT = Path(__file__).resolve().parents[1]
IOS = ROOT / 'native/ios/App'
ANDROID = ROOT / 'native/android/App'


def source(path: Path) -> str:
    return path.read_text('utf-8')


class AlbumScreens(TestCase):
    """The apps draw an album as one message, answer it whole or one photo, and choose it whole or by photo."""

    def test_rows_join_an_album_under_its_first_photo(self):
        self.assertIn('albumItems', source(IOS / 'TGConversation.swift'))
        lines = source(ANDROID / 'TGChatView.kt')
        self.assertIn('albumItems = messages.subList(at, at + count)', lines)
        self.assertIn('fun rowMessage(id: Long)', lines)

    def test_both_apps_lay_the_grid_out_like_telegram(self):
        for path in (IOS / 'TGAlbum.swift', ANDROID / 'TGAlbum.kt'):
            text = source(path)
            self.assertIn('TGAlbumGrid', text)
            self.assertIn('TGPickCircle', text)
        android = source(ANDROID / 'TGAlbum.kt')
        self.assertIn('if (left == 2 || left == 4) 2 else minOf(3, left)', android)

    def test_reply_to_one_photo_in_every_menu(self):
        for path in (IOS / 'TGModernChatView.swift', IOS / 'TGChatView.swift'):
            self.assertIn('TGMenuCommands(', source(path), path.name)
        for path in (IOS / 'TGMessageMenu.swift', ANDROID / 'TGModernChatView.kt', ANDROID / 'TGChatView.kt'):
            self.assertIn('"Reply to photo"', source(path), path.name)
            self.assertIn('"Select {count} items"', source(path), path.name)
        self.assertIn('val reply: ((TGMessage) -> Unit)?', source(ANDROID / 'TGViewer.kt'))

    def test_choosing_takes_the_album_or_one_photo(self):
        for path in (ANDROID / 'TGModernChatView.kt', ANDROID / 'TGChatView.kt'):
            text = source(path)
            self.assertIn('toggleSelected(message.albumIds)', text, path.name)
            self.assertIn('toggleSelected(listOf(id))', text, path.name)
        model = source(ANDROID / 'TGConversation.kt')
        self.assertIn('fun toggleSelected(ids: List<Long>)', model)
        self.assertIn('api.deleteMany(', model)

    def test_reactions_and_text_come_from_the_right_photo(self):
        for path in (ANDROID / 'TGModernChatView.kt', ANDROID / 'TGChatView.kt'):
            text = source(path)
            self.assertIn('albumReactor', text, path.name)
            self.assertIn('albumCarrier', text, path.name)

    def test_android_sends_up_to_100_with_each_photo_text(self):
        model = source(ANDROID / 'TGConversation.kt')
        self.assertIn('internal const val MAX_ATTACHMENTS = 100', model)
        self.assertIn('captions = captions', model)
        self.assertIn('fun setOwnCaption(key: String, text: String)', model)
        self.assertIn('start.ownsCaption(photo.key)', source(ANDROID / 'TGPhotoEditor.kt'))
        self.assertIn('jint(min(100, limit))', source(ROOT / 'src/tg_ascii_mobile/app.py'))

    def test_the_keyboard_can_be_hidden_on_iphone(self):
        for path in (IOS / 'TGModernChatView.swift', IOS / 'TGChatView.swift'):
            self.assertIn('TGKeyboardDismiss(', source(path), path.name)
        self.assertIn('"Hide keyboard"', source(IOS / 'TGAlbum.swift'))
