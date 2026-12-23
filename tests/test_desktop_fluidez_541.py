"""Desktop 5.4.1. Queued UI work and cold-start previews, without a network."""
import asyncio
from datetime import datetime, timezone
from pathlib import Path
import tempfile
from types import SimpleNamespace as NS
import unittest
from unittest.mock import Mock, patch

from telethon import types
from tg_ascii.app_dialogs import _reveal_menu_row
from tg_ascii.desktop_modern import DesktopModern
from tg_ascii.media_cache import read_through
from tg_ascii.motion import ReturnMotion, defaults
from tg_ascii.telegram_actions import activity_text
from tg_ascii.telegram_extras import TelegramExtras
from tg_ascii.telegram_features import TelegramFeatures


class CacheTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.backend = NS(client=NS(), media_cache_dir=self.root / 'one')

    async def test_only_one_photo_transfer_per_account_and_size(self):
        calls = []
        async def fetch(media, *, file, thumb, progress_callback):
            calls.append(thumb)
            await asyncio.sleep(.01)
            file.write(thumb.encode())
            return file
        self.backend.client.download_media = fetch
        photo = types.Photo(id=123, access_hash=4, file_reference=b'fixture',
                            date=datetime.now(timezone.utc), dc_id=1,
                            sizes=[types.PhotoSize(type='m', w=320, h=240, size=1)])
        async def read(index):
            return await TelegramFeatures.download_media(self.backend, photo,
                                                        self.root / f'{index}.jpg', thumbnail=True)
        results = await asyncio.gather(*(read(n) for n in range(12)))
        self.assertEqual(len(set(results)), 12)
        self.assertTrue(all(path.read_bytes() == b'm' for path in results))
        self.assertEqual(calls, ['m'])
        self.backend.media_cache_dir = self.root / 'two'
        await read(20)
        self.assertEqual(calls, ['m', 'm'])

    async def test_concurrent_header_and_chat_list_do_not_both_fetch_avatar(self):
        calls = []
        async def fetch(entity, *, file, download_big):
            calls.append(entity.photo.photo_id)
            await asyncio.sleep(.01)
            Path(file).write_bytes(b'photo')
            return file
        self.backend.client.download_profile_photo = fetch
        entity = NS(photo=NS(photo_id=31))
        result = await asyncio.gather(*(TelegramExtras.avatar(
            self.backend, 12, self.root / f'{n}.jpg', entity=entity) for n in range(5)))
        self.assertEqual(calls, [31])
        self.assertTrue(all(Path(path).read_bytes() == b'photo' for path in result))

    async def test_cancelled_leader_allows_retry_and_separate_entries_progress(self):
        event = asyncio.Event()
        async def wait():
            event.set()
            await asyncio.Event().wait()
        path = self.root / 'cached.jpg'
        task = asyncio.create_task(read_through(self.backend, path, self.root / 'first.jpg', wait))
        await asyncio.wait_for(event.wait(), 2)
        async def valid():
            target = self.root / 'ok.jpg'
            target.write_bytes(b'complete')
            return target
        waiter = asyncio.create_task(read_through(self.backend, path, self.root / 'ok.jpg', valid))
        await asyncio.wait_for(read_through(self.backend, self.root / 'other.jpg', None, valid), 2)
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task
        await asyncio.wait_for(waiter, 2)
        self.assertEqual(path.read_bytes(), b'complete')


class InterfaceTests(unittest.TestCase):
    def test_arrow_keys_do_not_scroll_visible_options(self):
        body = NS(winfo_height=lambda:400)
        canvas = NS(winfo_height=lambda:100, canvasy=lambda _:50, yview_moveto=Mock())
        button = NS(winfo_exists=lambda:True, winfo_y=lambda:110, winfo_height=lambda:30)
        _reveal_menu_row(canvas, body, button)
        canvas.yview_moveto.assert_not_called()
        button.winfo_y = lambda:130
        _reveal_menu_row(canvas, body, button)
        canvas.yview_moveto.assert_called_once_with(60/400)
        button.winfo_y = lambda:40
        _reveal_menu_row(canvas, body, button)
        canvas.yview_moveto.assert_called_with(40/400)

    @patch('tg_ascii.chat_activity.schedule_refresh')
    def test_presence_event_preserves_typing_without_reloading_header(self, refresh):
        status = types.UserStatusLastWeek()
        app = NS(ui_account='a', active=12, stage='ready', activity=Mock(), root=Mock(),
                 refresh_header=Mock(), preferences=NS(values={}), _activity_timer=5,
                 service=NS(backend=NS(_presence={12:status})))
        DesktopModern.modern_update(app, 'a', 'activity', (12, None))
        app.refresh_header.assert_not_called()
        self.assertEqual(app.header_base_status, activity_text(status))
        app.activity.set.assert_not_called()
        DesktopModern.modern_update(app, 'a', 'activity', (12, ''))
        app.activity.set.assert_called_once_with(activity_text(status))
        app.root.after_cancel.assert_called_once_with(5)

    def test_return_discards_missed_frames(self):
        widget = Mock()
        finish, update = Mock(), Mock()
        with patch('tg_ascii.motion.time.monotonic', return_value=3) as clock:
            ReturnMotion(widget, -80, update, finish, defaults()['events']['swipe_reply'])
            clock.return_value = 4
            widget.after.call_args.args[1]()
        finish.assert_called_once()
        update.assert_called_with(0)
        widget.after.assert_called_once()

    @patch('tg_ascii.transitions.motion_allowed', return_value=True)
    def test_repainted_row_rejoins_in_flight_chat_transition(self, allowed):
        from tg_ascii.transitions import SLIDE_PX, SLIDE_TAG, slide_in
        canvas = Mock(_tg_slide=None)
        tween = slide_in(None, canvas)
        tween.update(.5)
        tween.join('message:21')
        canvas.move.assert_called_with('message:21', round(SLIDE_PX / 2), 0)
        canvas.addtag_withtag.assert_called_once_with(SLIDE_TAG, 'message:21')
        tween.cancel()
        tween.finish()
        canvas.move.assert_called_with(SLIDE_TAG, -round(SLIDE_PX / 2), 0)
        self.assertIsNone(canvas._tg_slide)
