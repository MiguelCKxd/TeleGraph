"""Small synthetic bitmaps, a deterministic slow producer, transparent Tk window."""
import tempfile
import tkinter as tk
from tkinter import ttk
from pathlib import Path
from unittest import TestCase
from unittest.mock import Mock
from PIL import Image
from tg_ascii.animation import decode_frames
from tg_ascii.media_viewer import FrameRenderer, ImageFrames, show_image
from tg_ascii.scrolling import FlowFrame


class Images(TestCase):
    def test_portrait_thumbnail_matches_viewer_and_fits_nonsquare_box(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'portrait.jpg'
            with Image.new('RGB', (480, 240), 'teal') as image:
                exif = Image.Exif()
                exif[274] = 6
                image.save(path, exif=exif)
            source = ImageFrames(path)
            self.addCleanup(source.close)
            self.assertEqual(source.get(0).size, (240,480))
            frames, _ = decode_frames(path, (180,120))
            self.addCleanup(frames[0].close)
            self.assertEqual(frames[0].size, (60,120))

    def test_alpha_and_pixel_values_survive_static_preview(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'alpha.png'
            with Image.new('RGBA', (120, 80), (255,0,0,127)) as image:
                image.save(path)
            frames, _ = decode_frames(path, (60,40))
            self.addCleanup(frames[0].close)
            self.assertEqual(frames[0].getpixel((1,1)), (255,0,0,127))

    def test_slow_zoom_makes_progress_before_input_stops(self):
        renderer = FrameRenderer(Mock(count=1))
        self.addCleanup(renderer.close)
        def render(index, size, scale, pan, fast=False):
            return Image.new('RGBA', size), list(pan), 100
        renderer.render = render
        shown = []
        renderer.request(0, (16,16), 1, (0,0), fast=True)
        for i in range(1, 13):
            renderer.request(0, (16,16), 1+i/20, (i,0), fast=True)
            renderer.future.result(timeout=2)
            result = renderer.poll()
            if result is not None:
                result[0].close()
                shown.append(result[1][0])
        renderer.future.result(timeout=2)
        final = renderer.poll()
        final[0].close()
        self.assertEqual(final[1][0], 12)
        self.assertEqual(shown, list(range(12)))

    def test_repeated_identical_view_does_not_restart_the_transform(self):
        renderer = FrameRenderer(Mock(count=1))
        self.addCleanup(renderer.close)
        renderer.render = Mock(side_effect=lambda *args: (Image.new('RGBA', (16,16)), [0,0], 100))
        for _ in range(200):
            renderer.request(0, (16,16), 1, (0,0))
        renderer.future.result(timeout=2)
        result = renderer.poll()
        self.assertIsNotNone(result)
        result[0].close()
        self.assertEqual(renderer.render.call_count, 1)

    def test_small_viewer_keeps_controls_reachable_after_long_caption(self):
        try:
            root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(str(exc))
        self.addCleanup(root.destroy)
        root.withdraw()
        window = show_image(root, None, 'long caption ' * 200, navigate=lambda _: None)
        window.attributes('-alpha', 0)
        status = ttk.Label(window, text='Loading...')
        status.pack(fill='x', padx=16)
        actions = FlowFrame(window)
        actions.pack(fill='x', padx=16, pady=8)
        for item in (status, actions):
            window._register_chrome(item)
        for name in ('Save file as...', 'Retry', 'Go to message'):
            ttk.Button(actions, text=name).pack(side='left')
        for geometry in ('640x400', '420x360', '820x680'):
            window.geometry(geometry)
            root.update()
            self.assertTrue(window._media_canvas.winfo_ismapped())
            self.assertGreater(window._media_canvas.winfo_height(), 40)
            for bar in (item for item in window.winfo_children() if isinstance(item, FlowFrame)):
                for button in bar.winfo_children():
                    self.assertTrue(button.winfo_ismapped(), geometry)
                    self.assertLessEqual(button.winfo_y() + button.winfo_height(), bar.winfo_height()+1)


def tearDownModule():
    # Destroy interpreter cycles on the Tk thread before later I/O tests
    # create workers that can trigger the cyclic collector.
    import gc
    gc.collect()
