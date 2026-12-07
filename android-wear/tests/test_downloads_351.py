"""3.5.1: pause/resume/delete/dismiss downloads, APK/gallery openers, and notification/download histories."""
import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace as NS
import unittest
from unittest.mock import AsyncMock

from tg_ascii.notification_history import NotificationHistory
from tg_ascii_mobile.download_manager import DownloadManager

SRC = Path(__file__).resolve().parents[1] / 'src' / 'tg_ascii_mobile'


class MobileDownloadsAndHistory351Tests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.media = NS()
        self.message = NS(media=self.media, file=NS(name='app-release.apk', size=16))
        self.backend = NS(
            checked_message=AsyncMock(return_value=self.message),
            client=NS(get_entity=AsyncMock(return_value=NS())),
        )
        self.events = []
        self.core = NS(
            root=self.root,
            account='a',
            backend=self.backend,
            locked=False,
            system='Android',
            emit=lambda ev, payload: self.events.append((ev, payload)),
            _media_index=AsyncMock(return_value={}),
            open_file_with_system=AsyncMock(return_value={'opened': True}),
        )
        self.core.accounts = NS(services={'a': NS(backend=self.backend)})
        self.manager = DownloadManager(self.core)
        self.addAsyncCleanup(self.manager.close)

    async def test_pause_keeps_partial_and_resume_finishes_then_records_history(self):
        started = asyncio.Event()
        gate = asyncio.Event()

        async def transfer(media, path, *, progress, quality, partial_path=None):
            if partial_path and not partial_path.exists():
                partial_path.write_bytes(b'01234567')
                progress(8, 16)
                started.set()
                await gate.wait()
            existing = partial_path.read_bytes() if partial_path and partial_path.exists() else b''
            self.assertEqual(existing, b'01234567')
            path.write_bytes(existing + b'89abcdef')
            progress(16, 16)
            return path

        self.backend.download_media = transfer  # A real signature: the manager passes partial_path only if declared.
        snap = self.manager.start(42, 7, 'a', name='app-release.apk')
        await started.wait()
        paused = await self.manager.pause(snap['id'], 'a')
        self.assertEqual(paused['state'], 'paused')
        job = self.manager.get(snap['id'], 'a')
        self.assertTrue(job.partial_path.is_file())
        gate.set()
        resumed = self.manager.resume(snap['id'], 'a')
        self.assertEqual(resumed['state'], 'queued')
        await asyncio.wait_for(job.task, 2)
        self.assertEqual(job.state, 'ready')
        self.assertEqual(job.path.read_bytes(), b'0123456789abcdef')
        rows = self.manager.history.rows('a')
        self.assertEqual(len(rows), 1)
        self.assertEqual((rows[0]['name'], rows[0]['state']), ('app-release.apk', 'ready'))

    async def test_dismiss_and_delete_file_behavior(self):
        async def transfer(media, path, *, progress, quality, partial_path=None):
            path.write_bytes(b'0123456789abcdef')
            progress(16, 16)
            return path

        self.backend.download_media = transfer  # A real signature: the manager passes partial_path only if declared.
        snap1 = self.manager.start(42, 1, 'a', name='keep.bin')
        await asyncio.wait_for(self.manager.jobs[snap1['id']].task, 2)
        kept_path = self.manager.jobs[snap1['id']].path
        self.manager.dismiss(snap1['id'], 'a')
        self.assertNotIn(snap1['id'], self.manager.jobs)
        self.assertTrue(kept_path.is_file())

        snap2 = self.manager.start(42, 2, 'a', name='drop.bin')
        await asyncio.wait_for(self.manager.jobs[snap2['id']].task, 2)
        dropped_path = self.manager.jobs[snap2['id']].path
        await self.manager.delete_file(snap2['id'], 'a')
        self.assertNotIn(snap2['id'], self.manager.jobs)
        self.assertFalse(dropped_path.exists())

    def test_notification_history_and_ui_wiring(self):
        hist = NotificationHistory(self.root / 'n.sqlite3')
        hist.record('submitted', 'live', 'a:1:2', 'Hola mundo')
        rows = hist.rows()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][4], 'Hola mundo')
        hist.close()

        app_py = (SRC / 'app.py').read_text('utf-8')
        self.assertIn('application/vnd.android.package-archive', app_py)
        self.assertIn('PHPhotoLibrary', app_py)
        self.assertIn('UIDocumentPickerViewController', app_py)
        self.assertIn("kind in ('choose', 'save')", app_py)

        downloads_js = (SRC / 'web' / 'downloads.js').read_text('utf-8')
        self.assertIn("control(item.id, 'pause')", downloads_js)
        self.assertIn("control(item.id, 'resume')", downloads_js)
        self.assertIn("control(item.id, 'dismiss')", downloads_js)
        self.assertIn("confirmDelete(item.id)", downloads_js)  # A saved file is deleted only after asking.
        self.assertIn("api('download_delete'", downloads_js)
        self.assertIn('Guardar en galería', downloads_js)

        app_js = (SRC / 'web' / 'app.js').read_text('utf-8')
        self.assertIn('openNotificationHistory', app_js)
        self.assertIn('openDownloadHistory', app_js)

    async def test_resume_while_pausing_cannot_start_a_second_attempt(self):
        # Pause used to report 'paused' before the old attempt stopped. A resume
        # in that gap launched a second attempt; the first then took the
        # cancelled branch and deleted the directory the new one was writing.
        started = asyncio.Event()

        async def transfer(media, path, *, progress, quality, partial_path=None):
            if not started.is_set():
                partial_path.write_bytes(b'01234567')
                progress(8, 16)
                started.set()
                try:
                    await asyncio.Event().wait()
                finally:
                    await asyncio.sleep(0.02)  # The file writer still closing.
            path.write_bytes(partial_path.read_bytes() + b'89abcdef')
            progress(16, 16)
            return path

        self.backend.download_media = transfer  # A real signature: the manager passes partial_path only if declared.
        snap = self.manager.start(42, 9, 'a', name='movie.mp4')
        job = self.manager.get(snap['id'], 'a')
        await started.wait()
        pausing = asyncio.create_task(self.manager.pause(snap['id'], 'a'))
        await asyncio.sleep(0)
        self.assertEqual(job.state, 'pausing')
        attempt = job.attempt
        self.assertEqual(self.manager.resume(snap['id'], 'a')['state'], 'pausing')
        self.assertEqual(job.attempt, attempt)
        self.assertEqual((await pausing)['state'], 'paused')
        self.assertTrue(job.partial_path.is_file())
        self.manager.resume(snap['id'], 'a')
        await asyncio.wait_for(job.task, 2)
        self.assertEqual(job.state, 'ready')
        self.assertEqual(job.path.read_bytes(), b'0123456789abcdef')

    async def test_gallery_save_is_an_accepted_viewer_action(self):
        from tg_ascii_mobile.gallery import ProfileGallery
        photo = self.root / 'photo.jpg'
        photo.write_bytes(b'jpg')
        backend = object()
        owner = NS(gallery_backend=lambda account: backend, avatar_file=AsyncMock(return_value=photo),
                   open_file_with_system=AsyncMock(return_value={'opened': True}))
        result = await ProfileGallery.api_open_profile_photo(owner, 5, 'a', 'save_gallery')
        self.assertEqual(result, {'opened': True})
        owner.open_file_with_system.assert_awaited_once_with(photo, 'save_gallery')
        core_py = (SRC / 'core.py').read_text('utf-8')
        self.assertIn("if action not in ('file', 'save', 'save_gallery', 'share'):", core_py)
        self.assertIn("if action in ('save', 'save_gallery', 'share'):", core_py)  # Same copy rights as saving.
