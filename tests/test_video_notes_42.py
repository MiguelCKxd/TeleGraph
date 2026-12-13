"""Cloud round-message contract, offline replay, media isolation and native encoder."""
import asyncio
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch

from telethon import functions, types
from tg_ascii.outbox import build_operation, with_random_ids
from tg_ascii_mobile.core import Core, audio_json
from tg_ascii_mobile.video_notes import MobileOutbox, video_duration

ROOT = Path(__file__).resolve().parents[1]


def box(kind, data):
    return struct.pack('>I4s', len(data) + 8, kind) + data


def sample(seconds=2.5, width=384, codec=b'avc1', extended=False):
    mvhd = (b'\1' + bytes(19) + struct.pack('>IQ', 1000, int(seconds * 1000)) if extended else
            bytes(12) + struct.pack('>II', 1000, int(seconds * 1000)))
    entry = box(codec, bytes(24) + struct.pack('>HH', width, 384))
    track = box(b'stsd', struct.pack('>II', 0, 1) + entry)
    for name in (b'stbl', b'minf', b'mdia', b'trak'):
        track = box(name, track)
    return box(b'ftyp', b'isom') + box(b'mdat', bytes(20)) + box(b'moov', box(b'mvhd', mvhd) + track)


class VideoNoteTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.core = Core(root, 'iOS')
        self.addCleanup(self.core.loop.close)
        self.core.accounts = SimpleNamespace(current='first', services={})
        self.host = SimpleNamespace(demo=False, closed=True, service=SimpleNamespace(root=root))
        self.core.outbox = MobileOutbox(self.host)
        self.file = self.core.staging_path('video.mp4')
        self.file.write_bytes(sample())
        self.backend = SimpleNamespace(
            client=SimpleNamespace(get_input_entity=AsyncMock(return_value=types.InputPeerUser(5, 6)),
                                   upload_file=AsyncMock(return_value=types.InputFile(8, 1, 'video.mp4', ''))),
            _structured_sent=AsyncMock(return_value=True), _forum_destination=AsyncMock(
                return_value=(types.InputPeerChannel(5, 6), types.InputReplyToMessage(42, top_msg_id=7))))

    async def enqueue(self, **params):
        values = dict(account='first', peer=5, key=self.file.name, duration=2.5, reply_to=42)
        return await self.core.api_send_video_note(**{**values, **params})

    async def delivery(self, box):
        item, = box.items
        with patch('tg_ascii.outbox.build_operation', wraps=build_operation) as builder:
            # Exercise the actual dispatch selected by MobileOutbox.start, including random_id reuse.
            operations = []
            box.app.worker = SimpleNamespace(submit=lambda operation, done, failed: operations.append(operation))
            box.start(item, self.backend)
            await operations[0]
            builder.assert_called_once()
        request = self.backend._structured_sent.await_args.args[0]
        self.assertIsInstance(request, functions.messages.SendMediaRequest)
        self.assertEqual(request.random_id, item.random_ids[0])
        self.assertTrue(bytes(request))
        return request

    async def test_persistent_round_upload_and_retry_including_reply(self):
        result = await self.enqueue(silent=True)
        queued, = self.core.outbox.items
        self.assertEqual(result['key'], queued.key)
        await self.core.api_discard_files([self.file.name])
        self.assertTrue(self.file.exists())
        request = await self.delivery(self.core.outbox)
        self.assertEqual(request.reply_to.reply_to_msg_id, 42)
        self.assertTrue(request.silent)
        self.assertEqual(request.media.mime_type, 'video/mp4')
        video, = request.media.attributes
        self.assertEqual((video.w, video.h, video.duration, video.round_message, video.supports_streaming),
                         (384, 384, 2.5, True, True))
        restored = MobileOutbox(self.host)
        replay = await self.delivery(restored)
        self.assertEqual(request.random_id, replay.random_id)
        self.assertTrue(replay.media.attributes[0].round_message)
        message = SimpleNamespace(media_kind='video', media=SimpleNamespace(document=request.media))
        self.assertEqual(audio_json(message), {'round': True, 'duration': 2})

    async def test_forum_keeps_top_message_and_reply(self):
        await self.enqueue(peer=-1000000000005, topic_id=7, thread_root=7)
        request = await self.delivery(self.core.outbox)
        self.backend._forum_destination.assert_awaited_once_with(-1000000000005, 7, 42)
        self.assertEqual((request.reply_to.reply_to_msg_id, request.reply_to.top_msg_id), (42, 7))

    async def test_rejects_mismatched_topic_account_and_bad_media(self):
        for changes in (dict(account='other'), dict(topic_id=7, thread_root=9), dict(duration=0),
                        dict(duration=61), dict(duration=float('nan')), dict(peer=-2000000000001)):
            with self.assertRaises(ValueError):
                await self.enqueue(**changes)
        for data in (b'broken', sample(61), sample(width=480), sample(codec=b'hvc1'), sample(0),
                     sample()[:-1], struct.pack('>I4s', 6, b'mdat')):
            self.file.write_bytes(data)
            with self.assertRaises(ValueError):
                await self.enqueue()
        self.assertEqual(self.core.outbox.items, [])
        self.file.write_bytes(sample(60, extended=True))
        self.assertEqual(video_duration(self.file), 60)
        await self.enqueue(duration=60)
        with self.assertRaises(ValueError):
            await self.enqueue(duration=60)

    async def test_changed_account_during_validation_cannot_enqueue(self):
        async def change(*args):
            self.core.accounts.current = 'second'
            return 2
        with patch.object(asyncio, 'to_thread', change), self.assertRaises(ValueError):
            await self.enqueue()
        self.assertFalse(self.core.outbox.items)

    async def test_plain_mp4_does_not_acquire_round_flag(self):
        from tg_ascii.outbox import Pending
        item = Pending(account='first', peer=5, paths=[str(self.file)], photo_quality='hd')
        self.backend.send_formatted = AsyncMock(return_value=True)
        await with_random_ids([], build_operation(self.backend, item))
        self.backend.send_formatted.assert_awaited_once()
        self.backend.client.upload_file.assert_not_called()


@unittest.skipUnless(sys.platform == 'darwin' and shutil.which('swiftc'), 'AVFoundation requires macOS')
class VideoRendering(unittest.TestCase):
    def test_two_segments_trim_mute_and_square_render(self):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            exe = folder / 'render'
            subprocess.run(['swiftc', '-suppress-warnings', '-O', '-swift-version', '6', '-parse-as-library',
                            ROOT / 'native/ios/App/TGVideoCapture.swift', ROOT / 'tests/fixtures/video_note.swift',
                            '-o', exe], check=True)
            subprocess.run([exe, folder], stdout=subprocess.PIPE, check=True, timeout=60)
            for name in ('note.mp4', 'silent.mp4'):
                self.assertAlmostEqual(video_duration(folder / name), 4.5, delta=0.05)
