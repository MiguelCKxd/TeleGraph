"""Regression cases for Telegram's positive blend and negative (colored cutout) patterns."""
import base64
import gzip
import io
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock
from xml.etree import ElementTree

from PIL import Image
from tg_ascii_mobile.pattern_colors import compose, gradient
from tg_ascii_mobile.wallpapers import ChatWallpapers, wallpaper_options, web_pattern


class PatternColors(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def test_colored_cutouts_multiply_only_the_inside_of_each_silhouette(self):
        source = Image.new('RGB', (3, 1), (240, 100, 160))
        mask = Image.new('L', source.size)
        mask.putdata([0, 128, 255])
        full = compose(source, mask, [0xf064a0], -100)
        half = compose(source, mask, [0xf064a0], -50)
        self.assertEqual(full.getpixel((0, 0)), (0, 0, 0))
        self.assertEqual(half.getpixel((0, 0)), (0, 0, 0))
        self.assertEqual(full.getpixel((2, 0)), source.getpixel((2, 0)))
        self.assertEqual(half.getpixel((2, 0)), (120, 50, 80))
        self.assertEqual(full.getpixel((1, 0)), half.getpixel((2, 0)))

    def test_positive_intensity_changes_ink_and_preserves_a_neutral_editor_mask(self):
        opaque = Image.new('L', (1, 1), 255)
        for value, expected in ((0x424242, 130), (0x808080, 64)):
            base = Image.new('RGB', (1, 1), f'#{value:06x}')
            painted = compose(base, opaque, [value], 100)
            self.assertEqual(painted.getpixel((0, 0)), (expected,) * 3)
            self.assertEqual(compose(base, opaque, [value], 0).tobytes(), base.tobytes())
        mask = compose(Image.new('RGB', (1, 1), 'white'), opaque, [0xffffff], 100)
        self.assertEqual(mask.getpixel((0, 0)), (0, 0, 0))

    def test_only_local_texture_is_embedded_and_native_parser_still_gets_the_palette(self):
        source = self.root / 'paths.tgv'
        target = self.root / 'rendered.svg'
        source.write_bytes(gzip.compress(b'<svg width="200" height="200"><image href="https://invalid"/>'
                                         b'<script>bad()</script><path d="M0 0 L100 0 L100 100 Z"/></svg>'))
        colors = ['#ff0000', '#00ff00', '#0000ff', '#ffff00']
        web_pattern(source, target, wallpaper_options(dict(colors=colors, intensity=-45)))
        svg = ElementTree.parse(target)
        self.assertNotIn('invalid', target.read_text())
        self.assertNotIn('bad()', target.read_text())
        self.assertEqual([x.get('stop-color') for x in svg.findall('.//{*}stop')], colors)
        group = svg.find('{*}g')
        self.assertEqual((group.get('fill'), group.get('opacity')), ('white', '0.45'))
        texture = svg.find('{*}image')
        self.assertIn('multiply', texture.get('style'))
        with Image.open(io.BytesIO(base64.b64decode(texture.get('href').split(',')[1]))) as image:
            self.assertEqual(image.size, (64, 64))
            self.assertEqual(image.tobytes(), gradient([int(color[1:], 16) for color in colors]).tobytes())
            self.assertGreater(image.getpixel((50, 58))[0], image.getpixel((50, 58))[2])
            self.assertLess(image.getpixel((13, 6))[0], image.getpixel((13, 6))[2])

    async def test_old_opaque_raster_patterns_use_the_edited_colors_and_keep_the_catalog_intact(self):
        source = self.root / 'mask.png'
        mask = Image.new('RGB', (90, 120), 'white')
        mask.paste('black', (45, 0, 90, 120))
        mask.save(source)
        settings = wallpaper_options(dict(colors=['#ee0040'], intensity=-50))
        backend = SimpleNamespace(download_media=AsyncMock(return_value=source))
        record = SimpleNamespace(pattern=True, settings=None, document=SimpleNamespace(mime_type='image/png'))
        path = await ChatWallpapers().render_chat_wallpaper(backend, self.root, record, settings)
        self.assertIsNone(record.settings)
        with Image.open(path) as output:
            self.assertEqual(output.getpixel((75, 100)), (0, 0, 0))
            color = output.getpixel((725, 100))
            self.assertTrue(all(abs(a - b) <= 2 for a, b in zip(color, (119, 0, 32))))
