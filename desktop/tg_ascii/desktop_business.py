"""Edit work hours and business location independently, with account-scoped reads."""
import re
from tkinter import ttk

from .app_dialogs import Choice, messagebox, scrollable
from .desktop_discovery import AccountEditor
from .i18n import tr

DAYS = ('Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday')
DAY = 24 * 60


def _clock(total):
    return f'{total // 60:02d}:{total % 60:02d}'


def format_hours(hours):
    """Split an overnight shift at local midnight for the seven editable rows."""
    rows = [[] for _ in DAYS]
    for start, end in sorted(hours):
        if not 0 <= start < end <= 8 * DAY:
            raise ValueError
        while start < end:
            day, minute = divmod(start, DAY)
            stop = min(end, (day + 1) * DAY)
            rows[day % 7].append((minute, stop - day * DAY))
            start = stop
    return [', '.join(f'{_clock(a)}-{_clock(b)}' for a, b in sorted(row)) for row in rows]


def _minutes(text, closing=False):
    if not re.fullmatch(r'[0-9]{1,2}:[0-5][0-9]', text):
        raise ValueError
    hour, minute = map(int, text.split(':'))
    if hour > 23 and not (closing and hour == 24 and not minute):
        raise ValueError
    return hour * 60 + minute


def parse_hours(rows):
    if len(rows) != len(DAYS):
        raise ValueError
    result = []
    for day, text in enumerate(rows):
        if not text.strip():
            continue
        for period in text.replace('–', '-').replace('—', '-').split(','):
            left, right = period.strip().split('-')
            start, end = _minutes(left.strip()), _minutes(right.strip(), closing=True)
            if start == end:
                raise ValueError
            result.append([day * DAY + start, day * DAY + end + (DAY if end < start else 0)])
    return sorted(result)


def parse_location(address, latitude, longitude):
    address, latitude, longitude = address.strip(), latitude.strip(), longitude.strip()
    if len(address) > 96:
        raise ValueError
    if not latitude and not longitude:
        return address, None, None
    lat, lon = (float(value.replace(',', '.')) for value in (latitude, longitude))
    if not address or not -90 <= lat <= 90 or not -180 <= lon <= 180:
        raise ValueError
    return address, lat, lon


def business_dialog(app):
    from .account_tools import business_info, business_hours, business_location
    window, outer = app.dialog('Telegram Business', '540x700')
    owner = AccountEditor(app, window)
    body = scrollable(outer)
    notice = ttk.Label(body, text=tr('Loading...'), wraplength=300)
    notice.pack(fill='x', pady=4)

    def load():
        retry.pack_forget()
        notice.configure(text=tr('Loading...'))
        owner.submit('business', business_info(owner.backend), loaded, failed)

    def failed(error):
        from .auth import error_message
        notice.configure(text=error_message(error))
        retry.pack(fill='x')

    def loaded(info):
        if not info.get('allowed'):
            notice.configure(text=tr('This account cannot edit Telegram Business settings.'))
            return
        notice.pack_forget()
        ttk.Label(body, text=tr('Opening hours'), style='Title.TLabel').pack(fill='x')
        zones = {z['id']: z.get('name') or z['id'] for z in info['zones']}
        current = info.get('timezone') or ''
        zones.setdefault(current, current or '—')
        zone_ids = list(zones)
        ttk.Label(body, text=tr('Time zone')).pack(fill='x', pady=(8, 2))
        zone = Choice(body, values=[name if name == key or not key else name + ' · ' + key
                                    for key, name in zones.items()])
        zone.current(zone_ids.index(current))
        zone.pack(fill='x')
        hint = ttk.Label(body, wraplength=320, style='Muted.TLabel',
                         text=tr('Use separate shifts, e.g. 09:00-14:00, 16:00-20:00. Leave closed days blank. For a full day use 00:00-24:00.'))
        hint.pack(fill='x', pady=(8, 0))
        shifts = [app.field(body, label, value) for label, value in zip(DAYS, format_hours(info['hours']))]
        time_status = ttk.Label(body, wraplength=300)
        time_status.pack(fill='x')
        buttons = []

        def save_hours():
            if not owner.valid():
                return
            try:
                hours = parse_hours([field.get() for field in shifts])
                if zone.current() < 0:
                    raise ValueError
                timezone = zone_ids[zone.current()]
                if hours and not timezone:
                    raise ValueError
            except ValueError:
                time_status.configure(text=tr('Check the opening hours.'))
                return
            if not hours and info['hours'] and not messagebox.askyesno(
                    tr('Opening hours'), tr('Remove opening hours from your profile?'), parent=window):
                return
            owner.commit(business_hours(owner.backend, timezone, hours), time_status,
                         [*buttons, zone, *(field.entry for field in shifts)],
                         lambda _: info.update(hours=hours, timezone=timezone))

        buttons.append(ttk.Button(body, text=tr('Save opening hours'), command=save_hours))
        buttons[-1].pack(fill='x', pady=5)
        ttk.Separator(body).pack(fill='x', pady=10)
        ttk.Label(body, text=tr('Location'), style='Title.TLabel').pack(fill='x')
        address = app.field(body, 'Address', info.get('address') or '')
        ttk.Label(body, text=tr('Coordinates are optional. Enter both or neither.'),
                  wraplength=320, style='Muted.TLabel').pack(fill='x', pady=(8, 0))
        lat, lon = [app.field(body, label, '' if info[key] is None else str(info[key]))
                    for key, label in (('lat', 'Latitude'), ('lon', 'Longitude'))]
        location_status = ttk.Label(body, wraplength=300)
        location_status.pack(fill='x')

        def save_location():
            if not owner.valid():
                return
            try:
                values = parse_location(address.get(), lat.get(), lon.get())
            except ValueError:
                location_status.configure(text=tr('Check the address and coordinates.'))
                return
            if not values[0] and info.get('address') and not messagebox.askyesno(
                    tr('Location'), tr('Remove the location from your profile?'), parent=window):
                return
            owner.commit(business_location(owner.backend, *values), location_status,
                         [*buttons, address.entry, lat.entry, lon.entry],
                         lambda _: info.update(address=values[0], lat=values[1], lon=values[2]))

        buttons.append(ttk.Button(body, text=tr('Save location'), command=save_location))
        buttons[-1].pack(fill='x', pady=5)

    retry = ttk.Button(body, text=tr('Retry'), command=load)
    load()
