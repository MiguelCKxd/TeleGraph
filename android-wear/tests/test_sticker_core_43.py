"""Sticker image pipeline and real Telethon request types, without an account or a network."""
import asyncio
import base64
from datetime import datetime, timezone
from io import BytesIO
from types import SimpleNamespace as Record
from unittest import IsolatedAsyncioTestCase, TestCase
from unittest.mock import AsyncMock, Mock, patch

from PIL import Image, ImageDraw, features
from telethon import functions as rpc, types as tl

from tg_ascii_mobile.core import Core
from tg_ascii_mobile.sticker_editor import cutout, sticker_bytes


def encode(image):
    file = BytesIO()
    image.save(file, 'PNG')
    return base64.b64encode(file.getvalue()).decode('ascii')


def example():
    photo = Image.new('RGBA', (512, 512), (0, 0, 0, 0))
    draw = ImageDraw.Draw(photo)
    draw.ellipse((50, 50, 462, 462), fill='#55abef')
    draw.ellipse((222, 222, 290, 290), fill=(120, 0, 140, 180))
    return photo


class Picture(TestCase):
    def test_mobile_webp_without_libwebp_matches_rgba(self):
        image = example()
        with patch.object(features, 'check', return_value=False):
            data = sticker_bytes(encode(image))
        self.assertEqual(data[8:16], b'WEBPVP8L')
        self.assertLess(len(data), 512 * 1024)
        if features.check('webp'):
            restored = Image.open(BytesIO(data)).convert('RGBA')
            self.assertEqual(image.tobytes(), restored.tobytes())

    def test_noisy_input_is_bounded_even_without_native_webp(self):
        picture = Image.effect_noise((512, 512), 90).convert('RGBA')
        with patch.object(features, 'check', return_value=False):
            data = sticker_bytes(encode(picture))
        self.assertLess(len(data), 512 * 1024)
        if features.check('webp'):
            self.assertEqual(Image.open(BytesIO(data)).convert('RGB').size, (512, 512))

    def test_local_cutout_keeps_interior_and_existing_transparency(self):
        picture = Image.new('RGBA', (640, 400), 'white')
        draw = ImageDraw.Draw(picture)
        draw.ellipse((150, 40, 490, 360), fill=(128, 40, 12, 190))
        draw.ellipse((220, 100, 260, 140), fill='white')
        result = cutout(encode(picture))['png']
        after = Image.open(BytesIO(base64.b64decode(result)))
        self.assertEqual(after.size, picture.size)
        self.assertEqual(after.getpixel((0, 0))[3], 0)
        self.assertEqual(after.getpixel((320, 200))[3], 190)
        self.assertEqual(after.getpixel((240, 120))[3], 255)

    def test_invalid_images_and_empty_cutout_do_not_replace_the_photo(self):
        for image in (Image.new('RGBA', (512, 512)), Image.new('RGB', (513, 512)), Image.new('RGB', (120, 100))):
            with self.assertRaises(ValueError):
                sticker_bytes(encode(image))
        for value in ('*', encode(Image.new('RGB', (200, 300))), encode(Image.new('RGB', (1281, 200)))):
            with self.assertRaises(ValueError):
                cutout(value)


class Create(IsolatedAsyncioTestCase):
    def setUp(self):
        self.core = Core.__new__(Core)
        self.core.locked = False
        self.core.prefs = None
        self.core.local_message = Mock()
        self.uploaded = tl.Document(2**61 + 23, 56, b'reference', datetime.now(timezone.utc), 'image/webp',
                                    10240, 3, [tl.DocumentAttributeSticker('❤️', tl.InputStickerSetEmpty())])
        self.client = AsyncMock(side_effect=self.telegram)
        self.client.upload_file = AsyncMock(return_value=tl.InputFile(234, 1, 'sticker.webp', ''))
        self.backend = Record(client=self.client, send_sticker=AsyncMock(return_value='message'))
        self.core.accounts = Record(current='A', services={'A': Record(backend=self.backend)})
        self.photo = encode(example())
        self.pack = Record(id=2**61 + 99, access_hash=42, title='Familia', count=2, masks=False, emojis=False)
        self.other = Record(id=3, masks=False, emojis=True)

    async def telegram(self, request):
        if isinstance(request, rpc.messages.GetMyStickersRequest):
            pack = self.other if not request.offset_id else self.pack
            return Record(count=2, sets=[Record(set=pack)])
        if isinstance(request, rpc.messages.UploadMediaRequest):
            self.assertIsInstance(request.peer, tl.InputPeerSelf)
            self.assertEqual(request.media.mime_type, 'image/webp')
            self.assertEqual(request.media.attributes[1].alt, '❤️')
            self.assertTrue(bytes(request))
            return Record(document=self.uploaded)
        if isinstance(request, rpc.stickers.SuggestShortNameRequest):
            return Record(short_name='Viaje_2026')
        if isinstance(request, rpc.messages.FaveStickerRequest):
            self.assertFalse(request.unfave)
            self.assertEqual(request.id.id, self.uploaded.id)
            return True
        if isinstance(request, rpc.stickers.CreateStickerSetRequest):
            self.assertEqual((request.title, request.short_name), ('Viaje', 'Viaje_2026'))
            self.assertIsInstance(request.user_id, tl.InputUserSelf)
            self.assertEqual(request.stickers[0].emoji, '❤️')
        elif isinstance(request, rpc.stickers.AddStickerToSetRequest):
            self.assertEqual(request.stickerset.id, self.pack.id)
            self.assertEqual(request.stickerset.access_hash, self.pack.access_hash)
        else:
            self.fail(type(request).__name__)
        self.assertTrue(bytes(request))
        return Record(set=self.pack, documents=[self.uploaded])

    def create(self, action, **kwargs):
        return self.core.api_sticker_create(201, self.photo, '❤️', action, account='A', **kwargs)

    async def test_send_publishes_to_open_thread_once(self):
        result = await self.create('send', thread_root=57)
        self.assertEqual(result, {'ok': True, 'id': str(self.uploaded.id)})
        self.backend.send_sticker.assert_awaited_once_with(201, self.uploaded, reply_to=57)
        self.core.local_message.assert_called_once_with('A', 201, 'message')
        self.client.assert_awaited_once()

    async def test_favorite_and_sets_do_not_send(self):
        owned = await self.core.api_sticker_owned()
        self.assertEqual([p['id'] for p in owned], [str(self.pack.id)])
        for action, args, request in (
            ('favorite', {}, rpc.messages.FaveStickerRequest),
            ('add', {'pack': str(self.pack.id)}, rpc.stickers.AddStickerToSetRequest),
            ('create', {'title': ' Viaje '}, rpc.stickers.CreateStickerSetRequest),
        ):
            await self.create(action, **args)
            self.assertIsInstance(self.client.await_args.args[0], request)
        self.assertEqual(self.backend._sticker_generation, 3)
        self.assertEqual(self.client.upload_file.await_count, 3)
        self.backend.send_sticker.assert_not_awaited()
        self.core.local_message.assert_not_called()

    async def test_unowned_pack_locked_or_changed_account_never_upload(self):
        with self.assertRaises(ValueError):
            await self.create('add', pack='3')
        with self.assertRaises(ValueError):
            await self.create('create', title='   ')
        with self.assertRaises(ValueError):
            await self.core.api_sticker_create(201, self.photo, 'text', 'send')
        self.core.locked = True
        with self.assertRaises(ValueError):
            await self.create('send')
        self.core.locked = False
        self.core.accounts.current = 'B'
        with self.assertRaises(ValueError):
            await self.create('favorite')
        self.client.upload_file.assert_not_awaited()

    async def test_switch_during_upload_prevents_send(self):
        async def change_owner(*args, **kwargs):
            self.core.accounts.current = 'B'
        self.client.upload_file.side_effect = change_owner
        with self.assertRaises(ValueError):
            await self.create('send')
        self.client.assert_not_awaited()
        self.backend.send_sticker.assert_not_awaited()

    async def test_resolve_unicode_and_reaction_documents_once_per_account(self):
        async def telegram(request):
            if isinstance(request, rpc.messages.GetStickerSetRequest):
                self.assertIsInstance(request.stickerset, tl.InputStickerSetAnimatedEmoji)
                return Record(documents=[self.uploaded], packs=[Record(emoticon='❤', documents=[self.uploaded.id])])
            self.assertIsInstance(request, rpc.messages.GetAvailableReactionsRequest)
            return Record(reactions=[Record(reaction='👍', inactive=False, select_animation=self.uploaded)])
        self.client.side_effect = telegram
        self.core.sticker_animation = AsyncMock(return_value='animation')
        results = await asyncio.gather(*(self.core.standard_animation(value) for value in ['❤️', '❤', '👍', '🤔', 'text']))
        self.assertEqual(results, ['animation', 'animation', 'animation', None, None])
        self.assertEqual(self.client.await_count, 2)
        self.assertEqual(self.core.sticker_store[self.uploaded.id], self.uploaded)


class LocalFrames(IsolatedAsyncioTestCase):
    async def test_cancelled_view_releases_the_animated_sticker_request(self):
        from tg_ascii_mobile.server import Server

        entered = asyncio.Event()
        stopped = asyncio.Event()

        async def lookup(emoji):
            self.assertEqual(emoji, '✌️')
            entered.set()
            try:
                await asyncio.Event().wait()
            finally:
                stopped.set()

        server = Server(Record(locked=False, token='local', account='one', standard_animation=lookup))
        writer = Record(is_closing=Mock(return_value=False))
        task = asyncio.create_task(server.sticker(writer, {}, {'t': 'local', 'anim': '1', 'emoji': '✌️'}))
        await asyncio.wait_for(entered.wait(), 2)
        writer.is_closing.return_value = True
        await asyncio.wait_for(stopped.wait(), 2)
        with self.assertRaises(asyncio.CancelledError):
            await task
