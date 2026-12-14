"""Round video messages. Keep the existing durable, ordered queue and its random ids."""
import asyncio
import math
import struct
from pathlib import Path

from telethon import functions, types
from tg_ascii.outbox import Outbox, Pending
from tg_ascii.peer_tools import is_secret_peer
from tg_ascii.transfers import transfer_scope, transfer_timeout

# Pending.photo_quality is the queue's persisted media dispatch field. This internal value
# isn't accepted by send_files. A regular square video always remains an ordinary video.
VIDEO_NOTE = 'video_note'


def _boxes(stream, start, end):
    """Bounded ISO base media boxes, skipping mdat without loading the recording."""
    while start < end:
        stream.seek(start)
        size, kind = struct.unpack('>I4s', stream.read(8))
        header = 8
        if size == 1:
            size, = struct.unpack('>Q', stream.read(8))
            header = 16
        elif size == 0:
            size = end - start
        if size < header or start + size > end:
            raise ValueError('Invalid video message')
        yield kind, start + header, start + size
        start += size


def video_duration(path):
    """Validate the actual video track of the local export before putting it in the queue."""
    if path.suffix.lower() != '.mp4':
        raise ValueError('Invalid video message')
    seconds, square, data = 0, False, False

    def inspect(start, end):
        nonlocal seconds, square, data
        for kind, body, limit in _boxes(stream, start, end):
            if kind in (b'moov', b'trak', b'mdia', b'minf', b'stbl'):
                inspect(body, limit)
            elif kind == b'mdat':
                data = limit > body
            elif kind == b'mvhd':
                stream.seek(body)
                extended = stream.read(1) == b'\x01'
                stream.seek(body + (20 if extended else 12))
                scale, duration = struct.unpack('>IQ' if extended else '>II', stream.read(12 if extended else 8))
                seconds = duration / scale if scale else 0
            elif kind == b'stsd':
                for codec, pos, stop in _boxes(stream, body + 8, limit):
                    if codec not in (b'avc1', b'avc3') or stop - pos < 28:
                        continue
                    stream.seek(pos + 24)
                    square = struct.unpack('>HH', stream.read(4)) == (384, 384)

    try:
        with path.open('rb') as stream:
            inspect(0, path.stat().st_size)
    except (struct.error, RecursionError) as error:
        raise ValueError('Invalid video message') from error
    # AAC encoders can pad the end of the last frame.
    if not (data and square and 0 < seconds <= 60.1):
        raise ValueError('Invalid video message')
    return min(seconds, 60.0)


async def queue_video_note(core, peer, key, duration, reply_to, silent, thread_root, account, topic_id):
    reply_to = core.send_reply(peer, reply_to, thread_root, account)
    owner = core.account
    if is_secret_peer(peer) or not math.isfinite(float(duration)) or not 0 < float(duration) <= 60.1:
        raise ValueError('Invalid video message')
    if topic_id is not None:
        if int(topic_id) != thread_root:
            raise ValueError('The topic changed.')
        if reply_to == thread_root:
            reply_to = None
    path = core.staged(key)
    await asyncio.to_thread(video_duration, path)
    core.check_active_account(owner)
    if core.locked or any(str(path) in queued.paths for queued in core.outbox.items):
        raise ValueError('Invalid video message')
    item = Pending(account=owner, peer=peer, paths=[str(path)], reply_to=reply_to,
                   thread_root=thread_root, topic_id=topic_id, silent=bool(silent), photo_quality=VIDEO_NOTE)
    core.outbox.add(item, require_persistence=True)
    return {'key': item.key}


class MobileOutbox(Outbox):
    async def prepare_delivery(self, item, backend):
        from .ai_writer import prepare_delivery
        await prepare_delivery(self, item, backend)

    def start(self, item, backend):
        if item.photo_quality == VIDEO_NOTE:
            backend = _VideoDelivery(backend, item)
        else:
            # 4.3: an album's photos keep the captions set on them in the photo editor.
            from .album_captions import album_delivery
            core = getattr(self.app, 'core', None)
            backend = album_delivery(backend, item, getattr(core, 'album_captions', None))
        super().start(item, backend)


class _VideoDelivery:
    """The two single-file entry points used by tg_ascii.outbox.build_operation."""
    def __init__(self, backend, item):
        self.backend, self.item = backend, item

    async def send_formatted(self, peer, text, formats, custom, path, progress, **options):
        return await self.send(progress)

    async def forum_send(self, *args, progress=None, **options):
        return await self.send(progress)

    async def send(self, progress):
        item, backend = self.item, self.backend
        if len(item.paths) != 1 or is_secret_peer(item.peer):
            raise ValueError('Invalid video message')
        path = Path(item.paths[0])
        seconds = await asyncio.to_thread(video_duration, path)
        async with transfer_scope(backend):
            if item.topic_id is not None:
                peer, reply = await backend._forum_destination(item.peer, item.topic_id, item.reply_to)
            else:
                peer = await backend.client.get_input_entity(item.peer)
                reply = types.InputReplyToMessage(item.reply_to) if item.reply_to else None
            async with transfer_timeout(progress) as report:
                file = await backend.client.upload_file(str(path), file_name='video.mp4', progress_callback=report)
                attribute = types.DocumentAttributeVideo(duration=seconds, w=384, h=384,
                                                         round_message=True, supports_streaming=True)
                media = types.InputMediaUploadedDocument(file, 'video/mp4', [attribute])
                return await backend._structured_sent(functions.messages.SendMediaRequest(
                    peer, media, '', reply_to=reply, silent=item.silent))
