"""4.3: the outline Telegram sends with animated stickers and custom emoji (PhotoPathSize), drawn as a PNG.

Many animated custom emoji carry no still picture at all, only this outline; without it a background pattern or a
picker cell stayed empty. The path uses Telegram's compressed form of SVG commands on a 512 × 512 canvas."""
import io
import re

CANVAS = 512
CURVE_STEPS = 12
_LOOKUP = 'AACAAAAHAAALMAAAQASTAVAAAZaacaaaahaaalmaaaqastava.az0123456789-,'
_TOKENS = re.compile(r'[MmLlCcZz]|-?\d*\.?\d+')


def decode(data):
    """Telegram's compressed bytes to an SVG path (as its apps do)."""
    path = ['M']
    for byte in bytes(data):
        if byte >= 128 + 64:
            path.append(_LOOKUP[byte - 128 - 64])
        else:
            if byte >= 128:
                path.append(',')
            elif byte >= 64:
                path.append('-')
            path.append(str(byte & 63))
    path.append('z')
    return ''.join(path)


def shapes(path):
    """The closed shapes of an SVG path with M, L, C (absolute or relative) and Z, curves as short lines."""
    tokens = _TOKENS.findall(path.replace(',', ' '))
    result, shape = [], []
    x = y = 0.0
    command = 'M'
    index = 0

    def number():
        nonlocal index
        value = float(tokens[index])
        index += 1
        return value

    while index < len(tokens):
        token = tokens[index]
        if token.isalpha():
            command = token
            index += 1
            if command in 'Zz':
                if len(shape) > 2:
                    result.append(shape)
                shape = []
            continue
        relative = command.islower()
        kind = command.upper()
        if kind == 'M':
            if len(shape) > 2:
                result.append(shape)
            nx, ny = number(), number()
            x, y = (x + nx, y + ny) if relative else (nx, ny)
            shape = [(x, y)]
            command = 'l' if relative else 'L'  # Further pairs after a move are lines.
        elif kind == 'L':
            nx, ny = number(), number()
            x, y = (x + nx, y + ny) if relative else (nx, ny)
            shape.append((x, y))
        elif kind == 'C':
            points = [number() for _ in range(6)]
            if relative:
                points = [value + (x if i % 2 == 0 else y) for i, value in enumerate(points)]
            x1, y1, x2, y2, ex, ey = points
            for step in range(1, CURVE_STEPS + 1):
                t = step / CURVE_STEPS
                u = 1 - t
                shape.append((u ** 3 * x + 3 * u * u * t * x1 + 3 * u * t * t * x2 + t ** 3 * ex,
                               u ** 3 * y + 3 * u * u * t * y1 + 3 * u * t * t * y2 + t ** 3 * ey))
            x, y = ex, ey
        else:
            index += 1  # A command this outline never uses: skip its number.
    if len(shape) > 2:
        result.append(shape)
    return result


def png(data, side=128, colour=(128, 128, 128, 255)):
    """The outline as a transparent PNG of `side` pixels, filled with `colour`; None when it has no shape."""
    from PIL import Image, ImageDraw
    found = shapes(decode(data))
    if not found:
        return None
    scale = side / CANVAS
    picture = Image.new('RGBA', (side, side), (0, 0, 0, 0))
    draw = ImageDraw.Draw(picture)
    for shape in found:
        draw.polygon([(px * scale, py * scale) for px, py in shape], fill=colour)
    stream = io.BytesIO()
    picture.save(stream, 'PNG')
    return stream.getvalue()
