"""3.5.1: «Delete by period» dialog shared by the notification and download histories."""
from datetime import date, datetime

from .history_retention import PERIODS, day_range, period_range


def parse_day(text):
    return datetime.strptime(text.strip(), '%Y-%m-%d').date()


def ask_period(app, parent, apply):
    """Choose a preset period or two dates; ``apply(start, end)`` deletes those entries
    after a confirmation. Saved files are never touched."""
    import time
    import tkinter as tk
    from tkinter import ttk
    from .app_dialogs import messagebox
    from .i18n import tr
    window, frame = app.dialog('Delete by period', '420x360')
    choice = tk.StringVar(value='day')
    for key, _, label in PERIODS:
        ttk.Radiobutton(frame, text=tr(label), value=key, variable=choice).pack(fill='x', pady=2)
    ttk.Radiobutton(frame, text=tr('Between two dates'), value='dates', variable=choice).pack(fill='x', pady=(8, 2))
    dates = ttk.Frame(frame); dates.pack(fill='x', padx=(24, 0))
    today = date.today().isoformat()
    first, last = tk.StringVar(value=today), tk.StringVar(value=today)
    for label, variable in (('From', first), ('To', last)):
        row = ttk.Frame(dates); row.pack(fill='x', pady=2)
        ttk.Label(row, text=tr(label), width=8).pack(side='left')
        entry = ttk.Entry(row, textvariable=variable, width=12); entry.pack(side='left')
        entry.bind('<FocusIn>', lambda _: choice.set('dates'))
    ttk.Label(frame, text=tr('Dates as YYYY-MM-DD; both days are included.'), style='Muted.TLabel').pack(fill='x', pady=4)

    def delete():
        try:
            if choice.get() == 'dates':
                start, end = day_range(parse_day(first.get()), parse_day(last.get()))
            else:
                start, end = period_range(choice.get(), time.time())
        except ValueError:
            app.show_error(ValueError(tr('Invalid date.')))
            return
        if messagebox.askyesno(tr('Delete by period'), tr('Delete the entries of this period? Saved files are kept.'),
                               parent=window):
            window.destroy()
            apply(start, end)

    footer = ttk.Frame(frame); footer.pack(side='bottom', fill='x', pady=(6, 0))
    ttk.Button(footer, text=tr('Delete'), command=delete).pack(side='right')
    ttk.Button(footer, text=tr('Cancel'), command=window.destroy).pack(side='right', padx=6)
    return window
