"""A single, opt-in Tk clock. Recolour only existing, visible drawing primitives."""
from time import monotonic
from tkinter import TclError
from weakref import WeakKeyDictionary

from .color_gradients import moving_line


class _Clock:
    def __init__(self, root):
        self.root = root
        self.jobs = WeakKeyDictionary()
        self.timer = None

    def change(self, widget, slot, paint):
        if paint:
            self.jobs.setdefault(widget, {})[slot] = paint
            if self.timer is None:
                self.timer = self.root.after(85, self.tick)
        elif widget in self.jobs:
            self.jobs[widget].pop(slot, None)
            if not self.jobs[widget]:
                self.jobs.pop(widget)
            if not self.jobs and self.timer is not None:
                self.root.after_cancel(self.timer)
                self.timer = None

    def tick(self):
        self.timer = None
        start = monotonic()
        any_visible = False
        # The Tcl focus path is empty while another app has focus. It also
        # works when a themed widget or a modal dialog owns the focus.
        from .transitions import system_reduces_motion
        focused = self.root.tk.call('focus', '-displayof', self.root._w) and not system_reduces_motion()
        for widget, slots in list(self.jobs.items()):
            if not widget.winfo_exists():
                self.jobs.pop(widget, None)
            elif focused and widget.winfo_viewable():
                any_visible = True
                for slot, render in tuple(slots.items()):
                    try:
                        if render(widget, (start % 16) / 16) is False:
                            self.change(widget, slot, None)
                    except TclError:
                        # E.g. a theme reload released a PhotoImage first.
                        self.change(widget, slot, None)
        if self.jobs and self.timer is None:
            # Drop frames on a busy machine rather than queuing callbacks.
            cost = monotonic() - start
            delay = max(80, min(400, int(cost * 5000))) if any_visible else 500
            self.timer = self.root.after(delay, self.tick)


def watch(widget, slot, callback):
    """Use functions without a reference to the widget, even after destruction."""
    root = widget._root()
    clock = getattr(root, '_tg_ramp_clock', None)
    if clock is None:
        if callback is None:
            return
        clock = root._tg_ramp_clock = _Clock(root)
    clock.change(widget, slot, callback)


def reset_canvas(canvas):
    """Called alongside delete('all'), including when a settings tab is hidden."""
    if isinstance(getattr(canvas, '_tg_ramp_items', None), dict):
        canvas._tg_ramp_items.clear()
        watch(canvas, 'bands', None)
    if getattr(canvas, '_incoming', None) is not None:
        watch(canvas, 'incoming', None)


def band(canvas, item, colors, index):
    items = getattr(canvas, '_tg_ramp_items', None)
    if not items:
        items = canvas._tg_ramp_items = {}
        canvas._tg_ramp_check = 0
        watch(canvas, 'bands', _paint_bands)
    items[item] = colors, index


def _paint_bands(canvas, phase):
    # No extra Tk items or tags. The same bands move with their original
    # message and the clock never reflows text or invokes a history refresh.
    items = canvas._tg_ramp_items
    now = monotonic()
    if now >= canvas._tg_ramp_check:
        canvas._tg_ramp_check = now + 1
        for stale in items.keys() - set(canvas.find_all()):
            items.pop(stale, None)
        if not items:
            return False
    left, top = canvas.canvasx(0), canvas.canvasy(0)
    visible = canvas.find_overlapping(left, top, left + canvas.winfo_width(), top + canvas.winfo_height())
    palettes = {}
    for item in visible:
        if item not in items:
            continue
        colors, index = items[item]
        if colors not in palettes:
            # Sample a larger strip than the number of bands for smooth
            # changes of colour even on short underlines.
            line = moving_line(colors, 512, phase)
            palettes[colors] = ['#%02x%02x%02x' % line.getpixel((round(i * 511 / (len(colors)-1)), 0))
                                for i in range(len(colors))]
        canvas.itemconfigure(item, fill=palettes[colors][index])
