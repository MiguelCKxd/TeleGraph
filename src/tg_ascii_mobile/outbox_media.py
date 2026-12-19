"""5.1: what the chat shows of a message still being sent with files.

Telegram's apps draw a pending photo or video at its final size, with a ring that fills as it uploads and a ✕
to cancel. The outbox keeps only the files' paths and a percentage, so this reads each staged file's kind,
width, height and size from the file itself (an image's header, an MP4's track header): nothing is decoded,
and what was read is kept while the file stays the same."""
from pathlib import Path
import struct

from tg_ascii.media_quality import is_photo_path, is_video_path

CACHE_LIMIT = 512
_facts = {}


def file_facts(path, voice=False, round_video=False):
    """``{'key', 'kind', 'w', 'h', 'size'}`` for one staged file. ``key`` is its staged name (``/staged?key=``)."""
    path = Path(path)
    try:
        stat = path.stat()
    except OSError:
        return {'key': path.name, 'kind': kind_of(path, voice, round_video), 'w': 0, 'h': 0, 'size': 0}
    signature = (str(path), stat.st_size, stat.st_mtime_ns, voice, round_video)
    known = _facts.get(signature)
    if known is None:
        kind = kind_of(path, voice, round_video)
        width, height = dimensions(path, kind)
        known = {'key': path.name, 'kind': kind, 'w': width, 'h': height, 'size': stat.st_size}
        _facts[signature] = known
        while len(_facts) > CACHE_LIMIT:
            _facts.pop(next(iter(_facts)))
    return dict(known)


def kind_of(path, voice=False, round_video=False):
    if voice:
        return 'voice'
    if round_video:
        return 'round'
    if is_photo_path(path):
        return 'photo'
    if is_video_path(path):
        return 'video'
    return 'file'


def dimensions(path, kind):
    """Width and height as the picture is shown (an image's EXIF rotation and a video's track rotation
    applied); (0, 0) when the file does not say."""
    try:
        if kind == 'photo':
            return image_size(path)
        if kind in ('video', 'round'):
            return video_size(path)
    except Exception:
        pass
    return 0, 0


def image_size(path):
    from PIL import Image
    with Image.open(path) as image:
        width, height = image.size
        try:
            orientation = image.getexif().get(0x0112)
        except Exception:
            orientation = None
    if orientation in (5, 6, 7, 8):
        width, height = height, width
    return int(width), int(height)


def video_size(path):
    """The first video track's size from its ``tkhd`` box, turned when the track's matrix rotates it by a
    quarter (how phones store portrait recordings)."""
    from tg_ascii.video_metadata import boxes
    budget = [10000]
    with open(path, 'rb') as stream:
        stream.seek(0, 2)
        length = stream.tell()
        for kind, start, end in boxes(stream, 0, length, budget):
            if kind != b'moov':
                continue
            for child, a, b in boxes(stream, start, end, budget):
                if child != b'trak':
                    continue
                for tag, c, d in boxes(stream, a, b, budget):
                    if tag != b'tkhd':
                        continue
                    stream.seek(c)
                    data = stream.read(min(96, d - c))
                    size = track_size(data)
                    if size != (0, 0):
                        return size
    return 0, 0


def track_size(data):
    if not data or data[0] not in (0, 1):
        return 0, 0
    matrix_at = 52 if data[0] == 1 else 40
    if len(data) < matrix_at + 44:
        return 0, 0
    a, b = struct.unpack_from('>ii', data, matrix_at)
    width, height = struct.unpack_from('>II', data, matrix_at + 36)
    width, height = width >> 16, height >> 16
    if not width or not height:
        return 0, 0
    if a == 0 and b != 0:
        width, height = height, width
    return int(width), int(height)


def progress_bytes(files, percent):
    """``(sent, total)`` from the outbox's percentage of the files' bytes; (0, total) before it starts."""
    total = sum(item['size'] for item in files)
    if percent is None or percent < 0:
        return 0, total
    return min(total, total * int(percent) // 100), total
