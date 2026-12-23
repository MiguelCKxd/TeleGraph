"""Simulate the Windows shutdown timer before the durable local draft exists."""
import asyncio
from pathlib import Path
import tempfile
import threading
import time
from types import SimpleNamespace as NS
from unittest import IsolatedAsyncioTestCase
from unittest.mock import Mock, patch

from tg_ascii.desktop import Desktop
from tg_ascii.drafts import DraftManager, DraftStore


class WindowsCloseTests(IsolatedAsyncioTestCase):
    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        media = tempfile.TemporaryDirectory()
        self.addCleanup(media.cleanup)
        self.source = Path(media.name) / 'recording.ogg'
        self.source.write_bytes(b'local audio')
        self.folder = folder
        self.app = NS(demo=False, preferences=NS(path=Path(folder) / 'preferences.json'),
                      editor=Mock(), active=42, ui_account='a', stage='ready',
                      attachment=self.source, media_temps=[media], snapshot_custom=lambda: [],
                      snapshot_formats=lambda: [], root=Mock(), closed=False, closing=True,
                      show_error=Mock(), worker=Mock(), status=Mock(), _close_started=time.monotonic()-26)
        self.app.editor.get.return_value = 'draft'
        self.app.draft_manager = DraftManager(self.app)
        self.enterContext(patch('sys.platform', 'win32'))

    async def test_timeout_during_local_flush_keeps_source_until_durable_copy(self):
        manager = self.app.draft_manager
        started, release = threading.Event(), threading.Event()
        actual_copy = manager.store._copy_asset

        def slow_copy(source, target):
            started.set()
            if not release.wait(5):
                raise TimeoutError('fixture did not release copy')
            actual_copy(source, target)

        manager.capture_close()
        with patch.object(manager.store, '_copy_asset', side_effect=slow_copy):
            saving = asyncio.create_task(manager.flush_close())
            try:
                self.assertTrue(await asyncio.to_thread(started.wait, 3))
                Desktop.finish_close(self.app, None)
                retained = self.source.exists()
            finally:
                release.set()
                await asyncio.gather(saving, return_exceptions=True)
        self.assertTrue(retained)
        self.app.root.destroy.assert_not_called()
        self.app.worker.stop.assert_not_called()
        saved = Path(DraftStore(self.folder).get('a', 42)['files'][0])
        Desktop.finish_close(self.app, None)
        self.assertEqual(saved.read_bytes(), b'local audio')
        self.assertFalse(self.source.exists())
        self.app.root.destroy.assert_called_once()

    async def test_parent_timer_waits_for_child_local_write_only(self):
        child = NS(draft_manager=NS(close_pending=True, close_error=None), finish_close=Mock())
        self.app._app_windows = [child]
        Desktop.finish_close(self.app, None)
        self.app.root.destroy.assert_not_called()
        child.finish_close.assert_not_called()
        child.draft_manager.close_pending = False
        Desktop.finish_close(self.app, None)
        self.app.root.destroy.assert_called_once()
        child.finish_close.assert_called_once()
