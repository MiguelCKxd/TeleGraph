"""Global search filters and contact birthdays, using the active account only."""
from datetime import datetime, timedelta
import tkinter as tk
from tkinter import ttk

from .app_dialogs import Choice, scrollable
from .contact_profile import ProfileRequests
from .i18n import tr

KINDS = {'all': 'All', 'photos': 'Photos', 'video': 'Videos', 'files': 'Files', 'music': 'Music',
         'voice': 'Voice messages', 'links': 'Links', 'gifs': 'GIFs', 'round': 'Video messages', 'polls': 'Polls'}
SCOPES = {'all': 'All', 'users': 'Private chats', 'groups': 'Groups', 'channels': 'Channels'}


def date_range(start, end):
    """Include the full final local calendar day, even across a DST change."""
    def stamp(raw, last):
        if not raw.strip():
            return 0
        date = datetime.strptime(raw.strip(), '%Y-%m-%d')
        value = int((date + timedelta(days=1)).timestamp()) - 1 if last else int(date.timestamp())
        if not 0 <= value <= 2147483647:
            raise ValueError
        return value

    low, high = stamp(start, False), stamp(end, True)
    if low and high and low > high:
        raise ValueError
    return low, high


def install_filters(app):
    app.search_filters = {}
    if app.demo:
        return
    entry = app.search.entry
    button = ttk.Button(entry.master, text=tr('Filters'), width=-4, command=lambda: filters_dialog(app))
    button.pack(side='right', before=entry, padx=(4, 0))
    app.search_filter_button = button
    # In a narrow sidebar the entry must keep a usable insertion point.
    button.natural_width = button.winfo_reqwidth()
    entry.master.bind('<Configure>', lambda event: _filter_label(app, event), add='+')


def _filter_label(app, event=None):
    button = app.search_filter_button
    if event is not None and event.widget is not button.master:
        return
    text = '≡' if button.master.winfo_width() < button.natural_width + 145 else tr('Filters')
    text += (' •' if app.search_filters else '')
    if button.cget('text') != text:
        button.configure(text=text, width=3 if text.startswith('≡') else -4)


def filters_dialog(app):
    account, backend = app.ui_account, app.service.backend
    window, outer = app.dialog('Search filters', '420x480')
    body = scrollable(outer)
    previous = app.search_filters
    query = app.field(body, 'Search', app.search.get(), emoji=False)
    from .desktop_cloud import show, title
    ttk.Button(body, text=title('posts'), command=lambda: account_current(app, account, backend)
               and show(app, 'posts', prefill=query.get().strip())).pack(fill='x', pady=(4, 0))

    def options(title, values, field):
        ttk.Label(body, text=tr(title)).pack(fill='x', pady=(8, 2))
        box = Choice(body, values=[tr(label) for label in values.values()])
        box.current(list(values).index(previous.get(field, 'all')))
        box.pack(fill='x')
        return box

    kind = options('Message type', KINDS, 'kind')
    scope = options('Chat type', SCOPES, 'scope')

    def day(key):
        stamp = previous.get(key)
        return datetime.fromtimestamp(stamp).strftime('%Y-%m-%d') if stamp else ''
    start = app.field(body, 'From (YYYY-MM-DD)', day('min_date'), emoji=False)
    end = app.field(body, 'Until (YYYY-MM-DD)', day('max_date'), emoji=False)
    archived = tk.BooleanVar(window, previous.get('archived', False))
    ttk.Checkbutton(body, text=tr('Archived chats only'), variable=archived).pack(anchor='w', pady=8)
    status = ttk.Label(body, wraplength=320)
    status.pack(fill='x')

    def apply(reset=False):
        if app.ui_account != account or app.service.backend is not backend:
            window.destroy()
            return
        filters = {}
        term = query.get().strip()
        if not reset:
            try:
                low, high = date_range(start.get(), end.get())
            except (OSError, ValueError, OverflowError):
                status.configure(text=tr('Check the dates and their order.'))
                return
            media = list(KINDS)[kind.current()]
            if len(term) < 2 and media == 'all':
                status.configure(text=tr('Enter a search term or select a media type.'))
                return
            fields = dict(kind=media, scope=list(SCOPES)[scope.current()], min_date=low,
                          max_date=high, archived=archived.get())
            filters = {name: value for name, value in fields.items() if value and value != 'all'}
        window.destroy()
        app.search_filters = filters
        _filter_label(app)
        app.search.set(term)
        app.run_global_search()

    ttk.Button(body, text=tr('Apply'), command=apply).pack(fill='x', pady=4)
    ttk.Button(body, text=tr('Reset'), command=lambda: apply(True)).pack(fill='x')
    query.entry.focus_set()
    window.bind('<Return>', lambda _: apply())


def birthday_label(row):
    when = {-1: tr('Yesterday'), 0: tr('Today'), 1: tr('Tomorrow')}[row['when']]
    date = f"{row['day']:02d}/{row['month']:02d}"
    if row.get('year'):
        date += f"/{row['year']}"
    return f"{when} · {date} · {row['name']}"


def install_birthdays(app, window, row):
    """The core owns the six-hour cache. A failed birthday read never hides contacts."""
    if app.demo:
        return
    from .account_tools import birthdays
    owner = ProfileRequests(app, window, app.ui_account, app.service.backend)
    window.bind('<Destroy>', lambda e: owner.close() if e.widget == window else None, add='+')
    records = []

    def show():
        if not owner.valid():
            return
        popup, body = app.dialog('Birthdays', '480x420')
        if not records:
            ttk.Label(body, text=tr('No birthdays nearby.')).pack(fill='x')
            return
        listing = ttk.Treeview(body, selectmode='browse', show='tree')
        listing.column('#0', minwidth=80)
        for record in records:
            listing.insert('', 'end', iid=str(record['id']), text=birthday_label(record))

        def selected(*_):
            if owner.valid() and listing.selection():
                from .contact_tools import open_contact_cards
                open_contact_cards(app, [int(listing.selection()[0])])
        listing.bind('<Return>', selected)
        listing.bind('<Double-Button-1>', selected)
        ttk.Button(body, text=tr('Contact card'), command=selected).pack(side='bottom', fill='x', pady=5)
        bar = ttk.Scrollbar(body, orient='vertical', command=listing.yview)
        listing.configure(yscrollcommand=bar.set)
        bar.pack(side='right', fill='y')
        listing.pack(fill='both', expand=True)
        listing.selection_set(str(records[0]['id']))
        listing.focus_set()

    def loaded(rows):
        records[:] = sorted(rows, key=lambda x: (x['when'] % 3, x['name'].casefold()))
        button.configure(text=f"{tr('Birthdays')} · {len(records)}", command=show, state='normal')

    def failed(_):
        button.configure(text=tr('Birthdays') + ' · ' + tr('Retry'), command=load, state='normal')

    def load():
        if owner.valid():
            button.configure(state='disabled')
            owner.submit('birthdays', birthdays(owner.backend), loaded, failed)
    button = ttk.Button(row, text=tr('Birthdays'))
    button.pack(side='right', padx=(4, 0))
    load()


def account_current(view, account, backend):
    """Worker-safe check. A linked topic can remain pinned to a different account.

    Check the existing registry entry without creating a new session through
    Accounts.backend on logout. Do not query Tk from an RPC validator.
    """
    owner = getattr(view, 'app', view)
    if (view.ui_account != account or getattr(view.service, 'current', account) != account
            or getattr(view, '_switching_account', False)
            or getattr(view, 'closed', False) or getattr(view, 'closing', False)
            or getattr(owner, 'closed', False) or getattr(owner, 'closing', False)
            or account in getattr(owner, '_logging_out_accounts', ())):
        return False
    registry = getattr(owner.service, 'services', None)
    service = registry.get(account) if registry is not None else view.service
    return service is not None and getattr(service, 'backend', None) is backend


class AccountEditor(ProfileRequests):
    """Cancel reads on dismissal, while allowing an explicit save to finish."""
    def __init__(self, app, window):
        super().__init__(app, window, app.ui_account, app.service.backend)
        self.saving = False
        window.bind('<Destroy>', lambda e: self.close() if e.widget == window else None, add='+')

    def account_active(self):
        return account_current(self.app, self.account, self.backend)

    def valid(self):
        return self.account_active() and super().valid()

    def commit(self, operation, label, buttons, done=lambda _: None, failed=None):
        if self.saving or not self.valid():
            operation.close()
            return
        self.saving = True
        label.configure(text=tr('Saving...'))
        enabled = [button for button in buttons if not button.instate(['disabled'])]
        for button in enabled:
            button.state(['disabled'])

        def finish(error=None, result=None):
            self.saving = False
            if not self.valid():
                if error and self.account_active():
                    self.app.show_error(error)
                return
            for button in enabled:
                button.state(['!disabled'])
            if error:
                if failed is not None:
                    failed(error)
                    return
                from .auth import error_message
                label.configure(text=error_message(error))
            else:
                label.configure(text=tr('Saved.'))
                done(result)

        self.app.worker.submit(operation, lambda result: finish(result=result), finish)
