"""Parallel 512 KiB striped downloads using Telethon's iter_download.

Telethon's default ``download_media`` fetches one 64–256 KiB chunk at a time
sequentially, waiting a full network round-trip per chunk. For documents larger
than one 512 KiB block on a real ``TelegramClient``, we run bounded striped
512 KiB ``iter_download`` workers in parallel and write each chunk directly at
its exact file offset (zero out-of-order memory buffering), with optional
512 KiB-aligned byte resumption for pause/resume.
"""
import asyncio
from contextlib import asynccontextmanager, suppress
import inspect
import os
import threading
from telethon import TelegramClient, types

from . import resources
from .transfers import owned_thread

BLOCK_SIZE = 512 * 1024


def worker_count_for(remaining_bytes):
    blocks = (max(0, int(remaining_bytes)) + BLOCK_SIZE - 1) // BLOCK_SIZE
    if blocks <= 1:
        return 1
    target = resources.scaled('network', 4, 2, 6)
    return max(1, min(target, blocks))


def _write_at_factory(stream):
    fd = stream.fileno()
    if hasattr(os, 'pwrite'):
        def write_at(offset, data):
            view = memoryview(data)
            written = 0
            while written < len(view):
                n = os.pwrite(fd, view[written:], offset + written)
                if n <= 0:
                    raise OSError('Short pwrite during Telegram download')
                written += n
        return write_at
    lock = threading.Lock()

    def write_at_locked(offset, data):
        with lock:
            stream.seek(offset)
            stream.write(data)

    return write_at_locked


def eligible(client, media, thumb):
    if thumb is not None or not isinstance(client, TelegramClient):
        return None
    cls = type(client)
    inst = getattr(client, '__dict__', {})
    if ('download_media' in inst or 'iter_download' in inst
            or cls.download_media is not TelegramClient.download_media
            or cls.iter_download is not TelegramClient.iter_download):
        return None
    source = getattr(media, 'media', None) or media
    document = getattr(source, 'document', None) or source
    if not isinstance(document, types.Document):
        return None
    size = getattr(document, 'size', 0) or 0
    if size <= BLOCK_SIZE:
        return None
    return document


@asynccontextmanager
async def closing_download(iterator):
    """Preserve transport and cancellation errors from partially opened senders."""
    try:
        yield
    except BaseException:
        # Telethon may fail to close if borrowing a remote sender itself failed.
        with suppress(Exception):
            await iterator.close()
        raise
    else:
        await iterator.close()


async def download_document_parallel(client, media, stream, *, progress_callback=None, resume_offset=0,
                                     checkpoint_ready=None):
    document = eligible(client, media, None)
    if document is None:
        return None
    total = int(document.size)
    aligned_resume = max(0, (int(resume_offset) // BLOCK_SIZE) * BLOCK_SIZE)
    if aligned_resume > total:
        aligned_resume = 0
    if aligned_resume == total:
        stream.seek(total)
        if progress_callback is not None:
            res = progress_callback(total, total)
            if inspect.isawaitable(res):
                await res
        return stream
    start_block = aligned_resume // BLOCK_SIZE
    workers = worker_count_for(total - aligned_resume)
    stride = workers * BLOCK_SIZE
    write_at = _write_at_factory(stream)
    received = aligned_resume
    # Size on disk is a high-water mark, not a checkpoint. Only offsets
    # before the first unwritten block in *every* stripe are safe to reuse.
    next_offsets = [(start_block + lane) * BLOCK_SIZE for lane in range(workers)]

    async def report():
        if progress_callback is not None:
            res = progress_callback(received, total)
            if inspect.isawaitable(res):
                await res

    if aligned_resume > 0:
        await report()

    async def stripe(lane):
        nonlocal received
        offset = next_offsets[lane]
        if offset >= total:
            return
        iterator = client.iter_download(
            media,
            offset=offset,
            stride=stride,
            chunk_size=BLOCK_SIZE,
            request_size=BLOCK_SIZE,
            file_size=total,
        )
        async with closing_download(iterator):
            async for chunk in iterator:
                expected = min(BLOCK_SIZE, total - offset)
                if len(chunk) != expected:
                    raise ConnectionError('Incomplete Telegram document chunk')
                # A cancelled to_thread can still write through a reused fd.
                # Wait for the worker before closing or truncating this stream.
                await owned_thread(write_at, offset, chunk)
                received += expected
                offset += stride
                next_offsets[lane] = offset
                await report()
                if offset >= total:
                    break  # Telethon's default limit counts the whole file per lane.
            if offset < total:
                raise ConnectionError('Incomplete Telegram striped download')

    tasks = [asyncio.create_task(stripe(lane)) for lane in range(workers)]
    try:
        await asyncio.gather(*tasks)
    except BaseException:
        for task in tasks:
            if not task.done():
                task.cancel()
        try:
            await asyncio.gather(*tasks, return_exceptions=True)
        finally:
            # Even a second cancellation during cleanup must leave a safe prefix.
            await owned_thread(stream.truncate, min(total, min(next_offsets)))
            if checkpoint_ready is not None:
                checkpoint_ready()
        raise
    stream.flush()
    actual = os.fstat(stream.fileno()).st_size
    if actual != total:
        raise OSError('Incomplete Telegram document download')
    stream.seek(total)
    return stream
