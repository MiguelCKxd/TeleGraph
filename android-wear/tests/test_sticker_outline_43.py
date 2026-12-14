"""4.3, point 5: animated emoji without a still picture are drawn from their outline (PhotoPathSize)."""
import asyncio
import io
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase, TestCase

from telethon import types

from tg_ascii_mobile import sticker_outline
from tg_ascii_mobile.core import Core

# A triangle, written the way Telegram compresses paths: «M10,10L100,10L55,90z» → bytes.
TRIANGLE = 'M10,10L100,10L55,90z'
LOOKUP = sticker_outline._LOOKUP
DOCUMENT = 5_000_000_000_000_000_001


def compress(path):
    """The inverse of sticker_outline.decode, for numbers below 64 written with Telegram's sign and comma marks."""
    out = bytearray()
    body = path[1:-1]  # decode adds the leading M and the final z
    index = 0
    while index < len(body):
        char = body[index]
        if char.isdigit():
            end = index
            while end < len(body) and body[end].isdigit():
                end += 1
            out.append(int(body[index:end]))
            index = end
        elif char == ',' and index + 1 < len(body) and body[index + 1].isdigit():
            end = index + 1
            while end < len(body) and body[end].isdigit():
                end += 1
            out.append(128 + int(body[index + 1:end]))
            index = end
        else:
            out.append(128 + 64 + LOOKUP.index(char))
            index += 1
    return bytes(out)


class Outline(TestCase):
    def test_decode_round_trip(self):
        path = 'M10,10L60,10L35,50z'
        self.assertEqual(sticker_outline.decode(compress(path)), path)

    def test_relative_curves_close_a_shape(self):
        found = sticker_outline.shapes('M10 10c0 0 20 0 20 20l-20 0z')
        self.assertEqual(len(found), 1)
        self.assertAlmostEqual(found[0][-1][0], 10)
        self.assertAlmostEqual(found[0][-1][1], 30)

    def test_png_has_a_transparent_corner_and_a_filled_inside(self):
        from PIL import Image
        data = sticker_outline.png(compress('M10,10L60,10L35,50z'), side=512)
        picture = Image.open(io.BytesIO(data))
        self.assertEqual(picture.getpixel((2, 2))[3], 0)
        self.assertGreater(picture.getpixel((35, 20))[3], 0)

    def test_empty_outline_draws_nothing(self):
        self.assertIsNone(sticker_outline.png(b''))


class StillFromOutline(IsolatedAsyncioTestCase):
    async def test_animated_emoji_without_thumbnail_gets_its_outline(self):
        with tempfile.TemporaryDirectory() as folder:
            core = Core.__new__(Core)
            core.root = Path(folder)
            core._sticker_locks = {}
            core._sticker_downloads = asyncio.Semaphore(2)
            document = SimpleNamespace(id=DOCUMENT, mime_type='application/x-tgsticker', size=1000,
                                       thumbs=[types.PhotoPathSize('j', compress('M10,10L60,10L35,50z'))])
            download = asyncio.Future()
            backend = SimpleNamespace(client=SimpleNamespace(download_media=lambda *a, **k: download))
            core.accounts = SimpleNamespace(current='owner', services={'owner': SimpleNamespace(backend=backend)})
            core.sticker_store = {DOCUMENT: document}
            path = await core.sticker_file(DOCUMENT)
            self.assertIsNotNone(path)
            self.assertEqual(path.read_bytes()[:8], b'\x89PNG\r\n\x1a\n')
            self.assertFalse(download.done())  # nothing was downloaded: the outline came with the document
