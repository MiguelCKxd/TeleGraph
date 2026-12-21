"""Visible mentions have separate receipts from chat history and voice playback."""
import time

from .app_dialogs import messagebox, popup_menu
from .app_lock import is_locked
from .desktop_discovery import account_current
from .interface_layout import telegram_caption as caption
from .reaction_navigation import ReactionNavigator
from .read_visibility import visible_message_ids


def eligible_messages(view, visible, target=None, playback=None):
    """Only acknowledge text actually on screen. Playing audio is a separate action."""
    from .mentions import listenable
    visible = set(visible)
    result = []
    for msg in view.messages:
        if (msg.id not in visible or msg.id <= 0 or msg.id == playback or getattr(msg, 'outgoing', False)
                or getattr(msg, 'media_kind', '') in ('voice', 'round') or listenable(msg)):
            continue
        if getattr(msg, 'unseen_mention', False) or target == msg.id:
            result.append(msg.id)
            if len(result) == 100:
                break
    return tuple(result)


def update_count(view, chat, previous, remaining, action, ids):
    topic = getattr(view, 'topic', None)
    if topic is not None:
        topic['mentions'] = remaining
        if chat is not None:
            chat.mentions = max(0, getattr(chat, 'mentions', 0) - previous + remaining)
    elif chat is not None:
        chat.mentions = remaining
    if action != 'next':
        seen = set(ids)
        for msg in view.messages:
            if msg.id in seen and getattr(msg, 'unseen_mention', False):
                msg.unseen_mention = False
    owner = getattr(view, 'app', view)
    for browser in tuple(getattr(owner, '_topic_browsers', ())):
        if (browser.account, browser.peer) != (view.ui_account, view.active) or not browser.valid():
            continue
        from .desktop_forums import topic_label
        for row in browser.rows:
            if topic is not None and row['id'] == view.topic_id:
                row['mentions'] = remaining
            elif topic is None and not remaining:
                row['mentions'] = 0
            else:
                continue
            if browser.tree.exists(str(row['id'])):
                browser.tree.item(str(row['id']), values=(topic_label(row)[1],))


class MentionNavigator(ReactionNavigator):
    symbol = '@'
    playback = None

    def __init__(self, view, parent):
        super().__init__(view, parent)
        parent.bind('<Configure>', self.sync, add='+')
        self.button.bind('<KeyPress-Menu>', self.menu)

    def sync(self, event=None):
        view = self.view
        key = self.context()
        if self.key != key:
            for name in ('timer', 'hold', 'expiry'):
                self.cancel(name)
            self.key, self.count = key, 0
            self.busy = self.target = self.blocked = self.playback = None
        topic = getattr(view, 'topic', None)
        count = (topic.get('mentions', 0) if topic is not None else getattr(self.chat(), 'mentions', 0))
        if (not count or not key[-1] or view.demo or getattr(view, '_preview_only', False)
                or getattr(view, 'thread_id', None) or getattr(view, 'closed', False)):
            self.count = 0
            self.cancel('timer')
            self.cancel('expiry')
            self.target = self.blocked = self.playback = None
            if self.button.winfo_manager():
                self.button.place_forget()
            return
        if self.count != count:
            self.count = count
            self.blocked = None
            self.draw()
        down = getattr(view, 'down_button', None)
        bottom = -18 - down.winfo_reqheight() if down is not None and down.winfo_manager() else -12
        if getattr(getattr(view, 'reaction_nav', None), 'count', 0):
            bottom -= 60
        poll = getattr(view, 'poll_nav', None)
        if poll and poll.count:
            bottom -= 60
        left = -27
        if self.parent.winfo_height() < 60 - bottom:
            left, bottom = -87, -12
            if poll and poll.count and int(poll.button.place_info().get('x', 0)) == left:
                left -= 60
        self.button.place(relx=1, rely=1, x=left, y=bottom, anchor='se')
        self.button.tk.call('raise', self.button._w)
        self.schedule()

    def focused(self):
        return (not getattr(self.view, '_preview_only', False)
                and not is_locked(getattr(self.view, 'app', self.view)) and super().focused())

    def open_first(self):
        """A topic menu can request a jump while its new view is still loading."""
        self.sync()
        if not self.count:
            return
        self.cancel('timer')
        self.cancel('expiry')
        key = self.key
        deadline = time.monotonic() + 15

        def jump():
            self.expiry = None
            if self.key is not key or not self.count or time.monotonic() >= deadline:
                return
            if self.focused():
                self.request('next')
            elif getattr(self.view, 'loading', False) or not self.parent.winfo_viewable():
                self.expiry = self.parent.after(120, jump)
        self.expiry = self.parent.after_idle(jump)

    def menu(self, event=None):
        self.cancel('hold')
        if self.busy or not self.focused():
            return
        key = self.key
        label = caption('Mark all mentions as read', 'Marcar todas las menciones como leídas')

        def confirm():
            if self.key is not key or not self.focused() or self.busy:
                return
            if messagebox.askyesno(caption('Mentions', 'Menciones'), label + '?',
                                   parent=self.parent.winfo_toplevel()) and self.key is key:
                self.request('all')
        popup_menu(self.view.root, [(label, confirm)], anchor=self.button)
        return 'break'

    def check(self):
        self.timer = None
        view = self.view
        if (self.busy or self.hold is not None or not self.focused()
                or time.monotonic() < getattr(view, '_read_hold_until', 0)):
            return
        visible = visible_message_ids(view)
        target = self.target
        if target is not None:
            if target not in visible:
                return
            self.expire()
        ids = eligible_messages(view, visible, target, self.playback)
        if not ids:
            self.blocked = None
        elif ids != self.blocked:
            self.request('seen', ids)

    def expire(self):
        self.cancel('expiry')
        self.target = None

    def revealed(self, ident):
        if self.target == ident:
            self.schedule()

    def played(self, lease):
        """Only the player may acknowledge voice mentions, after output started."""
        from .mentions import listenable
        if not self.key or self.key != self.context() or not self.count or self.busy or self.view.busy:
            return False
        account, peer, _, backend = self.key
        if ((account, peer) != (lease.account, lease.peer) or backend is not lease.backend
                or not lease.active() or is_locked(getattr(self.view, 'app', self.view))
                or not account_current(self.view, account, backend)
                or getattr(getattr(lease.message, 'media', None), 'ttl_seconds', None)):
            return False  # Expiring media use their existing dedicated receipt.
        msg = next((msg for msg in self.view.messages if msg.id == lease.ident), None)
        if not getattr(msg, 'unseen_mention', False) or not listenable(msg):
            return False
        self.request('seen', (lease.ident,), played=True)
        return True

    def request(self, action, ids=(), *, played=False):
        if (self.busy or not (played and action == 'seen' or self.focused()) or action not in ('all', 'next', 'seen')
                or action == 'next' and self.target is not None):
            return
        view = self.view
        if view.busy:
            return
        from .mentions import action as perform
        self.cancel('timer')
        self.expire()
        key, previous = self.key, self.count
        # The server marks the scope. Locally only clear rows present when we asked.
        acknowledged = ({msg.id for msg in view.messages if getattr(msg, 'unseen_mention', False)}
                        if action == 'all' else ids)
        account, peer, topic, backend = key
        ticket = self.busy = object()

        def current():
            return (self.busy is ticket and self.key is key and not is_locked(getattr(view, 'app', view))
                    and (view.active, getattr(view, 'topic_id', None)) == (peer, topic)
                    and not getattr(view, '_preview_only', False) and account_current(view, account, backend))

        def validate():
            if not current():
                raise ValueError('Mention context changed')

        def finish():
            valid = current()
            if self.busy is ticket:
                self.busy = None
            return valid

        def failed(error):
            if finish():
                if action == 'seen':
                    self.blocked = ids
                else:
                    from .auth import error_message
                    view.status.set(error_message(error))

        def loaded(response):
            if not finish():
                return
            chat = self.chat()
            current_topic = getattr(view, 'topic', None)
            current_count = (current_topic.get('mentions', 0) if current_topic is not None
                             else getattr(chat, 'mentions', self.count))
            remaining = response['count']
            if action != 'next':
                # A new row may arrive before the navigator redraws its badge.
                remaining = max(0, remaining + current_count - previous)
            update_count(view, chat, current_count, remaining, action, acknowledged)
            owner = getattr(view, 'app', view)
            if current_count != remaining and owner.ui_account == account and hasattr(owner, 'render_chats'):
                owner.render_chats()
            self.sync()
            if action == 'next' and response.get('id') and remaining and self.focused():
                self.target = response['id']
                self.playback = self.target if response.get('needs_playback') else None
                self.blocked = None
                self.expiry = self.parent.after(35000, self.expire)
                view.jump_message(self.target, peer)
        view.worker.submit(perform(backend, peer, action=action, topic_id=topic, ids=ids,
                                   count=previous, validate=validate), loaded, failed)
