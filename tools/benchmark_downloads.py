"""Offline repeatable benchmark. Use the same script and dependencies on both revisions.

PYTHONPATH="build/test-packages:src:$CORE" "$PYTHON" tools/benchmark_downloads.py
"""
import asyncio
import os
from datetime import datetime, timezone
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter
from types import SimpleNamespace as NS
from unittest.mock import patch

from telethon import TelegramClient, types
from tg_ascii import fast_download
from tg_ascii.backend import TelegramBackend
from tg_ascii_mobile.core import Core
from tg_ascii_mobile.download_manager import DownloadManager
from tg_ascii_mobile.media_stream import VideoRanges, VideoSource

BLOCK = fast_download.BLOCK_SIZE
DELAY = .010
DATA = b''.join(bytes([n + 1]) * BLOCK for n in range(16))


async def download(root, *, cut=False):
    # Exercise the actual pinned iter_download, including its EOF behaviour.
    client = TelegramClient(None, 1, 'fixture')
    doc = types.Document(1, 2, b'x', datetime.now(timezone.utc), 'application/octet-stream',
                         len(DATA), client.session.dc_id, [])
    backend = TelegramBackend(client)
    calls, broken = [], False

    async def request(sender, req, **kwargs):
        nonlocal broken
        calls.append(req.offset)
        await asyncio.sleep(DELAY)
        if cut and not broken and req.offset == 9 * BLOCK:
            broken = True
            raise ConnectionResetError()
        return NS(bytes=DATA[req.offset:req.offset + req.limit])

    async def message(peer, ident):
        await asyncio.sleep(DELAY)
        return NS(media=doc, file=NS(name='fixture.bin', size=len(DATA)))

    async def entity(peer):
        await asyncio.sleep(DELAY)
        return NS()

    async def index(folder):
        return {}

    client._call, client.get_entity, backend.checked_message = request, entity, message
    owner = NS(root=root, account='a', backend=backend, locked=False, _media_index=index,
               accounts=NS(services={'a': NS(backend=backend)}), emit=lambda *_: None)
    manager = DownloadManager(owner)
    try:
        start = perf_counter()
        job = manager.jobs[manager.start(42, 8, 'a')['id']]
        await job.task
        elapsed = (perf_counter() - start) * 1000
        correct = bool(job.path and job.path.read_bytes() == DATA)
        return elapsed, len(calls), job.state, correct
    finally:
        await manager.close()


async def cold_index(folder):
    owner = NS()
    with patch('tg_ascii_mobile.core.os.scandir', wraps=os.scandir) as scans:
        start = perf_counter()
        indexes = await asyncio.gather(*(Core._media_index(owner, folder) for _ in range(24)))
        elapsed = (perf_counter() - start) * 1000
        assert all(len(index) == 2000 and index is indexes[0] for index in indexes)
        return elapsed, scans.call_count


async def video():
    client = TelegramClient(None, 1, 'fixture')
    doc = types.Document(1, 2, b'x', datetime.now(timezone.utc), 'video/mp4',
                         len(DATA), client.session.dc_id, [])
    backend = TelegramBackend(client)
    calls = []

    async def short(sender, req, **kwargs):
        calls.append(req.offset)
        await asyncio.sleep(DELAY)
        return NS(bytes=b'short' if len(calls) == 1 else DATA[req.offset:req.offset + req.limit])

    client._call = short
    ranges = VideoRanges(NS(account='a', backend=backend, locked=False))
    source = VideoSource('a', backend, 42, 8, doc, True)
    try:
        block = await ranges.block(source, 1)
        return len(calls), block == DATA[BLOCK:2 * BLOCK]
    except ConnectionError:
        return len(calls), False
    finally:
        ranges.close()


async def main():
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        media = root / 'media'
        media.mkdir()
        for i in range(2000):
            (media / f'10-{i}.jpg').touch()
        await download(root)
        await cold_index(media)
        runs = [await download(root) for _ in range(7)]
        cold = [await cold_index(media) for _ in range(7)]
        print('8 MiB / 4 lanes (ms, reads, state, byte equality):', *map(median, zip(*(r[:2] for r in runs))),
              {r[2:] for r in runs})
        print('24 simultaneous cold lookups (ms, scans):', *map(median, zip(*cold)))
        print('Single disconnect at block 9:', await download(root, cut=True))
        print('Short video range (reads, byte equality):', await video())


if __name__ == '__main__':
    asyncio.run(main())
