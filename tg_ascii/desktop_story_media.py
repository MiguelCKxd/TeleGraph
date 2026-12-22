"""Local-only story previews and bounded exports. Called outside the Tk thread."""
from dataclasses import dataclass
from fractions import Fraction
import math
from pathlib import Path

from .video_metadata import mp4_metadata

BAD = 'Check your story settings.'
FAILED = 'Video processing failed.'


@dataclass(frozen=True)
class Media:
    path: Path
    version: tuple
    duration: float = 0

    def check(self):
        if self.version != version(self.path):
            raise ValueError('Media unavailable.')


@dataclass(frozen=True)
class Part:
    start: float = 0
    end: float = 0
    cover: float = 0


def version(path):
    stat = path.stat()
    return stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns


def parts(duration, start, end, cover):
    if not duration:
        return [Part()]
    if not 0 <= start < end <= duration or not start <= cover <= end:
        raise ValueError(BAD)
    count = math.ceil((end - start) / 60)
    if count > 100:
        raise ValueError('There are not enough available stories for this video.')
    result = []
    for i in range(count):
        a = start + i * 60
        b = min(a + 60, end)
        result.append(Part(a, b, cover - a if a <= cover < b else 0))
    return result


def edited(image, turns=0, mirror=False, contrast=100):
    from PIL import ImageEnhance, ImageOps
    if turns:
        image = image.rotate(-90 * turns, expand=True)
    if mirror:
        image = ImageOps.mirror(image)
    if contrast != 100:
        image = ImageEnhance.Contrast(image).enhance(contrast / 100)
    return image


def picture(path, size):
    from PIL import Image, ImageOps
    with Image.open(path) as source:
        if source.format not in ('JPEG', 'PNG') or source.width * source.height > 50_000_000:
            raise ValueError('Only photos and videos can be used in a story.')
        source.thumbnail(size)
        return ImageOps.exif_transpose(source).convert('RGB')


def open_media(path, stamp=0):
    path = Path(path)
    original = version(path)
    if path.suffix.lower() == '.mp4':
        duration, _, _ = mp4_metadata(path, max_duration=None)
        try:
            import av
        except ImportError:
            return Media(path, original, duration), None
        with av.open(str(path)) as clip:
            stream = clip.streams.video[0]
            stream.codec_context.thread_count = 2
            start = stream.start_time or 0
            clip.seek(start + int(stamp / stream.time_base), stream=stream)
            frame = None
            for frame in clip.decode(stream):
                if frame.pts is None or float((frame.pts - start) * stream.time_base) >= stamp:
                    break
            if frame is None:
                raise ValueError(FAILED)
            image = frame.to_image()
            if frame.rotation:
                image = image.rotate(frame.rotation, expand=True)
            image.thumbnail((600, 800))
            return Media(path, original, duration), image
    if path.suffix.lower() not in ('.jpg', '.jpeg', '.png'):
        raise ValueError('Choose a JPEG, PNG or MP4 file.')
    return Media(path, original), picture(path, (600, 800))


class VideoWriter:
    """One encoder, with explicit timestamps for both tracks and no queued bitmaps."""
    def __init__(self, output, frame, audio):
        self.output = output
        self.video = output.add_stream('libx264', rate=30, options={'preset': 'veryfast', 'crf': '20'})
        scale = min(1, 1920 / max(frame.width, frame.height))
        self.video.width = max(2, int(frame.width * scale) // 2 * 2)
        self.video.height = max(2, int(frame.height * scale) // 2 * 2)
        self.video.pix_fmt = 'yuv420p'
        self.video.codec_context.thread_count = 2
        self.video.codec_context.max_b_frames = 0
        self.audio = output.add_stream('aac', rate=48000) if audio else None
        self.last = -1
        self.samples = 0

    def add_video(self, frame, stamp):
        tick = int(stamp * 30 + .00001)
        if tick <= self.last:
            return
        frame = frame.reformat(width=self.video.width, height=self.video.height, format='yuv420p')
        frame.pts, frame.time_base = tick, Fraction(1, 30)
        self.output.mux(self.video.encode(frame))
        self.last = tick

    def add_audio(self, data, stamp):
        import av
        count = len(data) // 4
        if not count:
            return
        frame = av.AudioFrame(format='s16', layout='stereo', samples=count)
        frame.planes[0].update(data)
        frame.pts = max(stamp, self.samples)
        frame.sample_rate, frame.time_base = 48000, Fraction(1, 48000)
        self.samples = frame.pts + count
        self.output.mux(self.audio.encode(frame))

    def finish(self):
        self.output.mux(self.video.encode(None))
        if self.audio is not None:
            self.output.mux(self.audio.encode(None))


def export_video(source, output, part, muted, check):
    import av
    with av.open(str(source)) as clip, av.open(str(output), 'w') as dest:
        video = clip.streams.video[0]
        video.codec_context.thread_count = 2
        audio = next(iter(clip.streams.audio), None) if not muted else None
        converter = av.AudioResampler(format='s16', layout='stereo', rate=48000)
        origin = float((video.start_time or 0) * video.time_base)
        begin = origin + part.start
        stop = origin + part.end
        if part.start:
            clip.seek(int(begin / video.time_base), stream=video)
        writer = first = last = None
        for frame in clip.decode(*([video, audio] if audio else [video])):
            check()
            if frame.pts is None:
                continue
            stamp = float(frame.pts * frame.time_base)
            if stamp >= stop:
                if isinstance(frame, av.VideoFrame):
                    break
                continue
            if isinstance(frame, av.VideoFrame):
                if stamp < begin:
                    first = frame
                    continue
                if writer is None:
                    initial = upright(first if first is not None and stamp > begin else frame)
                    writer = VideoWriter(dest, initial, audio is not None)
                    writer.add_video(initial, 0)
                last = upright(frame)
                writer.add_video(last, stamp - begin)
            elif writer is not None:
                for chunk in converter.resample(frame):
                    offset = round((float(chunk.pts * chunk.time_base) - begin) * 48000)
                    left = max(0, -offset, writer.samples - offset)
                    right = min(chunk.samples, round((stop - begin) * 48000) - offset)
                    if right > left:
                        writer.add_audio(bytes(chunk.planes[0])[4*left:4*right], offset + left)
        if writer is None and first is not None:
            last = upright(first)
            writer = VideoWriter(dest, last, False)
            writer.add_video(last, 0)
        if writer is None:
            raise ValueError(FAILED)
        writer.add_video(last, max(0, stop - begin - 1/30))
        writer.finish()


def upright(frame):
    if not frame.rotation:
        return frame
    import av
    return av.VideoFrame.from_image(frame.to_image().rotate(frame.rotation, expand=True))


def prepare_part(media, part, options, folder, check):
    check()
    media.check()
    if not media.duration:
        output = folder / 'photo.jpg'
        edited(picture(media.path, (2560, 2560)), **options.get('photo', {})).save(output, quality=94)
        return output
    if not part.start and part.end == media.duration and not options.get('muted'):
        return media.path
    output = folder / 'video.mp4'
    try:
        export_video(media.path, output, part, options.get('muted'), check)
        mp4_metadata(output)
    except PermissionError:
        raise
    except Exception as exc:
        raise ValueError(FAILED) from exc
    return output
