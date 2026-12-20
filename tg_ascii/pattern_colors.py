"""Static Telegram wallpaper color field and pattern blending. See Telegram-iOS
SoftwareGradientBackground.generatePreview and WallpaperBackgroundNode.updatePatternPresentation.
"""
from functools import lru_cache
import math


def channels(colors):
    return [((value >> 16) & 255, (value >> 8) & 255, value & 255) for value in colors]


def brightness(colors):
    return max(map(sum, zip(*channels(colors)))) / (255 * len(colors))


@lru_cache(maxsize=2)
def _weights(count):
    """Phase zero, in image coordinates. The distortion and weights do not depend on the palette."""
    anchors = ((.80, .90), (.35, .75), (.20, .10), (.65, .25))[:count]
    weights = []
    for row in range(64):
        for column in range(64):
            x, y = column / 64 - .5, row / 64 - .5
            angle = .784 * (x * x + y * y)
            sine, cosine = math.sin(angle), math.cos(angle)
            u = min(1., max(0., .5 + x * cosine - y * sine))
            v = min(1., max(0., .5 + x * sine + y * cosine))
            w = [max(0., .92 - math.hypot(u - a, v - b)) ** 3 for a, b in anchors]
            total = max(.00001, sum(w))
            weights.append(tuple(value / total for value in w))
    return weights


def gradient(colors):
    """The small smooth surface over which the full-resolution pattern is composed."""
    from PIL import Image
    if len(colors) not in (3, 4):
        raise ValueError('Three or four colors expected')
    planes = list(zip(*channels(colors)))
    pixels = bytes(round(sum(c * weight for c, weight in zip(channel, weights)))
                   for weights in _weights(len(colors)) for channel in planes)
    return Image.frombytes('RGB', (64, 64), pixels)


def compose(image, mask, colors, intensity):
    """Negative intensity colors the silhouettes, leaving pure black outside, even at -1."""
    from PIL import Image
    intensity = max(-100, min(100, intensity))
    alpha = mask.point(lambda value: round(value * abs(intensity) / 100))
    if intensity < 0:
        return Image.composite(image, Image.new('RGB', image.size), alpha)
    light = brightness(colors)
    # The theme editor fetches one neutral mask and recolors it as the user drags.
    if light > .01 and not (colors == [0xffffff] and intensity == 100):
        # W3C soft-light with a black/white source. Pillow's ImageChops uses a different curve.
        def curve(channel):
            c = channel / 255
            if light > .30:
                return round(255 * c * c)
            return round(255 * (((16 * c - 12) * c + 4) * c if c <= .25 else math.sqrt(c)))
        ink = image.point([curve(channel) for channel in range(256)] * 3)
    else:
        ink = Image.new('RGB', image.size, 'black' if light > .30 else 'white')
    return Image.composite(ink, image, alpha)
