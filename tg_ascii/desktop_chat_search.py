"""5.1.1: the search bar of a chat, as in Telegram Desktop.

Ctrl+F (⌘F on macOS) or «Search» in the chat header opens a field under the header. Typing searches
the whole chat after a short pause; the chat jumps to the newest match and highlights it. The counter
reads «3 of 12»; Enter and ↑ go to older matches, Shift+Enter and ↓ to newer ones, loading the
history around each one when it is not on screen. «≡» shows the matches as a list (a click jumps to
the message) and Esc closes the bar. With «Classic chat search» on, the search window of earlier
versions opens instead.
"""
import sys
import tkinter as tk
from tkinter import ttk

from .chat_search import DEBOUNCE_MS, PAGE, SearchSession, normalized
from .i18n import tr


def classic(app):
    return bool(getattr(getattr(app, 'preferences', None), 'values', {}).get('classic_chat_search', False))


def open_search(app):
    """«Search in chat»: the bar, or the window of earlier versions with «Classic chat search»."""
    if getattr(app, 'active', None) is None:
        return
    from .desktop_saved import in_saved, show_browser
    if in_saved(app):
        show_browser(app, search=True)
        return
    if classic(app):
        app.message_browser(False)
        return
    bar = getattr(app, 'chat_search_bar', None)
    if bar is None or not bar.exists():
        return
    bar.open()


def close_search(app):
    bar = getattr(app, 'chat_search_bar', None)
    if bar is not None and bar.exists():
        bar.close(focus=False)


def install(app, conversation, header):
    """Build the (hidden) bar under ``header`` and the keyboard shortcut of this window."""
    bar = ChatSearchBar(app, conversation, header)
    app.chat_search_bar = bar

    def shortcut(_event=None):
        if getattr(app, 'active', None) is not None:
            open_search(app)
            return 'break'
        return None
    sequences = ['<Control-f>', '<Control-F>']
    if sys.platform == 'darwin':
        sequences += ['<Command-f>', '<Command-F>']
    for sequence in sequences:
        app.root.bind(sequence, shortcut)
        # Text widgets move the cursor with Control-F before the window sees it.
        for widget in (getattr(app, 'editor', None), getattr(app, 'history', None)):
            if widget is not None:
                widget.bind(sequence, shortcut)
    return bar


class ChatSearchBar:
    def __init__(self, app, parent, header):
        self.app, self.header = app, header
        self.session = None
        self._timer = None
        self._request = None
        self._list_shown = False
        self.frame = ttk.Frame(parent)
        self.query = tk.StringVar()
        ttk.Label(self.frame, text=tr('Search in chat'), style='Muted.TLabel').pack(side='left', padx=(0, 6))
        self.entry = ttk.Entry(self.frame, textvariable=self.query)
        self.entry.pack(side='left', fill='x', expand=True)
        self.counter = tk.StringVar()
        ttk.Label(self.frame, textvariable=self.counter, style='Muted.TLabel').pack(side='left', padx=6)
        self.older_button = ttk.Button(self.frame, text='↑', width=3, command=self.older)
        self.newer_button = ttk.Button(self.frame, text='↓', width=3, command=self.newer)
        self.list_button = ttk.Button(self.frame, text='≡', width=3, command=self.toggle_list)
        self.close_button = ttk.Button(self.frame, text='✕', width=3, command=self.close)
        for button in (self.older_button, self.newer_button, self.list_button, self.close_button):
            button.pack(side='left', padx=(2, 0))
        self.list_frame = ttk.Frame(parent)
        self.listing = tk.Listbox(self.list_frame, height=10, exportselection=False, activestyle='none')
        bar = ttk.Scrollbar(self.list_frame, orient='vertical', command=self.listing.yview)
        self.listing.configure(yscrollcommand=lambda first, last: (bar.set(first, last), self.list_scrolled(last)))
        bar.pack(side='right', fill='y')
        self.listing.pack(side='left', fill='both', expand=True)
        try:
            from .themes import apply_widget
            apply_widget(self.listing)
        except (ImportError, tk.TclError, AttributeError):
            pass
        self.listing.bind('<ButtonRelease-1>', self.list_chosen)
        self.listing.bind('<Return>', self.list_chosen)
        self.listing.bind('<Escape>', lambda _: self.close() or 'break')
        self.query.trace_add('write', lambda *_: self.schedule())
        self.entry.bind('<Return>', lambda _: self.older() or 'break')
        self.entry.bind('<KP_Enter>', lambda _: self.older() or 'break')
        self.entry.bind('<Shift-Return>', lambda _: self.newer() or 'break')
        self.entry.bind('<Shift-KP_Enter>', lambda _: self.newer() or 'break')
        self.entry.bind('<Escape>', lambda _: self.close() or 'break')
        self.frame.bind('<Destroy>', self.destroyed, add='+')
        self.update()

    # -- state -------------------------------------------------------------------------------
    def exists(self):
        try:
            return bool(self.frame.winfo_exists())
        except tk.TclError:
            return False

    def visible(self):
        try:
            return self.exists() and bool(self.frame.winfo_manager())
        except tk.TclError:
            return False

    def scope(self):
        app = self.app
        return (getattr(app, 'ui_account', None), getattr(app, 'active', None),
                getattr(getattr(app, 'service', None), 'backend', None))

    def valid(self):
        """The bar still searches the chat on screen, in the same account."""
        return (self.exists() and self.session is not None and self.session.scope == self.scope()
                and not getattr(self.app, 'closed', False) and not getattr(self.app, 'closing', False))

    # -- opening and closing -----------------------------------------------------------------
    def open(self):
        if self.session is not None and self.session.scope != self.scope():
            self.close(focus=False)
        if not self.visible():
            try:
                self.frame.pack(fill='x', after=self.header, pady=(0, 4))
            except tk.TclError:
                self.frame.pack(fill='x', pady=(0, 4))
        if self.session is None:
            self.session = SearchSession(self.scope())
            if normalized(self.query.get()):
                self.run()
        self.entry.focus_set()
        self.entry.select_range(0, 'end')
        self.entry.icursor('end')
        self.update()

    def close(self, focus=True):
        self.cancel()
        self.session = None
        self.hide_list()
        if self.exists():
            self.frame.pack_forget()
        if focus:
            editor = getattr(self.app, 'editor', None)
            try:
                if editor is not None and editor.winfo_exists():
                    editor.focus_set()
            except tk.TclError:
                pass

    def destroyed(self, event):
        if event.widget is self.frame:
            self.cancel()
            self.session = None

    def cancel(self):
        if self._timer is not None:
            try:
                self.frame.after_cancel(self._timer)
            except tk.TclError:
                pass
            self._timer = None
        if self._request is not None:
            self._request.cancel()
            self._request = None

    # -- searching ---------------------------------------------------------------------------
    def schedule(self):
        """Live results: search once typing pauses."""
        if self.session is None or not self.exists():
            return
        # Invalidate the previous query now, not after the typing pause.
        # A queued worker reply or Return must never jump in the old results.
        self.cancel()
        self.session.reset('')
        self.fill_list()
        self.update()
        self._timer = self.frame.after(DEBOUNCE_MS, self.run)

    def run(self):
        # Also used directly by Return and when reopening a populated bar.
        self.cancel()
        if not self.valid():
            if self.session is not None:
                self.close(focus=False)
            return
        request = self.session.begin(self.query.get())
        self.fill_list()
        self.update()
        if request is not None:
            self.fetch(*request)

    def fetch(self, ticket, offset):
        session = self.session
        _, peer, backend = session.scope

        def loaded(page):
            if session is not self.session or not self.valid():
                return
            before = session.current()
            if not session.finish(ticket, page if isinstance(page, dict) else {}):
                return
            self._request = None
            if session.current() is not None and session.current() is not before:
                self.jump()
            self.fill_list()
            self.update()

        def failed(error):
            if session is not self.session or not self.valid() or not session.fail(ticket):
                return
            self._request = None
            self.update()
            from .auth import error_message
            try:
                self.app.status.set(tr('Search failed.') + ' ' + error_message(error))
            except (AttributeError, tk.TclError):
                pass
        self._request = self.app.worker.submit(backend.search_chat(peer, session.query, offset, PAGE), loaded, failed)

    def older(self):
        if self._timer is not None:
            self.run()
            return
        if not self.valid():
            return
        step = self.session.older()
        if step == 'moved':
            self.jump()
        elif step == 'load':
            request = self.session.next_page()
            if request is not None:
                self.fetch(*request)
        self.update()

    def newer(self):
        if self._timer is not None:
            self.run()
            return
        if self.valid() and self.session.newer() == 'moved':
            self.jump()
        self.update()

    def jump(self):
        """Show the current match in the chat, loading the history around it, and highlight it."""
        message = self.session.current() if self.session is not None else None
        if message is None:
            return
        _, peer, _ = self.session.scope
        focus = self.focused()
        from .desktop_forums import reveal_in_context
        reveal_in_context(self.app, peer, message.id, getattr(message, 'topic_id', None))
        self.select_row()
        if focus:
            # Jumping may focus the composer: typing goes on in the field.
            self.frame.after(150, lambda: self.entry.focus_set() if self.visible() else None)

    def focused(self):
        try:
            widget = self.frame.focus_get()
        except (tk.TclError, KeyError):
            return False
        return widget in (self.entry, self.listing)

    # -- the counter and the buttons ---------------------------------------------------------
    def update(self):
        session = self.session
        text = ''
        if session is not None and session.query:
            current, total = session.position()
            if session.loading and not session.results:
                text = tr('Loading...')
            elif session.failed and not session.results:
                text = tr('Search failed.')
            elif not total:
                text = tr('No results.')
            else:
                text = tr('{current} of {total}').format(current=current, total=total)
        self.counter.set(text)
        older = session is not None and session.can_older()
        newer = session is not None and session.can_newer()
        for button, enabled in ((self.older_button, older), (self.newer_button, newer),
                                (self.list_button, session is not None and bool(session.results))):
            try:
                button.state(['!disabled'] if enabled else ['disabled'])
            except tk.TclError:
                pass

    # -- the list of matches -----------------------------------------------------------------
    def toggle_list(self):
        if self._list_shown:
            self.hide_list()
        elif self.valid() and self.session.results:
            self._list_shown = True
            self.list_frame.pack(fill='x', after=self.frame, pady=(0, 4))
            self.fill_list()
            self.listing.focus_set()

    def hide_list(self):
        self._list_shown = False
        try:
            if self.list_frame.winfo_exists():
                self.list_frame.pack_forget()
        except tk.TclError:
            pass

    def row(self, message):
        app = self.app
        date = getattr(message, 'date', None)
        when = f'{date:%d.%m.%Y} {message.time}' if date is not None and hasattr(date, 'strftime') else (message.time or '')
        sender = getattr(message, 'sender', '') or ''
        text = ' '.join((getattr(message, 'text', '') or getattr(message, 'filename', '') or '').split())[:160]
        line = f'{when}  {sender}: {text}' if sender else f'{when}  {text}'
        display = getattr(app, 'text_display', None)
        return display(line, True) if display is not None else line

    def fill_list(self):
        if not self._list_shown:
            return
        try:
            self.listing.delete(0, 'end')
            if self.session is None:
                return
            for message in self.session.results:
                self.listing.insert('end', self.row(message))
            self.select_row()
        except tk.TclError:
            pass

    def select_row(self):
        if not self._list_shown or self.session is None:
            return
        try:
            self.listing.selection_clear(0, 'end')
            if self.session.index >= 0:
                self.listing.selection_set(self.session.index)
                self.listing.see(self.session.index)
        except tk.TclError:
            pass

    def list_chosen(self, _event=None):
        if not self.valid():
            return 'break'
        chosen = self.listing.curselection()
        if chosen and self.session.select(chosen[0]):
            # As in Telegram: choosing a match goes back to the chat, at that message.
            self.hide_list()
            self.jump()
            self.entry.focus_set()
            self.update()
        return 'break'

    def list_scrolled(self, last):
        """The end of the list asks for the next (older) page."""
        try:
            near_end = float(last) > .95
        except (TypeError, ValueError):
            return
        if near_end and self._list_shown and self.valid():
            request = self.session.next_page()
            if request is not None:
                self.fetch(*request)
                self.update()
