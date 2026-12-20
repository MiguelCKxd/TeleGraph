"""Optional local gradients. No wallpaper, peer or Telegram-theme mutations."""
from functools import lru_cache
import re

ROLES = ('accent', 'bubble_in', 'bubble_out')
GRADIENT_KEYS = tuple(role + '_end_color' for role in ROLES)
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
        if _light(tuple(map(min, prev, current))) < .175:
            return False
        prev = current
    return True


@lru_cache(maxsize=96)
def _paint(first, last):
    """Use one text colour everywhere. Tint only the render stops when necessary."""
    a, b = _rgb(first), _rgb(last)
    # Relative luminance is convex in sRGB. Its maximum lies at a stop.
    def white_ok(x, y):
        return max(_light(x), _light(y)) <= 1.05 / 4.5 - .05
    def adjust(check, target):
        if check(a, b):
            return 0, a, b
        lo, hi = 0, 255
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if check(_blend(a, target, mid / 255), _blend(b, target, mid / 255)):
                hi = mid
            else:
                lo = mid
        return hi, _blend(a, target, hi / 255), _blend(b, target, hi / 255)
    white = adjust(white_ok, (0, 0, 0))
    black = adjust(_black_ok, (255, 255, 255))
    use_white = white[0] < black[0]
    _, first_rgb, last_rgb = white if use_white else black
    return ('#%02x%02x%02x' % first_rgb, '#%02x%02x%02x' % last_rgb,
            '#ffffff' if use_white else '#000000')


def gradients(values, light=False):
    """Only configured roles go on the wire. Retain the original colours in preferences."""
    result = {}
    for role, key in zip(ROLES, GRADIENT_KEYS):
        end = values.get(key)
        if not isinstance(end, str) or not _HEX.fullmatch(end):
            continue
        first = values.get(role + '_color')
        if not isinstance(first, str) or not _HEX.fullmatch(first):
            if role == 'accent':
                first = '#0b4521' if light else '#bdffcd'
            elif role == 'bubble_in':
                first = '#ffffff' if light else '#0e1b13'
            else:
                first = '#d4ebd9' if light else '#1d3928'
        start, stop, ink = _paint(first, end)
        result[role] = dict(start=start, end=stop, ink=ink)
    return result
