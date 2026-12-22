"""Clip the shared, scroll-independent field to visible incoming bubbles on Tk."""
import asyncio
from bisect import bisect_right
from functools import lru_cache
from PIL import Image, ImageDraw, ImageTk
from .incoming_controls import active_theme
from .incoming_field import load_field, source_fill


@lru_cache(maxsize=24)
def _strip(start, end, width):
    image = Image.new('RGB', (2, 1), start)
    image.paste(end, (1, 0, 2, 1))
    return image.resize((width, 1), Image.Resampling.BILINEAR, (0.5, 0, 1.5, 1))


def visible_tile(field, frame, rect, colors, radius, selected=False):
    """Sample only the visible rows, even for one exceptionally long message."""
    left, top, width, height, viewport = frame
    x, y, w, h = rect
    first, last = max(0, -y), min(h, viewport-y)
    if w <= 0 or first >= last or width <= 0 or height <= 0:
        return None
    scale_x, scale_y = field.width / width, field.height / height
    box = ((x-left)*scale_x, (y+first-top)*scale_y, (x+w-left)*scale_x, (y+last-top)*scale_y)
    size = (w, last-first)
    sample = field.transform(size, Image.Transform.EXTENT, box, Image.Resampling.BILINEAR)
    start, end = colors
    tint = _strip(start, end, w).resize(size, Image.Resampling.NEAREST) if end else Image.new('RGB', size, start)
    image = Image.blend(sample, tint, .9)
    if radius or selected:
        border = 1 if selected else 0
        mask = Image.new('L', size, 0)
        ImageDraw.Draw(mask).rounded_rectangle((border, border-first, w-1-border, h-1-first-border),
                                               min(radius, w//2, h//2), fill=255)
        image.putalpha(mask)
    return image


class IncomingLayer:
    def __init__(self):
        self.photos = {}
        self.source = self.key = self.last = None
        self.rows = []

    def layout(self, canvas):
        # The same ordered index serves every scroll frame until the next render.
        self.rows = []
        self.last = None
        for message in canvas.messages:
            node = canvas._nodes[message.id]
            surface = node.get('incoming')
            if surface:
                item, offset, x, width, height, colors, selected = surface
                y = node['start'] + offset
                self.rows.append((y + height, item, x, y, width, height, colors, selected))
        self.radius = canvas.app.preferences.values.get('bubble_radius', 0)

    def update(self, canvas):
        key = getattr(canvas, '_wallpaper_key', None)
        if not key or not self.rows or not canvas.find_withtag('wallpaper'):
            self.hide(canvas)
            return
        app = canvas.app
        if key[0] == 'chat':
            path, stamp = key[1:3]
            if str(getattr(app, 'wallpaper_path', None)) != path:
                self.hide(canvas)
                return
            fill = source_fill(app, active_theme(app), path)
        else:
            path, _, _, color = key[1]
            if getattr(app, 'wallpaper_path', None) or path != app.preferences.values.get('interface_background'):
                self.hide(canvas)
                return
            fill, stamp = None, color
        request = (path, stamp, fill)
        if request == self.key:
            if self.source:
                self.draw(canvas, key)
            return
        self.hide(canvas)
        self.source, self.key = None, request
        account, peer = app.ui_account, app.active
        def loaded(result):
            if (canvas._incoming is self and self.key == request and (app.ui_account, app.active) == (account, peer)
                    and not getattr(app, 'closed', False) and canvas.winfo_exists()
                    and getattr(canvas, '_wallpaper_key', None)):
                self.source = result
                self.update(canvas)
        app.worker.submit(asyncio.to_thread(load_field, *request), loaded, lambda _: None)

    def hide(self, canvas):
        for item in self.photos:
            canvas.itemconfigure(item, image='')
        self.photos.clear()
        self.last = None

    def draw(self, canvas, key):
        origin = round(canvas.canvasy(0))
        state = key, origin
        if self.last == state:
            return
        self.last = state
        field, (source_w, source_h) = self.source
        view_w, view_h = key[-2:]
        if key[0] == 'interface':
            _, area_w, area_h, color = key[1]
            dx, dy = key[2:4]
            field = Image.blend(field, Image.new('RGB', field.size, color), .22)
        else:
            area_w, area_h, dx, dy = view_w, view_h, 0, 0
        scale = max(area_w / source_w, area_h / source_h)
        width, height = source_w * scale, source_h * scale
        frame = ((area_w-width)/2-dx, (area_h-height)/2-dy, width, height, view_h)
        photos = {}
        start = bisect_right(self.rows, (origin, float('inf')))
        for index in range(start, len(self.rows)):
            _, item, x, y, w, h, colors, selected = self.rows[index]
            if y >= origin + view_h:
                break
            tile = visible_tile(field, frame, (x, y-origin, w, h), colors, self.radius, selected)
            if tile is not None:
                photos[item] = ImageTk.PhotoImage(tile, master=canvas)
                canvas.coords(item, x, max(y, origin))
                canvas.itemconfigure(item, image=photos[item])
        for item in self.photos.keys() - photos.keys():
            canvas.itemconfigure(item, image='')
        self.photos = photos
