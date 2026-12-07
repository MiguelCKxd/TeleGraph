"""3.5.1: hardware/C AES-IGE, parallel 512 KiB striped downloads, video prefetch & fullscreen."""
import asyncio
import gc
from datetime import datetime, timezone
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace as NS
import unittest
from unittest.mock import patch

import pyaes
from telethon import TelegramClient, types
from telethon.crypto import aes as telethon_aes

from tg_ascii import fast_crypto, fast_download
from tg_ascii.video_stream import BLOCK_SIZE, StreamDescriptor, TelegramVideoReader


def _pyaes_decrypt(cipher_text, key, iv):
    iv1, iv2 = list(iv[:16]), list(iv[16:])
    aes = pyaes.AES(key)
    out = bytearray()
    for off in range(0, len(cipher_text), 16):
        blk = [cipher_text[off + i] ^ iv2[i] for i in range(16)]
        dec = aes.decrypt(blk)
        plain = [dec[i] ^ iv1[i] for i in range(16)]
        out.extend(plain)
        iv1, iv2 = list(cipher_text[off:off + 16]), plain
    return bytes(out)


class FastCryptoAndDownloadTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        # These tests run reader code on worker threads. Free Tk objects left by
        # earlier tests here, on the main thread: Tcl aborts if a worker does it.
        gc.collect()

    def test_fast_crypto_installs_and_matches_reference_aes_ige(self):
        from telethon.crypto import aes as telethon_aes
        backend = fast_crypto.install()
        self.assertNotIn(backend, ('none', 'pyaes'))
        key = os.urandom(32)
        iv = os.urandom(32)
        plain = os.urandom(64 * 1024)
        cipher = telethon_aes.AES.encrypt_ige(plain, key, iv)
        self.assertEqual(len(cipher), len(plain))
        self.assertEqual(_pyaes_decrypt(cipher, key, iv), plain)
        self.assertEqual(telethon_aes.AES.decrypt_ige(cipher, key, iv), plain)
        # Unaligned plaintext gets padded to 16 bytes just like Telethon's AES.encrypt_ige.
        padded = telethon_aes.AES.encrypt_ige(b'hello', key, iv)
        self.assertEqual(len(padded), 16)
        self.assertEqual(telethon_aes.AES.decrypt_ige(padded, key, iv)[:5], b'hello')

    async def test_parallel_striped_download_and_aligned_resume(self):
        size = fast_download.BLOCK_SIZE * 5 + 12345
        expected = os.urandom(size)
        doc = types.Document(77, 88, b'ref', datetime.now(timezone.utc), 'application/octet-stream', size, 2, [])
        media = types.MessageMediaDocument(document=doc)
        requested_offsets = []

        class FakeIter:
            def __init__(self, offset, stride):
                self.offset, self.stride = offset, stride
                self.closed = False

            def __aiter__(self):
                return self

            async def __anext__(self):
                if self.offset >= size:
                    raise StopAsyncIteration
                # Reverse delay by lane so chunks complete out of order.
                await asyncio.sleep(0.002 * (4 - (self.offset // fast_download.BLOCK_SIZE) % 4))
                cur = self.offset
                requested_offsets.append(cur)
                end = min(size, cur + fast_download.BLOCK_SIZE)
                self.offset += self.stride
                return expected[cur:end]

            async def close(self):
                self.closed = True

        fake_client = object.__new__(TelegramClient)
        with TemporaryDirectory() as tmp:
            part = Path(tmp) / 'movie.part'
            # Pre-populate first 2 blocks + 77 trailing unaligned bytes to test resume!
            resume_bytes = fast_download.BLOCK_SIZE * 2
            part.write_bytes(expected[:resume_bytes] + b'X' * 77)
            progress_seen = []
            with patch.object(TelegramClient, 'iter_download',
                              lambda _self, _m, *, offset, stride, **kw: FakeIter(offset, stride)), \
                 patch.object(fast_download, 'eligible', return_value=doc):
                with open(part, 'r+b') as stream:
                    existing = os.fstat(stream.fileno()).st_size
                    aligned = (existing // fast_download.BLOCK_SIZE) * fast_download.BLOCK_SIZE
                    stream.truncate(aligned)
                    await fast_download.download_document_parallel(
                        fake_client, media, stream,
                        progress_callback=lambda c, t: progress_seen.append((c, t)),
                        resume_offset=aligned,
                    )
            self.assertEqual(part.read_bytes(), expected)
            # Blocks 0 and 1 were resumed from disk, never re-requested!
            self.assertNotIn(0, requested_offsets)
            self.assertNotIn(fast_download.BLOCK_SIZE, requested_offsets)
            self.assertEqual(progress_seen[-1], (size, size))

    async def test_video_reader_prefetches_ahead_only_on_sequential_playback(self):
        payload = os.urandom(BLOCK_SIZE * 4)
        calls = []

        class Iter:
            def __init__(self, chunk):
                self.chunk = chunk
            async def __anext__(self):
                await asyncio.sleep(0.005)
                return self.chunk
            async def close(self):
                return None

        def iter_dl(_doc, *, offset, **_kw):
            calls.append(offset)
            return Iter(payload[offset:offset + BLOCK_SIZE])

        doc = types.Document(1, 2, b'r', datetime.now(timezone.utc), 'video/mp4', len(payload), 2, [])
        backend = NS(client=NS(iter_download=iter_dl))
        reader = TelegramVideoReader(StreamDescriptor(backend, asyncio.get_running_loop(), 1, 2, doc))

        def probe_then_play():
            # Small probe at byte 0 does not prefetch block 1.
            self.assertEqual(reader.read(32), payload[:32])
            self.assertEqual(calls, [0])
            # Reading past half of block 0 triggers background prefetch of block 1.
            chunk = reader.read(BLOCK_SIZE // 2)
            self.assertEqual(chunk, payload[32:32 + BLOCK_SIZE // 2])

        await asyncio.to_thread(probe_then_play)
        for _ in range(50):
            if BLOCK_SIZE in calls:
                break
            await asyncio.sleep(0.01)
        self.assertIn(BLOCK_SIZE, calls)
        reader.close()

    async def test_closing_while_waiting_on_a_prefetched_block_does_not_deadlock(self):
        payload = os.urandom(BLOCK_SIZE * 3)
        stall = asyncio.Event()

        class Iter:
            def __init__(self, offset):
                self.offset = offset
            async def __anext__(self):
                if self.offset:
                    await stall.wait()  # Block 1 never arrives: the read keeps waiting.
                return payload[self.offset:self.offset + BLOCK_SIZE]
            async def close(self):
                return None

        doc = types.Document(1, 2, b'r', datetime.now(timezone.utc), 'video/mp4', len(payload), 2, [])
        backend = NS(client=NS(iter_download=lambda _doc, *, offset, **_kw: Iter(offset)))
        reader = TelegramVideoReader(StreamDescriptor(backend, asyncio.get_running_loop(), 1, 2, doc))
        await asyncio.to_thread(reader.read, BLOCK_SIZE - 16)  # Past half: block 1 is prefetched.
        self.assertIn(1, reader._prefetches)
        reading = asyncio.create_task(asyncio.to_thread(reader.read, 32))  # Waits on the prefetch.
        for _ in range(200):
            if reader.pending is not None:
                break
            await asyncio.sleep(0.005)
        self.assertIsNotNone(reader.pending)
        await asyncio.wait_for(asyncio.to_thread(reader.close), 3)  # Used to deadlock here.
        with self.assertRaises(OSError):
            await asyncio.wait_for(reading, 3)


class FastCryptoStartupTests(unittest.TestCase):
    # cryptg, when installed, wins before any native binding is tried.
    def test_windows_startup_survives_ctypes_rejecting_a_null_library(self):
        # On Windows ctypes.CDLL(None) raises TypeError; install() runs on import.
        def cdll(name, *args, **kwargs):
            if name is None:
                raise TypeError("argument of type 'NoneType' is not iterable")
            raise OSError('not found')
        with patch.object(fast_crypto, '_INSTALLED', False), patch.object(fast_crypto, '_BACKEND', 'none'), \
                patch.object(telethon_aes, 'cryptg', None, create=True), \
                patch.object(fast_crypto.sys, 'platform', 'win32'), patch.object(fast_crypto.ctypes, 'CDLL', cdll), \
                patch.object(fast_crypto.ctypes.util, 'find_library', lambda _name: None):
            self.assertEqual(fast_crypto.install(), 'pyaes')

    def test_an_unexpected_binding_error_falls_back_to_telethon_aes(self):
        def broken():
            raise RuntimeError('loader exploded')
        with patch.object(fast_crypto, '_INSTALLED', False), patch.object(fast_crypto, '_BACKEND', 'none'), \
                patch.object(telethon_aes, 'cryptg', None, create=True), \
                patch.object(fast_crypto, '_bind_apple_helper', broken):
            self.assertEqual(fast_crypto.install(), 'pyaes')


class DesktopFullscreenViewerTests(unittest.TestCase):
    def test_show_image_fullscreen_toggles_and_escape_exits_fullscreen_first(self):
        try:
            import tkinter as tk
            from tkinter import ttk
        except ImportError:
            self.skipTest('Tkinter unavailable')
        from tg_ascii.media_viewer import show_image
        try:
            root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(f'Headless display unavailable: {exc}')
        root.withdraw()
        try:
            viewer = show_image(root, None, 'Demo caption')
            extra = ttk.Label(viewer, text='Extra bar')
            extra.pack(fill='x')
            viewer._register_chrome(extra)
            self.assertFalse(viewer._is_fullscreen())
            viewer._toggle_fullscreen()
            self.assertTrue(viewer._is_fullscreen())
            self.assertEqual(extra.winfo_manager(), '')
            # First Escape exits fullscreen without destroying the viewer window!
            viewer.event_generate('<Escape>')
            root.update_idletasks()
            viewer._toggle_fullscreen() if viewer._is_fullscreen() else None
            self.assertFalse(viewer._is_fullscreen())
            self.assertTrue(viewer.winfo_exists())
            self.assertEqual(extra.winfo_manager(), 'pack')
            viewer.destroy()
        finally:
            root.destroy()
