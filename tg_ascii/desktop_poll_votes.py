"""Poll votes have a separate unread counter. Browsing never consumes it."""
from .i18n import tr
from .reaction_navigation import ReactionNavigator


def update_count(view, chat, previous, remaining, action):
    topic = getattr(view, 'topic', None)
    if topic is not None:
        topic['unread_poll_votes'] = remaining
        if chat is not None:
            chat.unread_poll_votes = max(0, getattr(chat, 'unread_poll_votes', 0) - previous + remaining)
    elif chat is not None:
        chat.unread_poll_votes = remaining
    if action == 'all' and not remaining:
        for message in view.messages:
            if getattr(message, 'unread_poll_votes', False):
                message.unread_poll_votes = False
    owner = getattr(view, 'app', view)
    for browser in tuple(getattr(owner, '_topic_browsers', ())):
        if (browser.account, browser.peer) != (view.ui_account, view.active) or not browser.valid():
            continue
        from .desktop_forums import topic_label
        for row in browser.rows:
            if topic is not None and row['id'] == view.topic_id:
                row['unread_poll_votes'] = remaining
            elif topic is None and not remaining:
                row['unread_poll_votes'] = 0
            else:
                continue
            if browser.tree.exists(str(row['id'])):
                browser.tree.item(str(row['id']), values=(topic_label(row)[1],))


class PollNavigator(ReactionNavigator):
    symbol = '☑'

    def __init__(self, view, parent):
        super().__init__(view, parent)
        parent.bind('<Configure>', self.sync, add='+')

    def menu(self, event=None):
        self.cancel('hold')
        if self.busy or not self.focused():
            return
        from .app_dialogs import popup_menu
        key = self.key
        popup_menu(self.view.root, [(tr('Mark all poll votes as read'),
                                    lambda: self.request('all') if self.key == key else None)], anchor=self.button)
        return 'break'

    def sync(self, event=None):
        key = self.context()
        view = self.view
        if self.key != key:
            self.cancel('hold')
            self.cancel('timer')
            self.cancel('expiry')
            self.key, self.count = key, 0
            self.busy = self.target = None
        topic = getattr(view, 'topic', None)
        count = (topic.get('unread_poll_votes', 0) if topic is not None
                 else getattr(self.chat(), 'unread_poll_votes', 0))
        if (not count or not key[-1] or view.demo or getattr(view, '_preview_only', False)
                or getattr(view, 'thread_id', None) or getattr(view, 'closed', False)):
            self.count = 0
            self.cancel('timer')
            self.cancel('expiry')
            self.target = None
            if self.button.winfo_manager():
                self.button.place_forget()
            return
        if self.count != count:
            self.count = count
            self.draw()
        down = getattr(view, 'down_button', None)
        reactions = getattr(view, 'reaction_nav', None)
        bottom = -18 - down.winfo_reqheight() if down is not None and down.winfo_manager() else -12
        if reactions and reactions.count:
            bottom -= 60
        left = -27
        if self.parent.winfo_height() < 60 - bottom:
            left, bottom = -87, -12
        self.button.place(relx=1, rely=1, x=left, y=bottom, anchor='se')
        self.button.tk.call('raise', self.button._w)

    def request(self, action):
        if self.busy or not self.focused() or action not in ('next', 'all') or self.view.busy:
            return
        self.cancel('timer')
        self.cancel('expiry')
        self.target = None
        from .desktop_discovery import account_current
        from .unread_poll_votes import action as perform
        view, key, previous = self.view, self.key, self.count
        account, peer, topic, backend = key
        ticket = self.busy = object()

        def current():
            return (self.busy is ticket and self.key is key
                    and (view.active, getattr(view, 'topic_id', None)) == (peer, topic)
                    and account_current(view, account, backend))

        def validate():
            if not current():
                raise ValueError('Poll context changed')

        async def run():
            validate()
            return await perform(backend, peer, action=action, topic_id=topic, count=previous, validate=validate)

        def finish():
            valid = current()
            if self.busy is ticket:
                self.busy = None
            return valid

        def failed(error):
            if finish():
                from .auth import error_message
                view.status.set(error_message(error))

        def loaded(response):
            if not finish():
                return
            remaining = response['count']
            update_count(view, self.chat(), previous, remaining, action)
            if previous != remaining:
                owner = getattr(view, 'app', view)
                if owner.ui_account == account and hasattr(owner, 'render_chats'):
                    owner.render_chats()
            self.sync()
            if action == 'next' and response.get('id') and remaining and self.focused():
                # Keep the regular chat jump's account/peer guard while history loads.
                self.target = response['id']
                self.offer = response.get('last') is True
                self.expiry = self.parent.after(35000, self.expire)
                view.jump_message(self.target, peer)

        view.worker.submit(run(), loaded, failed)

    def expire(self):
        # A failed or timed-out jump must never trigger the confirmation.
        self.expiry = self.target = None

    def revealed(self, ident):
        if self.target != ident:
            return
        self.cancel('expiry')
        self.target = None
        if not self.offer:
            return
        key, count = self.key, self.count

        def current():
            return (key == self.key == self.context() and count == self.count and count > 0
                    and not self.busy and not self.view.busy and self.focused())

        def confirm():
            from .app_dialogs import messagebox
            self.timer = None
            if current() and messagebox.askyesno(tr('Polls'), tr('Mark all poll votes as read') + '?',
                                                 parent=self.parent.winfo_toplevel()) and current():
                self.request('all')
        # Let both text and bubble renderers finish scrolling first.
        self.timer = self.parent.after_idle(confirm)
