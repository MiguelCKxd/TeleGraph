"""An explicit camera session owned by the story editor, independent of live calls."""
import asyncio
from collections import deque
from contextlib import ExitStack
from pathlib import Path
import sys
import threading
import time

from .desktop_story_media import VideoWriter, upright

UNAVAILABLE = 'Camera is unavailable.'


def camera_format():
    return {'darwin': 'avfoundation', 'win32': 'dshow', 'linux': 'video4linux2'}.get(sys.platform)


def available():
    try:
        import av
        return camera_format() in av.formats_available
    except ImportError:
        return False


async def camera_access():
    # A still photo must not prompt for microphone permission.
    import AVFoundation as native
    media = native.AVMediaTypeVideo
    state = native.AVCaptureDevice.authorizationStatusForMediaType_(media)
    if state == native.AVAuthorizationStatusAuthorized:
        return
    if state == native.AVAuthorizationStatusNotDetermined:
        loop = asyncio.get_running_loop()
        answer = loop.create_future()

        def respond(ok):
            loop.call_soon_threadsafe(lambda: None if answer.done() else answer.set_result(ok))

        native.AVCaptureDevice.requestAccessForMediaType_completionHandler_(media, respond)
        if await asyncio.wait_for(answer, 45):
            return
    raise PermissionError('Allow camera access in Settings.')


class Capture:
    def __init__(self):
        self.stop = threading.Event()
        self.shutter = threading.Event()
        self.preview = None
        self.seconds = 0

    async def open(self, directory, video, audio, check):
        if not available():
            raise ValueError(UNAVAILABLE)
        check()
        if sys.platform == 'darwin':
            if video and audio:
                from .mac_media_access import ensure_media_access
                await ensure_media_access(True)
            else:
                await camera_access()
            device = 'default:none'
        elif sys.platform == 'win32':
            from .calls_group_media import GroupMediaEngine
            cameras = (await GroupMediaEngine.devices())['camera']
            if not cameras:
                raise ValueError(UNAVAILABLE)
            device = 'video=' + cameras[0]['name']
        else:
            device = '/dev/video0'
        check()
        if not self.stop.is_set():
            return await asyncio.to_thread(self._capture, device, directory, video, audio, check)

    def _capture(self, device, directory, video, audio, check):
        import av
        opts = {'framerate': '30'} if sys.platform == 'darwin' else {}
        try:
            with av.open(device, format=camera_format(), options=opts, timeout=(10, 5)) as stream:
                return self._record(stream.decode(video=0), directory, video, audio, check)
        except (ValueError, PermissionError):
            raise
        except Exception as exc:
            raise ValueError(UNAVAILABLE) from exc

    def _record(self, frames, directory, video, audio, check):
        import av
        last, writer = 0, None
        path = Path(directory.name) / ('capture.mp4' if video else 'capture.jpg')
        sound = deque(maxlen=50)
        with ExitStack() as stack:
            for frame in frames:
                check()
                if self.stop.is_set():
                    break
                now = time.monotonic()
                frame = upright(frame)
                if now - last >= .08:
                    image = frame.to_image()
                    image.thumbnail((360, 420))
                    self.preview, last = image, now
                if not self.shutter.is_set():
                    continue
                if not video:
                    frame.to_image().save(path, quality=95)
                    return path
                if writer is None:
                    output = stack.enter_context(av.open(str(path), 'w'))
                    writer = VideoWriter(output, frame, audio)
                    if audio:
                        try:
                            import sounddevice as sd
                            stack.enter_context(sd.RawInputStream(samplerate=48000, channels=1, dtype='int16',
                                blocksize=960, callback=lambda data, *_: sound.append(bytes(data))))
                        except Exception as exc:
                            raise ValueError('Microphone is unavailable.') from exc
                    start = time.monotonic()
                elapsed = time.monotonic() - start
                self.seconds = int(elapsed)
                if elapsed >= 60:
                    break
                writer.add_video(frame, elapsed)
                while sound:
                    mono = sound.popleft()
                    stereo = bytearray(len(mono)*2)
                    stereo[0::4] = stereo[2::4] = mono[0::2]
                    stereo[1::4] = stereo[3::4] = mono[1::2]
                    writer.add_audio(stereo, writer.samples)
            if writer:
                writer.finish()
                return path
        return None
