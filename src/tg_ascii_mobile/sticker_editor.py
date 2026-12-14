"""Still stickers created in the two native photo editors. No uploads while editing."""
import asyncio
import base64
import io
import re
import struct
from collections import deque

from telethon import functions, types, utils


def _picture(png, maximum):
    from PIL import Image
    if not isinstance(png, str) or len(png) > (maximum * maximum * 4 + 65536) * 4 // 3:
        raise ValueError('PNG')
    data = base64.b64decode(png, validate=True)
    with Image.open(io.BytesIO(data), formats=('PNG',)) as image:
        if max(image.size) > maximum or image.is_animated:
            raise ValueError('PNG')
        return image.convert('RGBA')


def cutout(png):
    """Local fallback for phones without subject lifting. Grow only the background connected
    to the edges, using the border colours and a local gradient to stop at the silhouette.
    Work on a small copy and apply the mask to the original, including any existing alpha.
    """
    from PIL import Image, ImageChops, ImageFilter
    image = _picture(png, 1280)
    sample = image.copy()
    sample.thumbnail((256, 256))
    sample = sample.filter(ImageFilter.GaussianBlur(1))
    w, h = sample.size
    pixels = sample.get_flattened_data() if hasattr(sample, 'get_flattened_data') else list(sample.getdata())
    border = list(range(w)) + list(range((h - 1) * w, w * h))
    border += [i for y in range(1, h - 1) for i in (y * w, y * w + w - 1)]
    # A border palette accommodates e.g. sky and ground, without allowing colour drift.
    palette = Image.new('RGB', (len(border), 1))
    palette.putdata([pixels[i][:3] for i in border])
    colours = palette.quantize(12)
    table = colours.getpalette()
    common = [tuple(table[i * 3:i * 3 + 3]) for count, i in colours.getcolors()
              if count >= max(1, len(border) // 40)]
    if not common:
        common = [colours.convert('RGB').getpixel((0, 0))]

    def distance(a, b):
        return max(abs(a[0] - b[0]), abs(a[1] - b[1]), abs(a[2] - b[2]))

    mask = bytearray(b'\xff') * (w * h)
    queue = deque()
    for i in border:
        if pixels[i][3] < 16 or any(distance(pixels[i], c) <= 24 for c in common):
            mask[i] = 0
            queue.append(i)
    while queue:
        i = queue.popleft()
        for j in (i - w, i + w, i - 1 if i % w else i, i + 1 if i % w < w - 1 else i):
            if j < 0 or j >= w * h or not mask[j]:
                continue
            p = pixels[j]
            if p[3] < 16 or (distance(pixels[i], p) <= 18 and any(distance(p, c) <= 42 for c in common)):
                mask[j] = 0
                queue.append(j)
    matte = Image.frombytes('L', (w, h), bytes(mask)).filter(ImageFilter.MedianFilter(3))
    if not matte.getbbox() or matte.getextrema()[0] == 255:
        raise ValueError('Cut out object')
    matte = matte.filter(ImageFilter.GaussianBlur(0.65)).resize(image.size, Image.Resampling.BICUBIC)
    alpha = ImageChops.multiply(matte, image.getchannel('A'))
    if not alpha.getbbox():
        raise ValueError('Cut out object')
    image.putalpha(alpha)
    output = io.BytesIO()
    image.save(output, 'PNG')
    return {'png': base64.b64encode(output.getvalue()).decode('ascii')}


def _indexed_webp(image):
    """Pillow on the phones can lack _webp. Encode the 256-colour RGBA palette as VP8L
    with fixed-width literal codes (WebP lossless spec §§4.4 and 6.2). One byte per
    pixel keeps even a noisy 512² photo safely below Telegram's 512 KiB limit.
    """
    from PIL import Image
    indexed = image.quantize(colors=256, method=Image.Quantize.FASTOCTREE)
    palette = indexed.getpalette('RGBA')
    bits = []

    def write(value, count):
        bits.extend((value >> n) & 1 for n in range(count))

    def literal_tree(green=False):
        # Code lengths 0 and 8 each have a one-bit prefix. No backward references.
        write(0, 1)
        write(12 - 4, 4)
        for symbol in (17, 18, 0, 1, 2, 3, 4, 5, 16, 6, 7, 8):
            write(int(symbol in (0, 8)), 3)
        write(0, 1)
        bits.extend([1] * 256)
        if green:
            bits.extend([0] * 24)

    write(0x2f, 8)
    write(image.width - 1, 14)
    write(image.height - 1, 14)
    write(1, 4)  # alpha, version 0
    write(7, 3)  # colour indexing transform
    write(255, 8)
    write(0, 1)  # no colour cache
    for channel in range(4):
        literal_tree(channel == 0)
    write(1, 4)  # distance tree with a single zero
    reverse = bytes(int(f'{n:08b}'[::-1], 2) for n in range(256))
    for pos in range(0, 1024, 4):
        for channel in (1, 0, 2, 3):
            previous = palette[pos + channel - 4] if pos else 0
            write(reverse[(palette[pos + channel] - previous) % 256], 8)
    write(0, 3)  # end transforms, no colour cache, one prefix group
    literal_tree(True)
    for _ in range(4):
        write(1, 4)  # all remaining channels are constant
    payload = bytearray((len(bits) + 7) // 8)
    for i, bit in enumerate(bits):
        payload[i // 8] |= bit << (i % 8)
    indices = indexed.tobytes().translate(reverse)
    offset = len(bits) % 8
    if offset:
        payload[-1] |= (indices[0] << offset) & 255
        payload.extend(((a >> (8 - offset)) | (b << offset)) & 255 for a, b in zip(indices, indices[1:] + b'\0'))
    else:
        payload.extend(indices)
    chunk = b'WEBPVP8L' + struct.pack('<I', len(payload)) + payload + bytes(len(payload) % 2)
    return b'RIFF' + struct.pack('<I', len(chunk)) + chunk


def sticker_bytes(png):
    from PIL import features
    image = _picture(png, 512)
    if image.size != (512, 512) or not image.getchannel('A').getbbox():
        raise ValueError('PNG')
    if features.check('webp'):
        output = io.BytesIO()
        image.save(output, 'WEBP', quality=94, method=4)
        if output.tell() <= 512 * 1024:
            return output.getvalue()
    return _indexed_webp(image)


class StickerEditor:
    async def api_sticker_cutout(self, png):
        """Remove the background locally from a base64 PNG of at most 1280 × 1280."""
        return await asyncio.to_thread(cutout, png)

    async def _owned_stickers(self, account, backend):
        offset, packs = 0, {}
        while True:
            result = await asyncio.wait_for(backend.client(functions.messages.GetMyStickersRequest(offset, 100)), 30)
            self.check_backend_context(account, backend)
            if not result.sets:
                break
            before = len(packs)
            for entry in result.sets:
                packs[entry.set.id] = entry.set
            if len(packs) == before or len(packs) >= result.count:
                break
            offset = result.sets[-1].set.id
        return {key: pack for key, pack in packs.items() if not (pack.masks or pack.emojis)}

    async def api_sticker_owned(self):
        """Only normal sticker sets created by the active account, including uninstalled sets."""
        packs = await self._owned_stickers(self.account, self.backend)
        return self.pack_json(packs.values())

    async def api_sticker_create(self, peer, png, emoji, action, pack=None, title=None, account=None,
                                 thread_root=None, topic_id=None, reply_to=None):
        """Upload a finished sticker and perform exactly one of send, favorite, create or add."""
        from tg_ascii.sticker_search import invalidate, emoji_query
        self.check_active_account(account)
        owner, backend = self.account, self.backend
        self.check_backend_context(owner, backend)
        if action not in ('send', 'favorite', 'create', 'add'):
            raise ValueError('Sticker')
        emoji = str(emoji or '').strip()
        if len(emoji) > 64 or not emoji_query(emoji) or re.search(r'[\x00-\x1f]', emoji):
            raise ValueError('Choose emoji for your sticker')
        title = str(title or '').strip()
        if action == 'create' and not 1 <= len(title) <= 64:
            raise ValueError('Pack name')
        if action == 'send':
            self.send_reply(peer, reply_to, thread_root, owner)
        data = await asyncio.to_thread(sticker_bytes, png)
        self.check_backend_context(owner, backend)
        client = backend.client
        if action == 'add':
            owned = await self._owned_stickers(owner, backend)
            target = owned.get(int(pack or 0))
            if target is None:
                raise ValueError('Add to pack')
        if action == 'create':
            suggested = await asyncio.wait_for(client(functions.stickers.SuggestShortNameRequest(title)), 30)
            self.check_backend_context(owner, backend)
        file = await asyncio.wait_for(client.upload_file(data, file_name='sticker.webp'), 60)
        self.check_backend_context(owner, backend)
        media = types.InputMediaUploadedDocument(file, 'image/webp', [
            types.DocumentAttributeImageSize(512, 512),
            types.DocumentAttributeSticker(emoji, types.InputStickerSetEmpty()),
            types.DocumentAttributeFilename('sticker.webp')])
        uploaded = await asyncio.wait_for(client(functions.messages.UploadMediaRequest(types.InputPeerSelf(), media)), 60)
        self.check_backend_context(owner, backend)
        document = uploaded.document
        ref = utils.get_input_document(document)
        self.remember_documents([document])
        if action == 'send':
            await self.api_send_sticker(peer, document.id, reply_to, thread_root, owner, topic_id)
        else:
            if action == 'favorite':
                request = functions.messages.FaveStickerRequest(ref, unfave=False)
            else:
                item = types.InputStickerSetItem(ref, emoji)
                if action == 'create':
                    request = functions.stickers.CreateStickerSetRequest(types.InputUserSelf(), title,
                                                                         suggested.short_name, [item])
                else:
                    request = functions.stickers.AddStickerToSetRequest(
                        types.InputStickerSetID(target.id, target.access_hash), item)
            result = await asyncio.wait_for(client(request), 60)
            invalidate(backend)
            self.check_backend_context(owner, backend)
            if not result:
                raise ValueError('Sticker')
            if action != 'favorite':
                self.pack_json([result.set])
                self.remember_documents(result.documents)
        return {'ok': True, 'id': str(document.id)}
