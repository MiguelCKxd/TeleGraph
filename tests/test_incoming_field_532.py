"""Numerical, legacy wallpaper and account isolation checks for the incoming bubble layer."""
import asyncio
import gzip
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace as NS
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, Mock, patch

from PIL import Image

from tg_ascii_mobile.incoming_field import _fill, _photo, _png, _saturate, incoming_field
from tg_ascii_mobile.server import Server
from tg_ascii_mobile.wallpapers import ChatWallpapers, wallpaper_options, web_pattern


class IncomingFieldTests(IsolatedAsyncioTestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.addCleanup(_png.cache_clear)
        self.core = ChatWallpapers()
        self.core.root = Path(temp.name)
        self.core.account = 'fixture'
        self.core.locked = False
        self.core.backend = object()
        self.core.token = 'fake'
        self.folder = self.core.wallpaper_dir('fixture')
        self.path = self.folder / ('a' * 32 + '.jpg')

    def test_saturation_matches_vimage_bgra_samples(self):
        # Reference output of vImageMatrixMultiply_ARGB8888 using Telegram's 1.7 matrix.
        source = Image.frombytes('RGB', (3, 1), bytes.fromhex('8c8278 a0643c 82a0b4'))
        self.assertEqual(_saturate(source).tobytes(), bytes.fromhex('958473 cf6925 6a9dbf'))

    def test_two_triangular_blurs_with_edge_replication_and_per_axis_truncation(self):
        # A separable reference with independent indexing, no packed/SIMD lanes.
        size = 64
        source = bytes((x * 27 + y * 31 + x * y) % 256 for y in range(size) for x in range(size))
        image = Image.frombytes('L', (size, size), source).convert('RGB')
        result = _photo(image)
        plane = list(source)
        for _ in range(2):
            for horizontal in (True, False):
                def at(x, y):
                    return plane[max(0, min(63, y)) * size + max(0, min(63, x))]
                plane = [sum((8 - abs(i)) * (at(x + i, y) if horizontal else at(x, y + i))
                             for i in range(-7, 8)) // 64 for y in range(size) for x in range(size)]
        self.assertEqual(result.tobytes(), bytes(value for value in plane for _ in range(3)))
        narrow = image.crop((0, 0, 15, 64))
        self.assertEqual(_photo(narrow).tobytes(), narrow.tobytes())

    def test_linear_gradient_uses_rotated_100_by_200_canvas(self):
        colors = [0xff0000, 0x0000ff]
        vertical = _fill(colors, 0)
        self.assertEqual(vertical.size, (100, 200))
        self.assertEqual(vertical.getpixel((0, 0)), (254, 0, 1))
        self.assertEqual(vertical.getpixel((99, 199)), (1, 0, 254))
        turned = _fill(colors, 90)
        self.assertEqual(turned.getpixel((0, 0)), (64, 0, 191))
        self.assertEqual(turned.getpixel((99, 199)), (191, 0, 64))

    def test_svg_uses_background_not_paths_or_ink_even_when_inverted(self):
        src, out = self.folder / 'source', self.path.with_suffix('.svg')
        src.write_bytes(gzip.compress(b'<svg width="20" height="20"><path d="M0 0 L20 0 L20 20 Z"/></svg>'))
        colors = ['#ff0000', '#00ff00', '#0000ff', '#ffff00']
        for intensity, extra in ((100, []), (-70, []), (50, ['#333333', '#dddddd'])):
            web_pattern(src, out, wallpaper_options(dict(colors=colors, intensity=intensity, pattern_colors=extra)))
            with Image.open(io.BytesIO(incoming_field(out))) as clean:
                self.assertEqual(clean.size, (64, 64))
                self.assertEqual(clean.getpixel((50, 58)), (255, 60, 0))
                self.assertEqual(clean.getpixel((13, 6)), (13, 20, 255))

    async def test_only_local_renders_have_color_stops_and_clean_layer_has_no_mask(self):
        src = self.folder / 'source.png'
        Image.new('RGB', (30, 40), 'white').save(src)
        saved = src.read_bytes()
        backend = NS(download_media=AsyncMock(return_value=src))
        document = NS(mime_type='image/png')
        for colors in (['#ff0000'], ['#ff0000', '#123456'], ['#ff0000', '#123456', '#aabbcc']):
            options = wallpaper_options(dict(colors=colors, rotation=45, intensity=-100))
            for record in (NS(document=None), NS(document=document, pattern=True)):
                path = await self.core.render_chat_wallpaper(backend, self.folder, record, options)
                with Image.open(path) as original:
                    self.assertTrue(original.info['comment'].startswith(b'TG-FILL-1:'))
                with Image.open(io.BytesIO(incoming_field(path))) as layer:
                    self.assertEqual(layer.width * 4, layer.height * 3)
                    self.assertGreater(layer.getextrema()[0][1], 170)
                    self.assertFalse(layer.info)
        for upload in (None, src):
            path = await self.core.render_chat_wallpaper(backend, self.folder, NS(document=document, pattern=False),
                                                         wallpaper_options({}), upload=upload)
            with Image.open(path) as original:
                self.assertNotIn('comment', original.info)
            with Image.open(io.BytesIO(incoming_field(path))) as layer:
                self.assertEqual(layer.size, (48, 64))
        self.assertEqual(saved, src.read_bytes())

    def test_legacy_recovery_matches_basename_and_excludes_old_photos(self):
        for i, (filename, entry, color) in enumerate((
            ('settings.json', {'all': {'source': 'fill', 'file': 'NAME', 'options': {'colors': ['#ff3300']}}}, 'ff3300'),
            ('settings.json', {'_under_theme': {'7': {'file': 'NAME', 'options': {'colors': ['#332211']}}}}, '332211'),
            ('themes.json', {'55': {'dark': {'file': 'NAME', 'colors': ['#42aa21']}}}, '42aa21'),
            ('themes.json', {'all': {'light': {'file': 'NAME', 'photo': '1', 'colors': ['#ffffff']}}}, '000000'),
            ('settings.json', {'all': {'file': 'NAME', 'source': 'image', 'options': {'colors': ['#ffffff']}}}, '000000'),
            ('settings.json', {'all': {'file': 'other.jpg', 'options': {'colors': ['#ffffff']}}}, '000000'),
        )):
            path = self.folder / f'{i:032x}.jpg'
            Image.new('RGB', (90, 120), 'black').save(path)
            (self.folder / filename).write_text(json.dumps(entry).replace('NAME', path.name))
            with Image.open(io.BytesIO(incoming_field(path))) as layer:
                self.assertEqual(layer.getpixel((0, 0)), tuple(bytes.fromhex(color)))

    def test_cache_is_memory_only_bounded_and_invalidated_on_replace(self):
        Image.new('RGB', (32, 32), 'white').save(self.path)
        before = set(self.folder.iterdir())
        first = incoming_field(self.path)
        self.assertIs(incoming_field(self.path), first)
        copy = self.folder / 'new.jpg'
        Image.new('RGB', (32, 32), 'black').save(copy)
        copy.replace(self.path)
        self.assertNotEqual(incoming_field(self.path), first)
        self.assertEqual(before, set(self.folder.iterdir()))
        self.assertLessEqual(_png.cache_info().maxsize, 16)

    async def test_routes_keep_authorization_and_no_store_and_block_account_changes(self):
        server = Server(self.core)
        self.core.background_file = lambda name: self.path if name == self.path.name else None
        Image.new('RGB', (90, 120), '#f2f2f2').save(self.path)

        async def request(route, token='fake', **changes):
            writer = NS(write=Mock(), drain=AsyncMock())
            query = dict(account='fixture', name=self.path.name, bubble='1')
            await server.route(writer, 'GET', route, {'x-tg-token': token}, dict(query, **changes), b'')
            return tuple(call.args[0] for call in writer.write.call_args_list)

        self.assertIn(b'404', (await request('/chat-wallpaper', account='other'))[0])
        for route in ('/background', '/chat-wallpaper'):
            self.assertIn(b'403', (await request(route, token='wrong'))[0])
            self.assertIn(b'404', (await request(route, name='../file.jpg'))[0])
            head, raw = await request(route)
            self.assertIn(b'200 OK', head)
            self.assertIn(b'Content-Type: image/png', head)
            self.assertIn(b'Cache-Control: no-store', head)
            self.assertTrue(raw.startswith(b'\x89PNG'))
            for field, value in (('locked', True), ('account', 'second'), ('backend', object())):
                previous = getattr(self.core, field)
                real = asyncio.to_thread
                async def invoke(fn, path):
                    result = await real(fn, path)
                    setattr(self.core, field, value)
                    return result
                with patch('tg_ascii_mobile.server.asyncio.to_thread', invoke):
                    head, body = await request(route)
                setattr(self.core, field, previous)
                self.assertIn(b'403', head)
                self.assertNotIn(raw, body)
        self.path.write_bytes(b'broken')
        self.assertIn(b'404', (await request('/chat-wallpaper'))[0])
