"""3.5.1: mobile fullscreen viewer, pipelined video streaming, and fast downloads."""
import asyncio
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock

from telethon import types
from tg_ascii import fast_crypto
from tg_ascii_mobile.media_stream import BLOCK_SIZE
from tg_ascii_mobile.server import Server

WEB = Path(__file__).resolve().parents[1] / 'src' / 'tg_ascii_mobile' / 'web'


class MobileFastMediaAndFullscreenTests(unittest.IsolatedAsyncioTestCase):
    def test_fullscreen_controls_and_single_tap_wired_in_mobile_viewers(self):
        app_js = (WEB / 'app.js').read_text('utf-8')
        gallery_js = (WEB / 'media_gallery.js').read_text('utf-8')
        gestures_js = (WEB / 'photo_gestures.js').read_text('utf-8')
        css = (WEB / 'app.css').read_text('utf-8')
        self.assertIn('function toggleMediaFullscreen(layer', app_js)
        self.assertIn("symbolButton('⛶', t('Full screen')", gallery_js)
        self.assertIn("symbolButton('⛶', t('Full screen')", app_js)
        self.assertIn('function photoGestures(stage, image, swipe, onTap = null)', gestures_js)
        self.assertIn('.media-viewer.immersive', css)
        self.assertNotIn(fast_crypto.install(), ('none', 'pyaes'))

    async def test_multi_block_video_stream_pipelines_ahead_concurrently(self):
        size = BLOCK_SIZE * 3
        blob = bytes(range(256)) * (size // 256)
        in_flight = 0
        peak_in_flight = 0

        class ConcurrentIter:
            def __init__(self, offset):
                self.offset = offset
                self.closed = False
            async def __anext__(self):
                nonlocal in_flight, peak_in_flight
                in_flight += 1
                peak_in_flight = max(peak_in_flight, in_flight)
                try:
                    await asyncio.sleep(0.03)
                    return blob[self.offset:self.offset + BLOCK_SIZE]
                finally:
                    in_flight -= 1
            async def close(self):
                self.closed = True

        doc = types.Document(9, 1, b'ref', datetime.now(timezone.utc), 'video/mp4', size, 2, [])
        raw = SimpleNamespace(media=types.MessageMediaDocument(document=doc))
        client = SimpleNamespace(iter_download=lambda _i, *, offset, **_kw: ConcurrentIter(offset))
        with TemporaryDirectory() as tmp:
            core = SimpleNamespace(
                token='tok', account='acc', backend=SimpleNamespace(client=client), locked=False,
                media_folder=lambda: Path(tmp), _media_index=AsyncMock(return_value={}),
                _fetch_message=AsyncMock(return_value=raw), media_file=AsyncMock(return_value=None),
            )
            server = Server(core)
            port = await server.start()
            try:
                reader, writer = await asyncio.open_connection('127.0.0.1', port)
                req = (f'GET /media?peer=1&id=2&thumb=0&stream=pipelined HTTP/1.1\r\n'
                       f'Host: 127.0.0.1:{port}\r\nX-TG-Token: tok\r\nRange: bytes=0-\r\nConnection: close\r\n\r\n')
                writer.write(req.encode())
                await writer.drain()
                resp = await asyncio.wait_for(reader.read(), 5)
                writer.close()
                await writer.wait_closed()
                head, body = resp.split(b'\r\n\r\n', 1)
                self.assertIn('206 Partial Content', head.decode())
                self.assertEqual(body, blob)
                # Ahead blocks ran concurrently while block 0 was draining!
                self.assertGreaterEqual(peak_in_flight, 2)
            finally:
                server.video_ranges.close()
                server.server.close()
                await server.server.wait_closed()
