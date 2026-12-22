"""Local sensitivity for app-owned gestures, without changing Tk class bindings."""
import sys
import time

# Min, max, initial value when switching from a default to a manual value.
# The zero sentinel preserves the *individual* timings of existing controls.
LIMITS = {
    'double_tap_ms': (150, 700, 350),
    'long_press_ms': (200, 1500, 550),
    'drag_threshold': (2, 48, 8),
    'swipe_threshold': (30, 180, 100),
}
LABELS = {
    'double_tap_ms': ('Double tap interval', 'ms'),
    'long_press_ms': ('Long press duration', 'ms'),
    'drag_threshold': ('Drag detection distance', 'px'),
    'swipe_threshold': ('Swipe action distance', '%'),
}


def system_interval():
    """OS click timing in ms, only when we can actually query it."""
    try:
        if sys.platform == 'darwin':
            from AppKit import NSEvent
            return max(1, round(NSEvent.doubleClickInterval() * 1000))
        if sys.platform == 'win32':
            import ctypes
            return int(ctypes.windll.user32.GetDoubleClickTime())
    except (ImportError, OSError, AttributeError, RuntimeError, ValueError):
        pass
    return 0


def validated_gestures(values):
    result = dict.fromkeys(LIMITS, 0)
    for key, (low, high, _) in LIMITS.items():
        value = values.get(key)
        if type(value) is int and (low <= value <= high or
                                   (value == -1 and key == 'double_tap_ms' and system_interval())):
            result[key] = value
    return result


def option(widget, key, default=0):
    # All dialogs, including detached chat windows, share their root's live
    # preference snapshot. No disk reads or Tk timer changes on movement.
    root = widget._root() if hasattr(widget, '_root') else widget
    value = getattr(root, '_shape_values', {}).get(key, 0)
    if value == -1 and key == 'double_tap_ms':
        return system_interval() or default
    low, high, _ = LIMITS[key]
    return value if type(value) is int and low <= value <= high else default


def swipe(widget, distance):
    """Scale the existing action distance, not the animation's travel."""
    return max(1, round(distance * option(widget, 'swipe_threshold', 100) / 100))


class TapSequence:
    """Tk can send either Press or Double on a second click. Count it once."""
    last = None

    def accept(self, event, token, interval):
        now = getattr(event, 'time', 0) or time.monotonic_ns() // 1_000_000
        if self.last:
            then, x, y, previous = self.last
            if (previous == token and max(abs(event.x - x), abs(event.y - y)) <= 5
                    and ((now - then) & 0xffffffff) <= interval):
                self.last = None
                return True
        self.last = now, event.x, event.y, token
        return False


class DragGate:
    """Wait for deliberate movement, then allow an uninterrupted return."""
    def __init__(self, widget, x, y):
        self.x, self.y = x, y
        self.distance = option(widget, 'drag_threshold')
        self.started = False

    def ready(self, x, y):
        if not self.started:
            self.started = abs(x - self.x) + abs(y - self.y) >= self.distance
        return self.started


def bind_picture(widget, press, move, release, double):
    """Use the same double-click and drag logic in both picture viewers."""
    taps = TapSequence()
    gate = None

    def start(event):
        nonlocal gate
        interval = option(widget, 'double_tap_ms')
        if interval and taps.accept(event, None, interval):
            gate = None
            return double(event)
        gate = DragGate(widget, event.x, event.y)
        return press(event)

    def motion(event):
        if gate and gate.ready(event.x, event.y):
            if abs(event.x - gate.x) + abs(event.y - gate.y) >= (gate.distance or 5):
                taps.last = None
            return move(event)

    def end(event):
        nonlocal gate
        current, gate = gate, None
        if current:
            return release(event, current)

    widget.bind('<ButtonPress-1>', start)
    widget.bind('<B1-Motion>', motion)
    widget.bind('<ButtonRelease-1>', end)
    widget.bind('<Double-Button-1>', lambda e: start(e) if option(widget, 'double_tap_ms') else double(e))


def gesture_settings(parent, values):
    import tkinter as tk
    from tkinter import ttk
    from .app_dialogs import Choice
    from .i18n import tr
    from .number_input import slider

    section = ttk.LabelFrame(parent, text=tr('Gesture sensitivity'), padding=8)
    section.pack(fill='x', pady=8)
    ttk.Label(section, wraplength=350, text=tr(
        'Applies to gestures handled by TeleGraph. System controls keep their own settings.'
    )).pack(fill='x', pady=4)
    initial = validated_gestures(values)

    def control(key):
        low, high, default = LIMITS[key]
        label, unit = LABELS[key]
        group = ttk.Frame(section)
        group.pack(fill='x', pady=5)
        ttk.Label(group, text=f'{tr(label)} ({unit})', wraplength=350).pack(anchor='w')
        choices = {0: tr('App default')}
        if key == 'double_tap_ms' and system_interval():
            choices[-1] = tr('System default')
        choices[None] = tr('Custom')
        modes = tuple(choices)
        mode = Choice(group, values=list(choices.values()))
        value = initial[key]
        mode.current(modes.index(None if value > 0 else value))
        mode.pack(fill='x', pady=3)
        variable = tk.DoubleVar(group, value if value > 0 else default)
        bar = slider(group, variable, low, high, integer=True)

        def toggle(*_):
            if modes[mode.current()] is None:
                bar.pack(fill='x', pady=2)
            else:
                bar.pack_forget()

        def read():
            state = modes[mode.current()]
            if state is not None:
                return state
            bar.field.apply()
            return round(variable.get())

        def reset():
            mode.current(0)
            variable.set(default)
            toggle()

        mode.bind('<<ComboboxSelected>>', toggle)
        toggle()
        return read, reset

    rows = {key: control(key) for key in LIMITS}

    def restore():
        for _, reset in rows.values():
            reset()

    ttk.Button(section, text=tr('Reset gestures'), command=restore).pack(fill='x', pady=6)
    return lambda: {key: read() for key, (read, _) in rows.items()}
