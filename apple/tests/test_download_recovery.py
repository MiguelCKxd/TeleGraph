"""Network interruptions, foreground wakeups and media-index races."""
import asyncio
import errno
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace as NS
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, Mock, patch

from telethon import errors, types
from tg_ascii_mobile.core import Core
from tg_ascii_mobile.download_manager import DownloadManager


def document(ident=1):
    return types.Document(ident, 2, b'x', datetime.now(timezone.utc), 'application/octet-stream', 8, 2, [])


class DownloadRecovery(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.core = Core(Path(folder.name), 'iOS')
        self.core.loop.close()
        self.core.loop = asyncio.get_running_loop()
        self.message = NS(media=document(), file=NS(name='fixture.bin', size=8))
        self.backend = NS(checked_message=AsyncMock(return_value=self.message),
                          client=NS(get_entity=AsyncMock(return_value=NS())))
        self.core.accounts = NS(current='a', services={'a': NS(backend=self.backend)})
        self.core.stage = 'ready'
        self.core.emit = Mock()
        self.core._downloads = self.manager = DownloadManager(self.core, concurrency=1)
        self.addAsyncCleanup(self.manager.close)
        self.enterContext(patch('tg_ascii_mobile.download_manager.NETWORK_DELAYS', (.001, .001)))

    def start(self, ident=7):
        result = self.manager.start(42, ident, 'a')
        return self.manager.jobs[result['id']]

    async def test_disconnect_resumes_verified_bytes_in_one_user_attempt(self):
        calls = []

        async def transfer(media, path, *, partial_path, progress, **kwargs):
            calls.append(partial_path)
            if len(calls) == 1:
                partial_path.write_bytes(b'abcd')
                progress(7, 8)
                raise ConnectionResetError()
            path.write_bytes(partial_path.read_bytes() + b'efgh')
            partial_path.unlink()
            return path

        self.backend.download_media = transfer
        job = self.start()
        await asyncio.wait_for(job.task, 2)
        self.assertEqual((job.state, job.attempt), ('ready', 1))
        self.assertEqual(job.path.read_bytes(), b'abcdefgh')
        self.assertEqual(len(calls), 2)
        self.assertEqual(calls[0], calls[1])
        self.assertEqual([row['state'] for row in self.manager.history.rows('a')], ['ready'])

    async def test_network_change_retries_but_quota_failure_stops_immediately(self):
        for ident, code, calls in ((10, errno.ENETUNREACH, 3), (11, errno.EDQUOT, 1)):
            self.backend.download_media = AsyncMock(side_effect=OSError(code, 'fixture'))
            job = self.start(ident)
            await asyncio.wait_for(job.task, 2)
            self.assertEqual(self.backend.download_media.await_count, calls)
            self.assertEqual(job.error, 'network' if ident == 10 else 'storage_full')

    async def test_expired_reference_refreshes_once_and_checks_identity_again(self):
        refs = []

        async def transfer(media, path, **kwargs):
            refs.append(media.file_reference)
            if len(refs) == 1:
                self.message.media = document()
                self.message.media.file_reference = b'fresh'
                raise errors.FileReferenceExpiredError(None)
            path.write_bytes(b'original')
            return path

        self.backend.download_media = transfer
        job = self.start()
        await asyncio.wait_for(job.task, 2)
        self.assertEqual(refs, [b'x', b'fresh'])
        self.assertEqual(job.state, 'ready')
        self.backend.download_media = AsyncMock(side_effect=errors.FileReferenceExpiredError(None))
        job = self.start(8)
        await asyncio.wait_for(job.task, 2)
        self.assertEqual((job.state, job.error), ('failed', 'unavailable'))
        self.assertEqual(self.backend.download_media.await_count, 2)

    async def test_same_size_replacement_between_attempts_cannot_reuse_old_bytes(self):
        calls = []

        async def transfer(media, path, *, partial_path, **kwargs):
            calls.append(media.id)
            partial_path.write_bytes(b'abcd')
            self.message.media = document(2)
            raise ConnectionResetError()

        self.backend.download_media = transfer
        job = self.start()
        await asyncio.wait_for(job.task, 2)
        self.assertEqual((job.state, job.error), ('failed', 'unavailable'))
        self.assertIsNone(job.directory)
        self.assertEqual(calls, [1])

    async def test_final_check_retry_cannot_relabel_a_completed_file(self):
        self.backend.checked_message.side_effect = [
            self.message, ConnectionResetError(), NS(media=document(2), file=self.message.file)]

        async def transfer(media, path, **kwargs):
            path.write_bytes(b'original')
            return path

        self.backend.download_media = AsyncMock(side_effect=transfer)
        job = self.start()
        await asyncio.wait_for(job.task, 2)
        self.assertEqual((job.state, job.error), ('failed', 'unavailable'))
        self.backend.download_media.assert_awaited_once()
        self.assertIsNone(job.path)

    async def test_bounded_retries_retain_only_identified_partials_until_retry_or_dismiss(self):
        calls = []

        async def transfer(media, path, *, partial_path, **kwargs):
            calls.append(partial_path)
            partial_path.write_bytes(b'abcd')
            raise TimeoutError()

        self.backend.download_media = transfer
        job = self.start()
        await asyncio.wait_for(job.task, 2)
        self.assertEqual((job.state, job.error, job.current, len(calls)), ('failed', 'timeout', 4, 3))
        self.assertEqual(job.partial_path.read_bytes(), b'abcd')
        other = self.start(8)
        await asyncio.wait_for(other.task, 2)
        folder = other.directory
        self.manager.dismiss(other.id, 'a')
        self.assertFalse(folder.exists())

        async def complete(media, path, *, partial_path, **kwargs):
            path.write_bytes(partial_path.read_bytes() + b'efgh')
            partial_path.unlink()
            return path

        self.backend.download_media = complete
        self.manager.retry(job.id, 'a')
        await asyncio.wait_for(job.task, 2)
        self.assertEqual((job.state, job.attempt, job.path.read_bytes()), ('ready', 2, b'abcdefgh'))

    async def test_background_backoff_frees_slot_and_wakes_once_on_matching_reconnect(self):
        self.core.in_background = True
        self.core.accounts.services['a'].recovery = NS(ensure=AsyncMock(), state='online')
        self.core.server = NS(ensure=AsyncMock(return_value=1234))
        self.core.outbox, self.core.refresh_chats = Mock(), AsyncMock()
        self.core._media_index = AsyncMock(return_value={})
        blocked = asyncio.Event()
        calls = []

        async def transfer(media, path, **kwargs):
            calls.append(path)
            if len(calls) <= 3:
                if len(calls) == 3:
                    blocked.set()
                raise ConnectionResetError()
            path.write_bytes(b'original')
            return path

        self.backend.download_media = transfer
        job = self.start()
        await asyncio.wait_for(blocked.wait(), 2)
        self.manager.reconnected('b', self.backend)
        self.manager.reconnected('a', NS())
        other = self.start(8)
        await asyncio.wait_for(other.task, 2)
        self.assertEqual(other.state, 'ready')
        self.assertFalse(job.task.done())
        self.assertFalse(job.wakeup.is_set())
        await self.core.resume()
        await asyncio.wait_for(job.task, 2)
        self.assertEqual((job.state, job.attempt, len(calls)), ('ready', 1, 5))
        self.assertIsNone(job.wakeup)

    async def test_pause_or_cancel_during_backoff_cannot_be_undone_by_reconnect(self):
        for ident, action in enumerate(('pause', 'cancel'), 1):
            started = asyncio.Event()

            async def transfer(media, path, *, partial_path, **kwargs):
                partial_path.write_bytes(b'abcd')
                started.set()
                raise ConnectionResetError()

            self.backend.download_media = transfer
            with patch('tg_ascii_mobile.download_manager.NETWORK_DELAYS', (60,)):
                job = self.start(ident)
                await asyncio.wait_for(started.wait(), 2)
                await getattr(self.manager, action)(job.id, 'a')
                self.manager.reconnected('a', self.backend)
                self.assertIsNone(job.wakeup)
                self.assertTrue(job.task.done())
                if action == 'pause':
                    self.assertEqual((job.state, job.current), ('paused', 4))
                    self.assertEqual(job.partial_path.read_bytes(), b'abcd')
                else:
                    self.assertEqual(job.state, 'cancelled')
                    self.assertIsNone(job.directory)

    async def test_failed_access_check_joins_its_parallel_peer(self):
        started, stopped = asyncio.Event(), asyncio.Event()

        async def entity(peer):
            started.set()
            try:
                await asyncio.Event().wait()
            finally:
                stopped.set()

        async def denied(peer, ident):
            await started.wait()
            raise PermissionError()

        self.backend.client.get_entity = entity
        self.backend.checked_message = denied
        job = self.start()
        await asyncio.wait_for(job.task, 2)
        self.assertEqual(job.error, 'permission')
        self.assertTrue(stopped.is_set())

    async def test_cold_scans_are_shared_cancel_safe_and_invalidated_by_generation(self):
        folder = self.core.root / 'cache'
        started, release = asyncio.Event(), asyncio.Event()

        async def scan(operation):
            if started.is_set():
                return {'2': '2.bin'}
            started.set()
            await release.wait()
            return {'1': '1.bin'}

        with patch('tg_ascii_mobile.core.asyncio.to_thread', side_effect=scan) as scans:
            first = asyncio.create_task(self.core._media_index(folder))
            second = asyncio.create_task(self.core._media_index(folder))
            await asyncio.wait_for(started.wait(), 2)
            first.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await first
            self.assertFalse(second.done())
            self.core.forget_media_index()
            fresh = await self.core._media_index(folder)
            release.set()
            self.assertEqual(await second, {'1': '1.bin'})
            self.assertIs(await self.core._media_index(folder), fresh)
            self.assertEqual(fresh, {'2': '2.bin'})
            self.assertEqual(scans.await_count, 2)
