"""5.1.1: searching inside a chat as the official Telegram app does. No Tk and no I/O here.

Results come newest first, one page at a time. The first result (the newest match) is the current one;
«older» walks up the chat and «newer» back down, asking for the next page when the loaded ones run out.
The counter reads «3 of 12»: the position among all the matches of the chat.
"""

DEBOUNCE_MS = 350
PAGE = 50


def normalized(query):
    return ' '.join(str(query or '').split())[:256]


class SearchSession:
    def __init__(self, scope):
        self.scope = scope  # (account, peer, backend): a session never outlives its chat.
        self.reset('')

    def reset(self, query):
        self.query = normalized(query)
        self.results, self.ids = [], set()
        self.total = 0
        self.index = -1
        self.more = False
        self.ticket = None
        self.pending_move = False
        self.failed = False

    # -- requests --------------------------------------------------------------------------
    def begin(self, query):
        """A new query: returns (ticket, offset) to ask for, or None when there is nothing to search."""
        self.reset(query)
        if not self.query:
            return None
        self.ticket = object()
        return self.ticket, 0

    def next_page(self):
        """The following (older) page of the same query, or None if it is loading or there is none."""
        if not self.query or not self.more or self.ticket is not None:
            return None
        self.ticket = object()
        return self.ticket, self.results[-1].id if self.results else 0

    @property
    def loading(self):
        return self.ticket is not None

    def finish(self, ticket, page):
        """Store a page; False when it belongs to an older query (ignored). The first page selects the newest match."""
        if ticket is not self.ticket:
            return False
        self.ticket, self.failed = None, False
        first = not self.results
        added = 0
        for message in page.get('messages') or ():
            ident = getattr(message, 'id', None)
            if ident is None or ident in self.ids:
                continue
            self.ids.add(ident)
            self.results.append(message)
            added += 1
        self.more = bool(page.get('more')) and added > 0
        total = page.get('total')
        known = len(self.results)
        self.total = max(total, known) if isinstance(total, int) else known
        if first and self.results:
            self.index = 0
        if self.pending_move:
            self.pending_move = False
            if self.index + 1 < len(self.results):
                self.index += 1
        return True

    def fail(self, ticket):
        if ticket is not self.ticket:
            return False
        self.ticket, self.pending_move, self.failed = None, False, True
        return True

    # -- moving ------------------------------------------------------------------------------
    def current(self):
        return self.results[self.index] if 0 <= self.index < len(self.results) else None

    def older(self):
        """Up the chat. Returns 'moved', 'load' (the caller asks for next_page; it moves when it arrives) or None."""
        if self.index + 1 < len(self.results):
            self.index += 1
            return 'moved'
        if self.more:
            self.pending_move = True
            return 'load'
        return None

    def newer(self):
        """Down the chat, towards the newest match. Returns 'moved' or None."""
        if self.index > 0:
            self.index -= 1
            return 'moved'
        return None

    def select(self, index):
        if 0 <= index < len(self.results):
            self.index = index
            return True
        return False

    def can_older(self):
        return self.index + 1 < len(self.results) or self.more

    def can_newer(self):
        return self.index > 0

    def position(self):
        """(current, total) for «current of total»; current is 1 for the newest match, 0 when none."""
        return (self.index + 1 if self.current() is not None else 0), self.total
