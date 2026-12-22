"""User-selected runtime icon. Never rewrite a signed bundle or executable."""
from .desktop_gestures import DragGate
import math
import os
from pathlib import Path
import re
import tempfile
import tkinter as tk
from tkinter import ttk
import uuid

from .i18n import tr

PREVIEW = 192
EXPORT = 1024
MAX_PIXELS = 30_000_000
MAX_BYTES = 64 * 1024 * 1024
FIRST = '#357ced'
SECOND = '#9f40f7'


def travel(dimensions, zoom, turns):
    """Translation bounds in icon widths. Keep some of the image in view at any zoom."""
    short = min(dimensions)
    displayed = dimensions[::-1] if turns % 2 else dimensions
    return tuple(.38 + .5 * zoom * length / short for length in displayed)


def _gradient(size, first, second, angle, middle=()):
    from PIL import Image, ImageOps
    # Project each pixel onto the gradient axis, including the corners on diagonals.
    radians = math.radians(angle)
    dx, dy = math.cos(radians), math.sin(radians)
    scale = 255 / (max(1, size - 1) * (abs(dx) + abs(dy)))
    a, b = dx * scale, dy * scale
    with Image.linear_gradient('L') as ramp:
        matrix = (0, 0, 128, a, b, 128 - (a + b) * size / 2)
        with ramp.transform((size, size), Image.Transform.AFFINE, matrix) as shade:
            if middle:
                from .color_gradients import gradient_line
                palette = gradient_line((first, *middle[:2], second), 256)
                shade.putpalette(palette.tobytes())
                return shade.convert('RGBA')
            with ImageOps.colorize(shade, first, second) as rgb:
                return rgb.convert('RGBA')


def _cutout(picture, radius):
    from PIL import Image, ImageDraw, ImageChops
    if radius <= 0:
        return
    side = picture.width * 3
    with Image.new('L', (side, side), 0) as mask:
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, side - 1, side - 1), radius=round(side * radius), fill=255)
        with mask.resize(picture.size, Image.Resampling.BOX) as edge, picture.getchannel('A') as alpha:
            with ImageChops.multiply(alpha, edge) as clipped:
                picture.putalpha(clipped)


def icon_image(source, zoom=1, x=.5, y=.5, size=512, *, turns=0, shape='auto', radius=.225,
               fill='transparent', first=FIRST, second=SECOND, angle=45, middle=()):
    """Sample only the visible square, even at high zoom or with a very long panorama."""
    from PIL import Image
    if not 1 <= size <= 2048:
        raise ValueError(tr('Image is too large'))
    zoom = max(.1, min(8., zoom))
    turns %= 4
    rx, ry = travel(source.size, zoom, turns)
    cx = size * (.5 + (min(1., max(0., x)) * 2 - 1) * rx)
    cy = size * (.5 + (min(1., max(0., y)) * 2 - 1) * ry)
    # Inverse transform from canvas to the unrotated photo. No intermediate rotated copy.
    scale = min(source.size) / (size * zoom)
    a, b = ((1, 0), (0, 1), (-1, 0), (0, -1))[turns]
    a, b = a * scale, b * scale
    matrix = (a, b, source.width / 2 - a * cx - b * cy,
              -b, a, source.height / 2 + b * cx - a * cy)
    photo = source if source.mode == 'RGBA' else source.convert('RGBA')
    try:
        # Reducing before strong minification avoids aliasing and preserves alpha.
        factor = max(1, int(scale / 2))
        if factor > 1:
            with photo.reduce(factor) as small:
                layer = small.transform((size, size), Image.Transform.AFFINE,
                                        tuple(c / factor for c in matrix), Image.Resampling.BICUBIC)
        else:
            layer = photo.transform((size, size), Image.Transform.AFFINE, matrix, Image.Resampling.BICUBIC)
    finally:
        if photo is not source:
            photo.close()
    with layer:
        if fill == 'gradient':
            result = _gradient(size, first, second, angle, middle)
        else:
            result = Image.new('RGBA', layer.size, first if fill == 'color' else (0, 0, 0, 0))
        result.alpha_composite(layer)
    # The automatic desktop outline matches the previous TeleGraph runtime icon.
    outline = {'auto': .22, 'circle': .5, 'square': 0, 'rounded': max(0., min(.5, radius))}
    _cutout(result, outline[shape])
    return result


def _prepared(image):
    from PIL import ImageOps
    if image.width * image.height > MAX_PIXELS:
        raise ValueError(tr('Image is too large'))
    # Both sources are private handles. Shrink the long edge before orientation and
    # conversion so a 30 MP photo does not require three full-size RGBA copies.
    image.thumbnail((2048, 2048))
    ImageOps.exif_transpose(image, in_place=True)
    source = image.convert('RGBA')
    source.info.clear()
    return source


def load_icon_source(path):
    """Read the clipboard only in response to Paste. Never interpret clipboard text as a URL."""
    from PIL import Image, ImageGrab
    if path is None:
        try:
            content = ImageGrab.grabclipboard()
        except (NotImplementedError, OSError) as exc:
            raise ValueError(tr('Unavailable on this device.')) from exc
        if isinstance(content, Image.Image):
            try:
                return _prepared(content)
            finally:
                content.close()
        if not isinstance(content, list) or not content:
            raise ValueError(tr('No image on the clipboard.'))
        path = next((name for name in content if Path(name).suffix.lower() in ('.png', '.jpeg', '.jpg', '.webp')
                     and Path(name).is_absolute() and not str(name).startswith(('//', '\\\\'))), None)
        if path is None:
            raise ValueError(tr('No image on the clipboard.'))
    path = Path(path)
    if path.stat().st_size > MAX_BYTES:
        raise ValueError(tr('Image is too large'))
    with Image.open(path, formats=('JPEG', 'PNG', 'WEBP')) as image:
        return _prepared(image)


def export_name(value):
    """The suggested name is a filename, never a path or a preference."""
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', '_', value).strip(' .')
    if name.lower().endswith('.png'):
        name = name[:-4]
    name = name[:60].strip(' .') or 'TeleGraph'
    if re.fullmatch(r'(?:con|prn|aux|nul|com[1-9]|lpt[1-9])(?:\..*)?', name, re.I):
        name = '_' + name
    return name + '.png'


class IconWork:
    """One decode/render/export at a time, retaining only the newest slider values."""
    def __init__(self, window, failed, display, accepted, folder):
        from .image_tools import ImageWork
        self.source = self.pending = self.target = None
        self.generation = 0
        self.exporting = self.adopted = False
        self.folder = Path(folder)
        self.failed, self.display, self.accepted = failed, display, accepted
        self.work = ImageWork(window, self.error)

    def load(self, path, ready):
        def loaded(source):
            self.source = source
            ready()
            self.next()
        return self.work.submit(lambda: load_icon_source(path), loaded)

    def discard(self):
        if self.target is not None and not self.adopted:
            try:
                self.target.unlink(missing_ok=True)
            except OSError:
                pass
            self.target = None

    def error(self, error):
        self.exporting = False
        self.pending = None
        self.discard()
        self.failed(error)

    def preview(self, values):
        if self.work.closed or self.exporting:
            return
        self.generation += 1
        self.pending = ('preview', dict(values), self.generation, None, None)
        self.next()

    def export(self, values, destination=None, exported=None):
        if self.work.closed or self.source is None or self.exporting:
            return False
        self.exporting = True
        self.generation += 1
        self.pending = ('export', dict(values), self.generation, destination, exported)
        self.next()
        return True

    def next(self):
        if self.work.closed or self.source is None or self.work.future is not None or self.pending is None:
            return
        kind, values, epoch, destination, exported = self.pending
        self.pending = None
        if kind == 'preview':
            def done(image):
                try:
                    if epoch == self.generation:
                        self.display(image)
                finally:
                    image.close()
                self.next()
            self.work.submit(lambda: icon_image(self.source, **values, size=PREVIEW), done)
            return

        def save():
            if destination is None:
                self.folder.mkdir(parents=True, exist_ok=True)
                self.target = self.folder / (uuid.uuid4().hex + '.png')
            else:
                # The destination stays unchanged if encoding fails or the window closes.
                fd, filename = tempfile.mkstemp(prefix='.tg-icon-', suffix='.png', dir=destination.parent)
                self.target = Path(filename)
                os.close(fd)
            with icon_image(self.source, **values, size=EXPORT) as image:
                image.save(self.target, format='PNG')
            return self.target

        def saved(target):
            try:
                if destination is None:
                    self.accepted(target)
                else:
                    # Commit only on delivery to a live window. The temporary file is a sibling.
                    os.replace(target, destination)
                    self.target = None
                    self.exporting = False
                    if exported:
                        exported()
            except Exception as exc:
                self.error(exc)
        self.work.submit(save, saved)

    def close(self):
        self.pending = None

        def release():
            if self.source is not None:
                self.source.close()
                self.source = None
            self.discard()
        self.work.close(release)


def choose_icon(app, *, clipboard=False):
    from PIL import ImageTk
    from .app_dialogs import Choice, colorchooser, filedialog, locked_parent
    from .image_tools import release_variables
    from .number_input import slider
    from .scrolling import FlowFrame
    path = None
    if not clipboard:
        path = filedialog.askopenfilename(parent=app.root, filetypes=[(tr('Images'), '*.png *.jpg *.jpeg *.webp')])
        if not path:
            return
    window, frame = app.dialog('Custom app icon', '510x540')
    canvas = tk.Canvas(frame, width=PREVIEW, height=PREVIEW, highlightthickness=0, cursor='fleur')
    canvas.pack(pady=(4, 8))
    # A checkerboard belongs to the canvas only. Both PNG actions retain the actual alpha channel.
    for y in range(0, PREVIEW, 16):
        for x in range(0, PREVIEW, 16):
            shade = '#c9ccd2' if (x + y) % 32 else '#eceef2'
            canvas.create_rectangle(x, y, x + 16, y + 16, fill=shade, outline='')
    painting = canvas.create_image(0, 0, anchor='nw')
    status = ttk.Label(frame, text=tr('Loading...'))
    status.pack(pady=(0, 6))

    tabs = ttk.Notebook(frame)
    tabs.pack(fill='x')
    panes = []
    for label in ('Position', 'Shape', 'Background'):
        pane = ttk.Frame(tabs, padding=8)
        tabs.add(pane, text=tr(label))
        pane.columnconfigure(1, weight=1)
        panes.append(pane)
    position, shape, background = panes
    defaults = {'zoom': 1, 'x': .5, 'y': .5, 'radius': .225, 'angle': 45}
    values = {key: tk.DoubleVar(window, value) for key, value in defaults.items()}
    turns = 0
    colors = [FIRST, SECOND]
    name = tk.StringVar(window, 'TeleGraph')
    shapes = ('auto', 'circle', 'square', 'rounded')
    fills = ('transparent', 'color', 'gradient')
    controls = []
    drag = None

    def settings():
        return dict(zoom=values['zoom'].get(), x=values['x'].get(), y=values['y'].get(), turns=turns,
                    shape=shapes[outline.current()], radius=values['radius'].get(), fill=fills[fill.current()],
                    first=colors[0], second=colors[-1], angle=values['angle'].get(), middle=tuple(colors[1:-1]))

    def draw(*_):
        if worker.source is not None and not worker.exporting:
            status.configure(text=tr('Only on this device'))
            worker.preview(settings())

    def range_row(parent, row, label, key, low, high, **options):
        title = ttk.Label(parent, text=tr(label))
        title.grid(row=row, column=0, padx=(0, 6), pady=3, sticky='w')
        bar = slider(parent, values[key], low, high, draw, **options)
        bar.grid(row=row, column=1, pady=3, sticky='ew')
        controls.extend((bar.scale, bar.field))
        return title, bar

    def picker(parent, label, options):
        ttk.Label(parent, text=tr(label)).grid(row=0, column=0, sticky='w', padx=(0, 6))
        box = Choice(parent, values=[tr(option) for option in options])
        box.grid(row=0, column=1, pady=3, sticky='ew')
        box.current(0)
        box.bind('<<ComboboxSelected>>', update_options)
        controls.append(box)
        return box

    def update_options(*_):
        for item in corners:
            item.grid() if outline.current() == 3 else item.grid_remove()
        for i, button in enumerate(swatches):
            visible = fill.current() == 2 and i < len(colors) or fill.current() == 1 and not i
            button.grid() if visible else button.grid_remove()
        add.grid() if fill.current() == 2 and len(colors) < 4 else add.grid_remove()
        remove.grid() if fill.current() == 2 and len(colors) > 2 else remove.grid_remove()
        for item in angles:
            item.grid() if fill.current() == 2 else item.grid_remove()
        draw()

    def rotate():
        nonlocal turns, drag
        turns = (turns + 1) % 4
        drag = None
        x, y = values['x'].get(), values['y'].get()
        values['x'].set(1 - y)
        values['y'].set(x)
        draw()

    def press(event):
        nonlocal drag
        if worker.source is not None and not worker.exporting:
            drag = DragGate(canvas, event.x, event.y), values['x'].get(), values['y'].get()

    def move(event):
        if drag is None or worker.exporting:
            return
        gate, x, y = drag
        if not gate.ready(event.x, event.y):
            return
        start_x, start_y = gate.x, gate.y
        rx, ry = travel(worker.source.size, values['zoom'].get(), turns)
        values['x'].set(max(0, min(1, x + (event.x - start_x) / (PREVIEW * 2 * rx))))
        values['y'].set(max(0, min(1, y + (event.y - start_y) / (PREVIEW * 2 * ry))))
        draw()

    canvas.bind('<ButtonPress-1>', press)
    canvas.bind('<B1-Motion>', move)
    range_row(position, 0, 'Zoom', 'zoom', .1, 5, typed_high=8)
    range_row(position, 1, 'Horizontal position', 'x', 0, 1)
    range_row(position, 2, 'Vertical position', 'y', 0, 1)
    rotate_button = ttk.Button(position, text=tr('Rotate') + ' 90°', command=rotate)
    rotate_button.grid(row=3, column=0, columnspan=2, pady=(4, 0), sticky='ew')
    controls.append(rotate_button)
    outline = picker(shape, 'Shape', ('Automatic', 'Circle', 'Square', 'Rounded'))
    corners = range_row(shape, 1, 'Corner radius', 'radius', 0, .5, digits=3)
    fill = picker(background, 'Background', ('Transparent', 'Color', 'Gradient'))
    swatches = []

    def swatch(index):
        button = swatches[index]
        sample = tk.PhotoImage(master=window, width=18, height=18)
        sample.put(colors[index], to=(0, 0, 18, 18))
        button.configure(text='  ' + colors[index].upper(), image=sample, compound='left')
        button.sample = sample

    def select(index):
        _, value = colorchooser.askcolor(colors[index], parent=window, title=tr('Background color'))
        if value and not worker.work.closed:
            colors[index] = value
            swatch(index)
            draw()

    def extend():
        _, value = colorchooser.askcolor(colors[-1], parent=window, title=tr('Background color'))
        if value and not worker.work.closed and len(colors) < 4:
            colors.append(value)
            swatch(len(colors)-1)
            update_options()

    def shorten():
        if len(colors) > 2:
            colors.pop()
            update_options()

    for index in range(4):
        button = ttk.Button(background, command=lambda i=index: select(i))
        button.grid(row=1+index//2, column=index%2, pady=3, sticky='ew')
        swatches.append(button)
        controls.append(button)
        if index < len(colors):
            swatch(index)
    edits = ttk.Frame(background)
    edits.grid(row=3, column=0, sticky='w')
    add = ttk.Button(edits, text='+', command=extend, width=3)
    remove = ttk.Button(edits, text='−', command=shorten, width=3)
    add.grid(row=0, column=0)
    remove.grid(row=0, column=1)
    controls.extend((add, remove))
    angles = range_row(background, 4, 'Angle', 'angle', 0, 360, integer=True)

    def enable(value):
        for control in controls:
            control.state(['!disabled'] if value else ['disabled'])

    def failed(error):
        if worker.work.closed:
            return
        if worker.source is None:
            window.destroy()
        else:
            status.configure(text='')
            enable(True)
        app.show_error(error)

    def display(image):
        canvas.image = ImageTk.PhotoImage(image, master=window)
        canvas.itemconfigure(painting, image=canvas.image)
        enable(True)

    def accepted(target):
        app.preferences.save({'custom_icon': str(target), 'official_icon_label': ''})
        worker.adopted = True
        app.refresh_logo()
        app.update_logo_selection()
        window.destroy()

    folder = app.preview_dir if app.demo else app.preferences.path.parent / 'custom-icons'
    worker = IconWork(window, failed, display, accepted, folder)

    def reset():
        nonlocal turns, drag
        turns, drag = 0, None
        for key, value in defaults.items():
            values[key].set(value)
        colors[:] = FIRST, SECOND
        swatch(0)
        swatch(1)
        outline.current(0)
        fill.current(0)
        update_options()

    def exported():
        enable(True)
        worker.preview(settings())
        status.configure(text=tr('Image exported.'))

    def save(export=False):
        destination = None
        if export:
            target = filedialog.asksaveasfilename(parent=window, title=tr('Export icon'),
                                                  initialfile=export_name(name.get()), defaultextension='.png',
                                                  filetypes=[(tr('PNG image'), '*.png')])
            if not target or worker.work.closed:
                return
            destination = Path(target)
            if destination.suffix.lower() != '.png' or (path and destination.resolve() == Path(path).resolve()):
                app.show_error(ValueError(tr('Could not save changes.')))
                return
        if not locked_parent(window) and worker.export(settings(), destination, exported):
            enable(False)
            status.configure(text=tr('Loading...'))

    filename = ttk.Frame(frame)
    filename.pack(fill='x', pady=(10, 4))
    ttk.Label(filename, text=tr('Name')).pack(side='left', padx=(0, 6))
    entry = ttk.Entry(filename, textvariable=name)
    entry.pack(side='left', fill='x', expand=True)
    controls.append(entry)
    actions = FlowFrame(frame)
    actions.pack(fill='x', pady=(4, 0))
    for label, callback in [('Reset', reset), ('Export icon', lambda: save(True)), ('Apply', save)]:
        controls.append(ttk.Button(actions, text=tr(label), command=callback))

    def close(event):
        if event.widget is window:
            worker.close()
            canvas.image = None
            for button in swatches:
                button.sample = None
            release_variables([*values.values(), name])

    window.bind('<Destroy>', close, add='+')
    enable(False)
    update_options()
    worker.load(path, draw)


def reset_icon(app):
    try:
        app.preferences.save({'custom_icon': '', 'official_icon_label': ''})
    except OSError as exc:
        app.show_error(exc)
        return
    app.refresh_logo()
    app.update_logo_selection()
