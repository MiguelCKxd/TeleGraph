import asyncio
from fractions import Fraction
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch
from tg_ascii import video_quality as video
from tg_ascii.media_quality import photo_paths
from tg_ascii.outbox import Pending, build_operation

try:
    import av
except ImportError:
    av = None


def movie(path, rotation=0):
    with av.open(str(path), 'w') as stream:
        v = stream.add_stream('libx264', rate=24)
        v.width, v.height, v.pix_fmt = 1440, 810, 'yuv420p'
        if rotation: v.set_display_rotation(rotation)
        a = stream.add_stream('aac', rate=48000)
        a.layout = 'stereo'
        for i in range(24):
            image = av.VideoFrame(v.width, v.height, v.pix_fmt)
            for plane in image.planes: plane.update(bytes([128]) * plane.buffer_size)
            image.pts, image.time_base = i, Fraction(1,24)
            for pkt in v.encode(image): stream.mux(pkt)
            frame = av.AudioFrame('fltp', 'stereo', 2000)
            for plane in frame.planes: plane.update(bytes(plane.buffer_size))
            frame.sample_rate, frame.pts, frame.time_base = 48000, i*2000, Fraction(1,48000)
            for pkt in a.encode(frame): stream.mux(pkt)
        for codec in (v,a):
            for pkt in codec.encode(): stream.mux(pkt)


class VideoQuality53(unittest.IsolatedAsyncioTestCase):
    def test_dimensions(self):
        self.assertIsNone(video.dimensions(320,180,480))
        self.assertEqual(video.dimensions(2160,3840,720), (720,1280))
        self.assertEqual(video.dimensions(3840,2160,1080), (1920,1080))
        self.assertEqual(video.dimensions(1280,720,480), (640,360))
        with self.assertRaises(ValueError): video.dimensions(300,300,256)

    async def test_original_and_file_delivery_never_transcode(self):
        with patch.object(video,'_native',AsyncMock()) as encode:
            for quality,preset in [('original','480'),('hd','original'),('sd',None)]:
                async with photo_paths(['test.mp4'], quality, video_quality=preset) as files:
                    self.assertEqual(files,['test.mp4'])
            encode.assert_not_called()

    async def test_passes_quality_to_single_album_topic_but_not_legacy(self):
        for topic,files,method in [(None,['a.mp4'],'send_formatted'),(1,['a.mp4'],'forum_send'),(None,['a.mp4','b.png'],'send_batch')]:
            mock=AsyncMock()
            item=Pending('a', 1, paths=files, topic_id=topic, photo_quality='sd',video_quality='720')
            await build_operation(SimpleNamespace(**{method:mock}),item)
            self.assertEqual(mock.await_args.kwargs['video_quality'],'720')
            item.video_quality=None
            await build_operation(SimpleNamespace(**{method:mock}),item)
            self.assertNotIn('video_quality',mock.await_args.kwargs)

    async def test_cancel_keeps_original_and_cleans_temp(self):
        with TemporaryDirectory() as tmp:
            source = Path(tmp)/'video.mp4'
            source.write_bytes(b'original')
            ready = asyncio.Event()
            outputs = []
            async def block(src,dest,limit):
                dest.write_bytes(b'partial')
                outputs.append(dest)
                ready.set()
                await asyncio.Event().wait()
            async def send():
                async with photo_paths([source],'sd',photos=False,video_quality='720'): self.fail('unexpected send')
            with patch.object(video,'_native',block):
                job=asyncio.create_task(send())
                await asyncio.wait_for(ready.wait(),1)
                job.cancel()
                with self.assertRaises(asyncio.CancelledError): await job
                self.assertEqual(source.read_bytes(),b'original')
                self.assertFalse(outputs[0].exists())

    @unittest.skipIf(not av, 'Desktop video codecs')
    async def test_audio_rotation_duration_source_and_cleanup(self):
        with TemporaryDirectory() as tmp:
            src = Path(tmp)/'video.mp4'
            await asyncio.to_thread(movie,src,90)
            initial=src.read_bytes()
            async with photo_paths([src],'sd',photos=False,video_quality='720') as files:
                with av.open(str(files[0])) as f:
                    self.assertEqual(len(f.streams.audio),1)
                    self.assertAlmostEqual(f.duration/1e6,1,delta=.06)
                    frames=[(v.width,v.height,v.rotation) for v in f.decode(video=0)]
                    self.assertEqual(frames,[(1280,720,90)]*24)
            self.assertFalse(files[0].exists())
            self.assertEqual(initial,src.read_bytes())
