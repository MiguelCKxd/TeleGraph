"""5.4.1 – Android list projection and Wear OS race regressions. Offline fake widgets only."""
import asyncio
from pathlib import Path
from types import SimpleNamespace as NS
from unittest import IsolatedAsyncioTestCase, TestCase
from unittest.mock import AsyncMock, Mock, patch

import tg_ascii_watch.app as wear

APP = Path(__file__).resolve().parents[1] / 'native/android/App'


class NativeLists(TestCase):
    def test_both_window_roots_project_one_owner_and_media_state(self):
        for name in ('TGRoot.kt', 'TGWindowsHost.kt'):
            root = (APP / name).read_text()
            self.assertIn('LocalTGAvatarOwner provides state.account?.takeUnless { state.locked }', root)
            self.assertIn('LocalTGPreviewOwner provides state.account?.takeIf { !state.locked && state.inlineMedia }', root)
            self.assertIn('LocalTGMediaShell provides state.mediaShell()', root)
            self.assertIn('LocalTGResourceKey provides state.resourceKey', root)
        for name in ('TGMedia.kt', 'TGImageCache.kt', 'TGStickerMotion.kt'):
            self.assertNotIn('.collectAsState(', (APP / name).read_text())
        self.assertIn('LocalTGPreviewOwner.current', (APP / 'TGListPreview.kt').read_text())

    def test_news_swipe_does_not_size_the_post_or_let_a_tap_repeat_an_action(self):
        source = (APP / 'TGNewsViews.kt').read_text()
        self.assertIn('if (ads.isEmpty()) return', source)
        row = source[source.index('private fun TGNewsRow('):source.index('private fun TGNewsPostLayout(')]
        self.assertIn('derivedStateOf { shift.compareTo(0f) }', row)
        self.assertIn('Box(Modifier.matchParentSize()', row)
        self.assertIn('if (!dragging) break', row)
        self.assertIn('if (theme.reduceMotion) shift = 0f', row)
        self.assertIn('.graphicsLayer { translationX = shift }', row)


class WearScreenTests(IsolatedAsyncioTestCase):
    def test_old_predraw_and_timer_do_not_pull_a_reused_page(self):
        page = NS(vertical_position=0, max_vertical_position=500)
        app = NS(main_window=NS(content=page), screen='chat', loop=None)
        before_draw, timers = [], []
        with patch.object(wear, 'after_layout', lambda a, p, f: before_draw.append(f)), \
             patch.object(wear, 'watch_timer', lambda loop, dt, f: timers.append(f)):
            wear.restore_chat_scroll(app, None)
            wear.restore_chat_scroll(app, 87)
            before_draw[1]()
            before_draw[0]()
            self.assertEqual(page.vertical_position, 87)
            page.vertical_position = 111
            timers[2]()
            page.vertical_position = 87
            page.max_vertical_position = 42
            timers[3]()
            self.assertEqual(page.vertical_position, 87)

    async def test_receipt_burst_reuses_decoded_avatar_and_rejects_late_answers(self):
        core = NS(root=Path('.'), account='A', locked=False, avatar_file=AsyncMock(return_value='image.png'),
                  loop=asyncio.get_running_loop())
        cache = NS(images={}, retry={}, loading=set())
        app = NS(core=core, _picture_page=cache, _senders=cache, open_peer=1, screen='chat', _chat_pictures={})
        with patch('tg_ascii.default_avatar.path', return_value='mock.png') as initials, \
             patch('toga.Image', side_effect=lambda path: object()) as decode, \
             patch('toga.ImageView', side_effect=lambda image, **kwargs: NS(image=image)):
            for step in range(10):
                app._chat_pictures = {}
                for index in range(120):
                    wear.TgAsciiWatch.sender_picture(app, dict(sender_id=index % 3 + 1), app._chat_pictures)
                await asyncio.gather(*(wear.TgAsciiWatch.load_sender(app, uid, 'A', 1, cache)
                                       for uid in (1, 2, 1, 3, 2)))
                for uid, (_, views) in app._chat_pictures.items():
                    self.assertTrue(all(v.image is cache.images[uid] for v in views))
            self.assertEqual((core.avatar_file.await_count, initials.call_count, decode.call_count), (3, 3, 6))
            app.core.account = 'B'
            cache.retry.clear()
            await wear.TgAsciiWatch.load_sender(app, 1, 'A', 1, cache)
            self.assertEqual(core.avatar_file.await_count, 3)

    async def test_pagination_cannot_replace_details_or_submit_for_a_new_account(self):
        queued = []
        app = NS(screen='chat', loading_older=False, active_account='A', open_peer=7, navigation=3,
                 messages=[{'id': 5}], loop=NS(create_task=queued.append), show_chat=Mock(),
                 call=AsyncMock(return_value=[{'id': 3}, {'id': 3}, {'id': 4}]), core=NS(locked=False))
        wear.TgAsciiWatch.load_older(app)
        app.screen = 'message_details'
        await queued.pop()
        self.assertEqual([x['id'] for x in app.messages], [3, 4, 5])
        self.assertEqual(app.show_chat.call_count, 1)
        app.screen = 'chat'
        wear.TgAsciiWatch.load_older(app)
        app.active_account = 'B'
        await queued.pop()
        self.assertEqual(app.call.await_count, 1)
