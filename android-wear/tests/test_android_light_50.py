"""Android screen lifetime, Wear UI batches and the complete launcher catalogue."""
import asyncio
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace as NS
from unittest import IsolatedAsyncioTestCase, TestCase
from unittest.mock import AsyncMock, Mock, patch
from xml.etree import ElementTree

from tg_ascii.logos import mobile_wordmark
from tg_ascii_mobile.native_logos import LEGACY, NATIVE_LOGOS
from tg_ascii_watch.app import Events, TgAsciiWatch, restore_chat_scroll

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / 'native/android/App'


class WearChatBatches(TestCase):
    def setUp(self):
        self.callbacks = []
        app = self.app = NS(active_account='a', screen='chat', open_peer=7, navigation=3,
                             topic=None, history_loaded=True, chat_error='', messages=[],
                             core=NS(locked=False), loop=NS(call_soon_threadsafe=self.callbacks.append,
                                                           call_soon=self.callbacks.append))
        app.on_event = TgAsciiWatch.on_event.__get__(app)
        self.draws = []
        app.show_chat = lambda scroll_to_latest=True: self.draws.append((len(app.messages), scroll_to_latest))
        self.events = Events(app)

    def send(self, kind, **data):
        self.events.put_nowait(json.dumps(dict(type=kind, account='a', data=dict(peer=7, **data))))

    def drain(self):
        while self.callbacks:
            self.callbacks.pop(0)()

    def test_one_render_per_batch_with_all_rows_and_no_duplicate_history_render(self):
        for index in range(120):
            self.send('message', message={'id': index})
        self.drain()
        self.assertEqual(self.draws, [(length, True) for length in range(20, 121, 20)])
        self.assertEqual([m['id'] for m in self.app.messages], list(range(120)))
        self.draws.clear()
        for _ in range(20):
            self.send('history', messages=self.app.messages)
        self.drain()
        self.assertEqual(self.draws, [])
        self.send('history', messages=[dict(id=119, text='edit')])
        self.drain()
        self.assertEqual(self.draws, [(120, False)])
        self.assertEqual(self.app.messages[-1]['text'], 'edit')

    def test_first_empty_history_and_failure_are_drawn(self):
        self.app.history_loaded = False
        self.send('history_error', error='offline')
        self.drain()
        self.assertEqual(self.app.chat_error, 'offline')
        self.send('history', messages=[])
        self.drain()
        self.assertEqual(self.app.chat_error, '')
        self.assertEqual(len(self.draws), 2)

    def test_no_hidden_redraw_and_only_same_unlocked_screen_receives_the_refresh(self):
        for change in ('locked', 'navigation', 'same'):
            self.app._hidden = True
            self.send('message', message={'id': change})
            self.drain()
            self.assertEqual(self.draws, [])
            self.app.core.locked = change == 'locked'
            if change == 'navigation':
                self.app.navigation += 1
            TgAsciiWatch.resume_display(self.app)
            self.app.core.locked = False
        TgAsciiWatch.resume_display(self.app)
        self.assertEqual(self.draws, [(3, True)])

    def test_delayed_layout_does_not_override_scroll_or_navigation(self):
        callbacks = []
        page = NS(vertical_position=0, max_vertical_position=530)
        self.app.main_window = NS(content=page)
        self.app.loop.call_later = lambda delay, work: callbacks.append(work)
        restore_chat_scroll(self.app, None)
        callbacks.pop(0)()
        self.assertEqual(page.vertical_position, 530)
        page.vertical_position = 117
        callbacks.pop(0)()
        self.assertEqual(page.vertical_position, 117)
        restore_chat_scroll(self.app, 350)
        self.app.main_window.content = object()
        for callback in callbacks:
            callback()
        self.assertEqual(page.vertical_position, 117)


class WearSenderImages(IsolatedAsyncioTestCase):
    async def test_one_image_per_sender_and_old_callbacks_are_ignored(self):
        owner = 'a'
        core = NS(root=Path('.'), account=owner, locked=False, avatar_file=AsyncMock(return_value='image.png'),
                  loop=asyncio.get_running_loop())
        app = NS(core=core, _picture_page=object(), open_peer=7, screen='chat', _chat_pictures={})
        pictures = app._chat_pictures
        with patch('tg_ascii.default_avatar.path', return_value='mock.png') as initials, \
                patch('toga.Image', side_effect=lambda path: object()) as decode, \
                patch('toga.ImageView', side_effect=lambda image, **kwargs: NS(image=image)):
            for index in range(120):
                TgAsciiWatch.sender_picture(app, dict(sender_id=index % 3 + 1), pictures)
            self.assertEqual(initials.call_count, 3)
            for uid in pictures:
                await TgAsciiWatch.load_sender(app, uid, owner, 7, app._picture_page)
            self.assertEqual(core.avatar_file.await_count, 3)
            self.assertEqual(decode.call_count, 6)
            for placeholder, views in pictures.values():
                self.assertEqual(len(views), 40)
                self.assertIsNot(placeholder, views[0].image)
                self.assertTrue(all(v.image is views[0].image for v in views))
            await TgAsciiWatch.load_sender(app, 1, owner, 7, object())
            self.assertEqual(core.avatar_file.await_count, 3)


class AndroidResources(TestCase):
    def test_all_launcher_variants_resolve_to_the_original_paths(self):
        spec = importlib.util.spec_from_file_location('launcher_art', ROOT / 'tools/launcher_art.py')
        art = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(art)
        variants = [choice[0] for key, choice in NATIVE_LOGOS.items() if key not in LEGACY]
        rows = ElementTree.fromstring(art.android_wordmarks(variants))
        paths = {node.attrib['name']: node.text for node in rows}
        self.assertEqual(len(paths), len(set(variants)))
        self.assertTrue(all(node.attrib['translatable'] == 'false' for node in rows))
        for key, choice in NATIVE_LOGOS.items():
            for rounded in (False, True):
                if key in LEGACY:
                    if key != 'default':
                        name = f'ic_launcher_{key}' + ('_round' if rounded else '') + '.png'
                        self.assertEqual(len(list((ROOT / 'icons/alt/android').glob('mipmap-*/' + name))), 5)
                    continue
                icon = ElementTree.fromstring(art.android_vector(choice, rounded))
                ref = icon.findall('path')[1].attrib['{http://schemas.android.com/apk/res/android}pathData']
                expected = ''.join(f'M{x},{y}H{r}V{b}H{x}Z' for x, y, r, b in mobile_wordmark(choice[0]))
                self.assertEqual(paths[ref.removeprefix('@string/')], expected)

    def test_avatar_producers_are_scoped_to_the_resource_and_costed_in_bytes(self):
        source = (APP / 'TGImageCache.kt').read_text()
        self.assertIn('value.asAndroidBitmap().allocationByteCount', source)
        self.assertIn('key(store.client, owner, chat.id, photo)', source)
        self.assertIn('remember(LocalTGResourceKey.current) { address() }', source)
        self.assertIn('produceState<ImageBitmap?>(null, url)', source)
        self.assertIn('if (value == null) value = cache.get(url)', source)
        self.assertIn('context.unregisterComponentCallbacks(callback)', source)
        for file in ('TGChatList.kt', 'TGModernChatList.kt'):
            rows = (APP / file).read_text()
            self.assertIn('rememberTGAvatar(store, chat)', rows)
            self.assertNotIn('private val avatarCache', rows)
