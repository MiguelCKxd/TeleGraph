"""One to four colours. The owning settings form decides when to persist them."""
import tkinter as tk
from tkinter import ttk

from .app_dialogs import colorchooser, locked_parent
from .color_gradients import MOTION_ROLES, motion_exceptions, stop_keys
from .i18n import tr


class GradientMotionDraft:
    """One general switch and independent overrides. Commit on the owning form's Save."""
    def __init__(self, owner, values):
        self.global_switch = tk.BooleanVar(owner, values.get('animate_color_stops', False))
        self.exceptions = motion_exceptions(values.get('color_motion_exceptions'))
        self.overrides = {}
        self.reset = False

    def choice(self, row, role):
        selected = self.global_switch.get() != (MOTION_ROLES[role] in self.exceptions)
        self.overrides[role] = tk.BooleanVar(row, selected)
        return self.overrides[role]

    def apply_to_all(self):
        self.reset = True
        self.exceptions.clear()
        for value in self.overrides.values():
            value.set(self.global_switch.get())

    def read(self, current):
        # The contact editor may have been saved while Settings was open.
        exceptions = set() if self.reset else motion_exceptions(current.get('color_motion_exceptions'))
        enabled = self.global_switch.get()
        for role, value in self.overrides.items():
            key = MOTION_ROLES[role]
            if enabled == value.get():
                exceptions.discard(key)
            else:
                exceptions.add(key)
        return dict(animate_color_stops=enabled, color_motion_exceptions=','.join(sorted(exceptions)))


class GradientControls:
    """Wrap with FlowFrame. Keep the primary picker and its inherited theme independent."""

    def __init__(self, row, fields, values, role, fallback, changed=None, label=None, motion=None):
        self.row, self.fallback, self.changed = row, fallback, changed
        self.title = label or tr('Gradient')
        self.keys = stop_keys(role)
        self.variables = []
        for key in self.keys:
            if key not in fields:
                fields[key] = tk.StringVar(row, values.get(key, ''))
            self.variables.append(fields[key])
        self.choose = ttk.Button(row, text=self.title, command=lambda: self.pick(-1))
        self.buttons = [ttk.Button(row, width=3, command=lambda i=i: self.pick(i)) for i in range(3)]
        self.more = ttk.Button(row, text='+', width=3, command=lambda: self.pick(len(self.colors())))
        self.less = ttk.Button(row, text='−', width=3, command=lambda: self.update(self.colors()[:-1]))
        self.clear = ttk.Button(row, text=tr('Default'), command=lambda: self.update([]))
        self.motion = motion
        if motion:
            self.animated = motion.choice(row, role)
            self.animate = ttk.Checkbutton(row, text=tr('Animate gradient'), variable=self.animated,
                                           command=self.changed)
        row.bind('<Destroy>', self.close, add='+')
        self.refresh()

    def close(self, event):
        if event.widget is self.row:
            for button in self.buttons:
                button.sample = None
            self.variables.clear()
            self.fallback = self.changed = None

    def colors(self):
        if not self.variables[-1].get():
            return []
        return [v.get() for v in self.variables if v.get()]

    def pick(self, index):
        colors = self.colors()
        if not colors:
            index = 0
        if index >= 3:
            return
        current = colors[min(index, len(colors)-1)] if colors else self.fallback()
        parent = self.row.winfo_toplevel()
        value = colorchooser.askcolor(color=current, parent=parent, title=self.title)[1]
        if value and self.row.winfo_exists() and not locked_parent(parent):
            if index == len(colors):
                colors.append(value.lower())
            else:
                colors[index] = value.lower()
            self.update(colors)

    def update(self, colors):
        # Appending a new endpoint moves the old one into the nearest free middle slot.
        for var, value in zip(self.variables, colors[:-1] + [''] * (3-len(colors)) + colors[-1:]):
            var.set(value)
        self.refresh()
        if self.changed:
            self.changed()

    def refresh(self):
        colors = self.colors()
        self.more.flow_hidden = not colors or len(colors) == 3
        self.less.flow_hidden = len(colors) < 2
        self.clear.flow_hidden = not colors
        if self.motion:
            self.animate.flow_hidden = not colors
            if not colors:
                self.animated.set(self.motion.global_switch.get())
        for i, button in enumerate(self.buttons):
            button.flow_hidden = i >= len(colors)
            if not button.flow_hidden:
                if getattr(button, 'sample', None) is None:
                    button.sample = tk.PhotoImage(master=self.row, width=14, height=14)
                button.sample.put(colors[i], to=(0, 0, 14, 14))
                button.configure(text=' ' + str(i+2), image=button.sample, compound='left')
        if self.row.winfo_ismapped():
            self.row.arrange()
