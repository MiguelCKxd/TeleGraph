"""Small, motif-free wallpaper layer for incoming bubbles, shared by all clients.

Telegram-iOS WallpaperBackgroundNode uses one clean wallpaper behind every
translucent bubble. Clients sample it in wallpaper coordinates as rows move.
The PNG is never written to disk and never contains the source JPEG metadata.
"""
from functools import lru_cache
import io
from itertools import chain
import json
import math
from pathlib import Path
import re


def fill_comment(colors, rotation):
    """Only for local renders of fills and patterns. A JPEG otherwise loses its stops."""
    palette = ','.join(f'{color & 0xffffff:06x}' for color in colors)
    return f'TG-FILL-1:{(rotation or 0) % 360}:{palette}'.encode('ascii')


def _jpeg_fill(comment):
    if isinstance(comment, bytes):
        match = re.fullmatch(rb'TG-FILL-1:([0-9]{1,3}):([0-9a-f]{6}(?:,[0-9a-f]{6}){0,3})', comment)
        if match:
            return [int(color, 16) for color in match[2].split(b',')], int(match[1])


def _svg_fill(path):
    # web_pattern puts its original stops in the first definition, including
    # negative intensity patterns. Ignore all geometry, hrefs and pigment stops.
    with path.open('rb') as stream:
        header = stream.read(2048).partition(b'</linearGradient>')[0]
    colors = re.findall(rb'stop-color="#([0-9a-fA-F]{6})"', header)
    if not 1 <= len(colors) <= 4 or b'id="gradient"' not in header:
        raise ValueError('Missing wallpaper gradient')
    angle = re.search(rb'gradientTransform="rotate\((-?[0-9]{1,6}) ', header)
    return [int(color, 16) for color in colors], int(angle[1]) if angle else 0


def _legacy_fill(path):
    """Recover pre-existing renders only by exact filename in this account."""
    for filename in ('settings.json', 'themes.json'):
        try:
            with (path.parent / filename).open('rb') as stream:
                raw = stream.read(4 * 1024 * 1024 + 1)
            if len(raw) > 4 * 1024 * 1024 or path.name.encode() not in raw:
                continue
            records = json.loads(raw)
        except (OSError, ValueError, RecursionError):
            continue
        if not isinstance(records, dict):
            continue
        # Plain wallpapers (including _under_theme) and light/dark theme variants.
        for item in records.values():
            if not isinstance(item, dict):
                continue
            for entry in chain((item,), item.values()):
                if not isinstance(entry, dict) or entry.get('file') != path.name:
                    continue
                if entry.get('source') == 'image' or entry.get('original') or entry.get('photo'):
                    continue
                options = entry.get('options', entry)
                if not isinstance(options, dict):
                    continue
                colors = options.get('colors')
                if isinstance(colors, list) and 1 <= len(colors) <= 4 and all(
                        isinstance(c, str) and re.fullmatch(r'#[0-9a-fA-F]{6}', c) for c in colors):
                    angle = options.get('rotation')
                    return [int(color[1:], 16) for color in colors], angle if isinstance(angle, int) else 0


def _saturate(image):
    # SoftwareGradientBackground.adjustSaturationInContext(1.7), BGRA vImage
    # coefficients truncated at 12 fractional bits and reordered for Pillow RGB.
    return image.convert('RGB', tuple(x / 4096 for x in (
        6728, -1747, -884, 0, -235, 5215, -884, 0, -235, -1747, 6078, 0)))


def _blur_axis(pixels, width, height):
    # Triangular 1..8..1 kernel = two 8-tap box sums, with replicated borders.
    # Pack the RGB samples into 16-bit lanes (maximum sum 255*64), truncate
    # once per axis and transpose for the vertical pass.
    result = [0] * len(pixels)
    for row in range(height):
        line = pixels[row * width:(row + 1) * width]
        line = [line[0]] * 7 + line + [line[-1]] * 7
        box = sum(line[:8])
        boxes = [box]
        for i in range(len(line) - 8):
            box += line[i + 8] - line[i]
            boxes.append(box)
        total = sum(boxes[:8])
        for x in range(width):
            result[x * height + row] = (total >> 6) & 0xff00ff00ff
            if x + 1 < width:
                total += boxes[x + 8] - boxes[x]
    return result


def _photo(image):
    """Aspect fit, two telegramFastBlurMore passes and the same 1.7 saturation."""
    from PIL import Image
    if image.width * image.height > 40_000_000:
        raise ValueError('Wallpaper too large')
    longest = max(image.size)
    size = tuple(max(1, side * 64 // longest) for side in image.size)
    image.draft('RGB', size)
    image = image.convert('RGB').resize(size, Image.Resampling.BILINEAR)
    if min(size) > 15:
        data = image.tobytes()
        pixels = [(r << 32) | (g << 16) | b for r, g, b in zip(data[::3], data[1::3], data[2::3])]
        for _ in range(2):
            pixels = _blur_axis(_blur_axis(pixels, *size), *size[::-1])
        image = Image.frombytes('RGB', size, bytes((p >> shift) & 255 for p in pixels for shift in (32, 16, 0)))
    return _saturate(image)


def _fill(colors, angle):
    from PIL import Image
    from .pattern_colors import channels, gradient
    if len(colors) >= 3:
        # Keep the exact same phase, dimensions and positions as our wallpaper.
        return _saturate(gradient(colors))
    if len(colors) == 1:
        return Image.new('RGB', (1, 1), channels(colors)[0])
    # Telegram rotates a vertical gradient on a 100 × 200 canvas around its centre.
    width, height = 100, 200
    radians = math.radians(angle % 360)
    dx, dy = -math.sin(radians) / height, math.cos(radians) / height
    start, end = channels(colors)
    stops = [(a, b - a) for a, b in zip(start, end)]
    data = bytearray()
    for y in range(height):
        offset = .5 + (y + .5 - height / 2) * dy
        for x in range(width):
            t = min(1., max(0., offset + (x + .5 - width / 2) * dx))
            for a, delta in stops:
                data.append(round(a + t * delta))
    return Image.frombytes('RGB', (width, height), bytes(data))


@lru_cache(maxsize=16)
def _png(path, stamp):
    from PIL import Image
    if path.suffix == '.svg':
        image = _fill(*_svg_fill(path))
    else:
        try:
            with Image.open(path, formats=('JPEG',)) as original:
                # Interface photos have no wallpaper metadata, even if an imported
                # JPEG already carried a comment.
                fill = None
                if path.parent.name != 'mobile-backgrounds':
                    fill = _jpeg_fill(original.info.get('comment')) or _legacy_fill(path)
                if fill:
                    image = _fill(*fill)
                    # Raster wallpaper clients use aspect-fill and centre cropping.
                    # Give them the original aspect ratio, like the displayed JPEG.
                    limit = 200 if len(fill[0]) == 2 else 80
                    size = tuple(max(1, round(side * limit / max(original.size))) for side in original.size)
                    image = image.resize(size, Image.Resampling.BILINEAR)
                else:
                    image = _photo(original)
        except Image.DecompressionBombError as error:
            raise ValueError('Wallpaper too large') from error
    result = io.BytesIO()
    image.info.clear()
    image.save(result, format='PNG')
    return result.getvalue()


def incoming_field(path: Path):
    """Call off the event loop, after checking ownership with the normal wallpaper route."""
    stat = path.stat()
    return _png(path, (stat.st_ino, stat.st_mtime_ns, stat.st_size))
