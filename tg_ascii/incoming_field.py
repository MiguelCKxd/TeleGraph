"""Telegram-iOS clean background for translucent incoming bubbles.

The photo blur, saturation and color field are shared with the mobile edition.
Desktop keeps the palette separately from the rendered file so that local
appearance options never become part of a Telegram wallpaper upload.
"""
from functools import lru_cache
import math
from PIL import Image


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


def wallpaper_fill(wallpaper):
    if not wallpaper or getattr(wallpaper, 'document', None) and not getattr(wallpaper, 'pattern', False):
        return None
    from .pattern_editor import FIELDS
    settings = getattr(wallpaper, 'settings', None)
    colors = [value & 0xffffff for key in FIELDS if (value := getattr(settings, key, None)) is not None]
    return dict(colors=colors or [0xd6e2d1], rotation=getattr(settings, 'rotation', 0) or 0)


def save_fill(walls, key, fill):
    if fill:
        walls[key + ':fill'] = fill
    else:
        walls.pop(key + ':fill', None)


def source_fill(app, theme, path):
    walls = getattr(app, 'wallpapers', {})
    raw = None
    for target in (app.active, 'telegram-default', 'default'):
        key = f'{app.ui_account}:{target}'
        if walls.get(key) == path and walls.get(key + ':fill'):
            raw = walls.get(key + ':fill')
            break
    else:
        if theme.get('wallpaper') == path:
            raw = theme.get('fill')
    if isinstance(raw, dict):
        colors, rotation = raw.get('colors'), raw.get('rotation', 0)
        if (isinstance(colors, list) and 1 <= len(colors) <= 4 and type(rotation) is int
                and all(type(value) is int and 0 <= value <= 0xffffff for value in colors)):
            return tuple(colors), rotation % 360
    return None


@lru_cache(maxsize=12)
def load_field(path, stamp, fill):
    """One small immutable image per wallpaper. Return its full-size aspect too."""
    with Image.open(path) as source:
        if source.width * source.height > 30_000_000:
            raise ValueError('Wallpaper too large')
        size = source.size
        image = _fill(*fill) if fill else _photo(source)
    image.info.clear()
    return image, size
