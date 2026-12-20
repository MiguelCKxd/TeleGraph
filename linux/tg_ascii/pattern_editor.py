"""Small local editor for gallery patterns. The server catalogue remains immutable."""
import asyncio
import copy
from pathlib import Path
import tkinter as tk
from tkinter import colorchooser, ttk
from types import SimpleNamespace
import uuid

from .contact_profile import ProfileRequests
from .i18n import tr
from .wallpaper_render import render_wallpaper


FIELDS = ('background_color', 'second_background_color', 'third_background_color', 'fourth_background_color')


def variant(record, colors, rotation, intensity):
    value = copy.copy(record)
    value.settings = copy.copy(getattr(record, 'settings', None)) or SimpleNamespace()
    for i, key in enumerate(FIELDS):
        setattr(value.settings, key, colors[i] if i < len(colors) else None)
    value.settings.intensity = max(-100, min(100, int(intensity)))
    value.settings.rotation = int(rotation) % 360
    return value


class PatternEditor:
    def __init__(self, app, window, content, label, apply, record, source, ready):
        self.app, self.window, self.label, self.apply = app, window, label, apply
        self.record, self.source, self.ready = record, source, ready
        self.jobs = ProfileRequests(app, window, app.ui_account, app.service.backend)
        self.pending = None
        window.bind('<Destroy>', self.close, add='+')
        settings = getattr(record, 'settings', None)
        self.colors = [getattr(settings, key) for key in FIELDS if getattr(settings, key, None) is not None] or [0xd6e2d1]
        intensity = getattr(settings, 'intensity', None)
        self.intensity = tk.IntVar(window, value=50 if intensity is None else intensity)
        self.rotation = tk.IntVar(window, value=getattr(settings, 'rotation', 0) or 0)
        self.colored = tk.BooleanVar(window, value=self.intensity.get() < 0)
        self.palette = ttk.Frame(content)
        self.palette.pack(fill='x')
        self.controls()
        ttk.Checkbutton(content, text=tr('Colored silhouettes'), variable=self.colored, command=self.invert).pack(anchor='w')
        for title, variable, start, end, step in (('Intensity', self.intensity, -100, 100, 1),
                                                   ('Rotation', self.rotation, 0, 315, 45)):
            row = ttk.Frame(content)
            row.pack(fill='x')
            ttk.Label(row, text=tr(title), width=15).pack(side='left')
            bar = tk.Scale(row, from_=start, to=end, resolution=step, orient='horizontal', variable=variable,
                           command=lambda _: self.schedule(), highlightthickness=0)
            bar.pack(fill='x', expand=True)
            if title == 'Rotation':
                self.angle = bar
        self.angle.configure(state='normal' if len(self.colors) == 2 else 'disabled')
        self.status = ttk.Label(content, text='', wraplength=480)
        self.status.pack(fill='x')

    def controls(self):
        for child in self.palette.winfo_children():
            child.destroy()
        for index, value in enumerate(self.colors):
            color = f'#{value & 0xffffff:06x}'
            tk.Button(self.palette, text=color, highlightbackground=color, bg=color,
                      command=lambda i=index: self.choose(i)).pack(side='left', padx=2)
        if len(self.colors) < 4:
            ttk.Button(self.palette, text='+', command=lambda: self.resize(True), width=3).pack(side='left')
        if len(self.colors) > 1:
            ttk.Button(self.palette, text='−', command=lambda: self.resize(False), width=3).pack(side='left')

    def choose(self, index):
        _, color = colorchooser.askcolor(f'#{self.colors[index] & 0xffffff:06x}', parent=self.window)
        if color and self.jobs.valid():
            self.colors[index] = int(color[1:], 16)
            self.controls()
            self.schedule()

    def resize(self, add):
        if add:
            self.colors.append(0x79a9ba)
        else:
            self.colors.pop()
        self.controls()
        self.angle.configure(state='normal' if len(self.colors) == 2 else 'disabled')
        self.schedule()

    def invert(self):
        self.intensity.set((abs(self.intensity.get()) or 50) * (-1 if self.colored.get() else 1))
        self.schedule()

    def schedule(self):
        if not self.jobs.valid():
            return
        self.colored.set(self.intensity.get() < 0)
        self.jobs.reset()
        if self.pending is not None:
            self.window.after_cancel(self.pending)
        self.apply.configure(state='disabled')
        self.status.configure(text=tr('Loading...'))
        self.pending = self.window.after(140, self.draw)

    def draw(self):
        self.pending = None
        record = variant(self.record, self.colors, self.rotation.get(), self.intensity.get())
        target = Path(self.app.preview_dir) / ('pattern-' + uuid.uuid4().hex + '.jpg')
        self.jobs.submit('render', asyncio.to_thread(render_wallpaper, record, self.source, target),
                         self.show, lambda exc: self.status.configure(text=str(exc)))

    def show(self, path):
        image = self.app.load_photo(path, (400, 310))
        if not image:
            self.status.configure(text=tr('Unavailable'))
            return
        self.label.configure(image=image)
        self.label.image = image
        self.ready(path)
        self.apply.configure(state='normal')
        self.status.configure(text='')

    def close(self, event):
        if event.widget is self.window:
            if self.pending is not None:
                self.window.after_cancel(self.pending)
            self.jobs.close()
