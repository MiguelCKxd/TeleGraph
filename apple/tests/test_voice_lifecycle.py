import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import IsolatedAsyncioTestCase
from unittest.mock import Mock

from tg_ascii_mobile.core import Core


class VoiceLifecycleTests(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.core = Core(Path(directory.name), 'test')
        self.core.loop.close()
        self.core.loop = asyncio.get_running_loop()
        self.started = asyncio.Event()
        self.cancelled = asyncio.Event()
        self.path = None

        def start(base, callback):
            self.path = Path(base + '.ogg')
            self.callback = callback
            self.started.set()

        def cancel():
            self.core.loop.call_soon_threadsafe(self.cancelled.set)
            return self.path

        self.core.native_voice = {'start': start, 'cancel': cancel, 'level': lambda: 0}

    async def test_lock_cancels_pending_permission_and_ignores_late_result(self):
        pending = asyncio.create_task(self.core.api_voice_start(capture='first'))
        await asyncio.wait_for(self.started.wait(), 1)
        self.core.lock_record = Mock(return_value={'enabled': True})
        self.core.lock()
        await asyncio.wait_for(self.cancelled.wait(), 1)
        self.callback({'path': str(self.path)})
        with self.assertRaises(ValueError):
            await pending
        self.assertIsNone(self.core.voice_recording)
        self.assertFalse((await self.core.api_voice_level(capture='first'))['recording'])

    async def test_another_window_cannot_stop_or_cancel_an_active_note(self):
        pending = asyncio.create_task(self.core.api_voice_start(capture='new'))
        await asyncio.wait_for(self.started.wait(), 1)
        self.path.write_bytes(b'fixture')
        self.callback({'path': str(self.path)})
        await pending
        with self.assertRaises(ValueError):
            await self.core.api_voice_start(capture='other')
        with self.assertRaises(ValueError):
            await self.core.api_voice_stop(capture='older')
        await self.core.api_voice_cancel(capture='older')
        self.assertTrue((await self.core.api_voice_level(capture='new'))['recording'])
        await self.core.api_voice_cancel(capture='new')
        self.assertFalse(self.path.exists())

    async def take(self, extension, previous=None, duration=1, packet=b'\xf8\xff\xfe'):
        from tg_ascii_mobile import opus_mux
        self.started.clear()
        pending = asyncio.create_task(self.core.api_voice_start(capture='take'))
        await self.started.wait()
        path = self.path.with_suffix(extension)
        encode = opus_mux.write_caf if extension == '.caf' else opus_mux.write_ogg
        path.write_bytes(encode([packet] * (50 * duration), channels=1, pre_skip=0))
        self.core.native_voice['stop'] = lambda: str(path)
        self.callback({'path': str(path)})
        await pending
        return await self.core.api_voice_stop(capture='take', previous=previous)

    async def test_continue_twice_sends_one_stream_and_previews_all_takes(self):
        from tg_ascii_mobile import opus_mux
        for ext in ('.caf', '.ogg'):
            take = None
            expected = []
            for index in range(3):
                packet = bytes((0xf8, 0xff, 0xfe - index))
                expected.extend([packet] * 50)
                previous = take
                take = await self.take(ext, previous and previous['key'], packet=packet)
                if previous:
                    await self.core.api_discard_files([previous['key'], previous['preview']])
                self.assertEqual(take['duration'], index + 1)
                self.assertTrue(take['voice'])
                sent = self.core.staged(take['key'])
                preview = self.core.staged(take['preview'])
                self.assertEqual(opus_mux._read_ogg(sent.read_bytes())[0], expected)
                self.assertEqual(opus_mux.duration(preview), index + 1)
                if ext == '.caf':
                    self.assertEqual(opus_mux._read_caf(preview.read_bytes())[0], expected)
            await self.core.api_voice_cancel([take['key'], take['preview']], capture='take')
            self.assertFalse(sent.exists() or preview.exists())

    async def test_failed_continuation_does_not_destroy_the_paused_recording(self):
        take = await self.take('.caf')
        first = self.core.staged(take['key'])
        original = first.read_bytes()
        with self.assertRaises(ValueError):
            await self.take('.caf', previous=take['key'], duration=0)
        self.assertEqual(first.read_bytes(), original)
        self.assertTrue(self.core.staged(take['preview']).is_file())
