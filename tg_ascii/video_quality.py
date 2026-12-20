"""One private video export per device at a time. Never modify the staged original."""
import asyncio
from fractions import Fraction
import threading
import weakref

_native = None
_slots = weakref.WeakKeyDictionary()


def install_native(encoder):
    global _native
    _native = encoder


def dimensions(width, height, limit):
    if limit not in (480, 720, 1080) or not (0 < width <= 16384 and 0 < height <= 16384):
        raise ValueError('Invalid video dimensions')
    long_edge = {480: 640, 720: 1280, 1080: 1920}[limit]
    scale = min(1.0, long_edge / max(width, height), limit / min(width, height))
    if scale == 1: return None
    return tuple(max(2, round(value * scale / 2) * 2) for value in (width, height))


def _encode(source, target, limit, stop):
    """Desktop PyAV. Keep variable timestamps, audio sync and rotation. No full-film buffers."""
    import av
    with av.open(str(source), mode='r', options={'protocol_whitelist': 'file'}) as inp:
        video = next(iter(inp.streams.video), None)
        if video is None: raise ValueError('No video track')
        size = dimensions(video.width, video.height, limit)
        if size is None: return False
        audio = next(iter(inp.streams.audio), None)
        video.thread_count = 2
        with av.open(str(target), 'w', format='mp4', options={'movflags': '+faststart'}) as out:
            rate = video.average_rate or Fraction(30)
            if not 1 <= rate <= 240: rate = Fraction(30)
            output = out.add_stream('libx264', rate=rate)
            output.width, output.height = size
            output.pix_fmt = 'yuv420p'
            output.codec_context.time_base = video.time_base
            output.codec_context.thread_count = 2
            output.options = {'crf': '23', 'preset': 'veryfast'}
            if video.sample_aspect_ratio:
                output.codec_context.sample_aspect_ratio = video.sample_aspect_ratio
            if audio:
                sound = out.add_stream('aac', rate=48000)
                sound.layout = 'stereo'
                sound.bit_rate = 128000
                resample = av.AudioResampler(format='fltp', layout='stereo', rate=48000)
            frames = 0
            for packet in inp.demux([video, audio] if audio else [video]):
                if stop.is_set(): return False
                for frame in packet.decode():
                    if stop.is_set(): return False
                    if packet.stream.index == video.index:
                        if not frames and frame.rotation:
                            output.set_display_rotation(frame.rotation)
                        image = frame.reformat(*size, format='yuv420p')
                        image.pts, image.time_base = frame.pts, frame.time_base
                        for encoded in output.encode(image): out.mux(encoded)
                        frames += 1
                    else:
                        for sample in resample.resample(frame):
                            for encoded in sound.encode(sample): out.mux(encoded)
            if not frames: raise ValueError('No video frames')
            for encoded in output.encode(): out.mux(encoded)
            if audio:
                for sample in resample.resample(None):
                    for encoded in sound.encode(sample): out.mux(encoded)
                for encoded in sound.encode(): out.mux(encoded)
    return True


async def prepare(source, target, limit):
    if limit not in (480, 720, 1080): raise ValueError('Unknown video quality')
    loop = asyncio.get_running_loop()
    slot = _slots.setdefault(loop, asyncio.Semaphore(1))
    async with slot:
        if _native is not None:
            changed = await _native(source, target, limit)
        else:
            stop = threading.Event()
            worker = asyncio.create_task(asyncio.to_thread(_encode, source, target, limit, stop))
            try:
                changed = await asyncio.shield(worker)
            except asyncio.CancelledError:
                stop.set()
                while not worker.done():
                    try: await asyncio.shield(worker)
                    except asyncio.CancelledError: pass
                    except Exception: break
                if not worker.cancelled(): worker.exception()
                raise
        if not changed: return source
        if not target.is_file() or not target.stat().st_size:
            raise ValueError('Video export failed')
        return target
