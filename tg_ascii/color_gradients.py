"""Optional local gradients. No wallpaper, peer or Telegram-theme mutations."""
from functools import lru_cache
import re

ROLES = ('accent', 'bubble_in', 'bubble_out')
SURFACES = ('background', 'panel', 'divider', 'separator',
            'button_border', 'button_shadow', 'menu_border', 'menu_shadow', 'text_underline')


def stop_keys(role):
    return tuple(role + suffix for suffix in ('_mid_color', '_mid2_color', '_end_color'))


GRADIENT_KEYS = tuple(key for role in ROLES for key in stop_keys(role))
SURFACE_KEYS = tuple(key for role in SURFACES for key in stop_keys(role))
_HEX = re.compile(r'#[0-9a-fA-F]{6}')


def _rgb(value):
    return tuple(int(value[i:i + 2], 16) for i in (1, 3, 5))


def _light(rgb):
    def linear(channel):
        v = channel / 255
        return v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4
    return sum(w * linear(c) for w, c in zip((.2126, .7152, .0722), rgb))


def _blend(a, b, t):
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))


def _black_ok(start, end):
    # The darkest point of a red-to-green gradient can be in the middle.
    # Per-channel minima on each interval bound all the colours in it.
    prev = start
    for i in range(1, 17):
        current = _blend(start, end, i / 16)
        if _light(tuple(map(min, prev, current))) < .177:
            return False
        prev = current
    return True


def stops(values, role, fallback):
    """Keep the original end key authoritative, including for two-colour presets."""
    def read(key):
        value = values.get(key)
        return value if isinstance(value, str) and _HEX.fullmatch(value) else None
    *middle, last = stop_keys(role)
    if not (end := read(last)):
        return ()
    start = read(role + '_color') or fallback
    return (start, *filter(None, map(read, middle)), end)


def paint_colors(paint):
    return paint.get('stops') or (paint['start'], paint['end'])


@lru_cache(maxsize=48)
def gradient_line(colors, width):
    """A read-only one-pixel row. Place each endpoint at the centre of its pixel."""
    from PIL import Image
    row = Image.new('RGB', (len(colors), 1))
    row.putdata([_rgb(c) for c in colors])
    span = len(colors) - 1
    inset = max(0., .5 - .5 * span / max(1, width - 1))
    return row.resize((width, 1), Image.Resampling.BILINEAR, (inset, 0, len(colors)-inset, 1))


@lru_cache(maxsize=96)
def _paint(colors):
    """Choose one readable ink for every segment. Never alter saved colours."""
    original = tuple(map(_rgb, colors))

    def white_ok(rgb):
        # Relative luminance is convex in sRGB. Its maximum lies at a stop.
        return all(_light(c) <= 1.05 / 4.5 - .052 for c in rgb)

    def black_ok(rgb):
        return all(_black_ok(a, b) for a, b in zip(rgb, rgb[1:]))

    def adjust(check, target):
        if check(original):
            return 0, original
        def tint(amount):
            return tuple(_blend(c, target, amount / 255) for c in original)
        lo, hi = 0, 255
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if check(tint(mid)):
                hi = mid
            else:
                lo = mid
        return hi, tint(hi)

    white = adjust(white_ok, (0, 0, 0))
    black = adjust(black_ok, (255, 255, 255))
    use_white = white[0] < black[0]
    _, tinted = white if use_white else black
    return tuple('#%02x%02x%02x' % c for c in tinted), '#ffffff' if use_white else '#000000'


def gradients(values, light=False):
    """Only configured roles go on the wire. Retain the original colours in preferences."""
    result = {}
    defaults = ('#0b4521', '#ffffff', '#d4ebd9') if light else ('#bdffcd', '#0e1b13', '#1d3928')
    for role, fallback in zip(ROLES, defaults):
        if selected := stops(values, role, fallback):
            colors, ink = _paint(selected)
            result[role] = dict(start=colors[0], end=colors[-1], ink=ink)
            if len(colors) > 2:
                result[role]['stops'] = colors
    return result


# Each local picker has one stable role, independent of the current RGB values.
MOTION_ROLES = {key: 's:' + key + '_color' for key in (*ROLES, 'background')}
MOTION_ROLES.update({key: 'p:' + key + '_color' for key in ('panel', 'divider', 'separator')})
MOTION_ROLES.update({key: 'e:' + key + '_color' for key in SURFACES if '_' in key})
MOTION_ROLES.update({key: 'c:' + key for key in ('contact_background', 'contact_accent')})


def motion_exceptions(csv):
    if not isinstance(csv, str) or len(csv) > 4096:
        return set()
    return set(MOTION_ROLES.values()).intersection(csv.split(','))


def moving(values, role):
    if values.get('reduce_animations') or role not in MOTION_ROLES:
        return False
    return (values.get('animate_color_stops') is True) != (
        MOTION_ROLES[role] in motion_exceptions(values.get('color_motion_exceptions')))


@lru_cache(maxsize=48)
def _strip(colors, width):
    """Mirror the actual ramp, retaining its original per-segment contrast."""
    from PIL import Image, ImageOps
    line = gradient_line(colors, width)
    strip = Image.new('RGB', (width * 3, 1))
    strip.paste(line, (0, 0))
    strip.paste(ImageOps.mirror(line), (width, 0))
    strip.paste(line, (2 * width, 0))
    return strip


def moving_line(colors, width, phase):
    if not phase:
        return gradient_line(colors, width)
    start = round(phase * 2 * width)
    return _strip(colors, width).crop((start, 0, start + width, 1))
