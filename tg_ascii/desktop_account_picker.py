"""Existing account selector with the account's own portrait and current status."""
from datetime import datetime, timezone
import time

from .app_dialogs import Choice, popup_menu
from .app_lock import is_locked
from .desktop_list_heading import account_user


def active_status(user):
    status = getattr(user, 'emoji_status', None)
    until = getattr(status, 'until', None)
    if isinstance(until, datetime):
        until = (until if until.tzinfo else until.replace(tzinfo=timezone.utc)).timestamp()
    return getattr(status, 'document_id', None) if not until or until > time.time() else None


async def unicode_status(backend, document):
    from .emoji_usage import standard_emoji
    from .telegram_extras import emoji_attribute
    # Asking for the alternative character needs no stickers or art downloads.
    docs = await backend.custom_emoji_documents([document])
    matching = next((doc for doc in docs if doc.id == document), None)
    alternatives = standard_emoji(getattr(emoji_attribute(matching), 'alt', ''), limit=1)
    return alternatives[0] if alternatives else ''


class AccountItem:
    def __init__(self, label, photo):
        self.label, self.native_menu_image = label, photo

    def native_menu_label(self):
        return self.label

    def build_menu(self, parent, command, enabled=True):
        from tkinter import ttk
        from .desktop_alignment import menu_style
        item = ttk.Button(parent, text=self.label, command=command, image=self.native_menu_image or '',
                          compound='left', style=menu_style(parent, 'TButton'))
        item.photo = self.native_menu_image
        return item


class AccountPicker(Choice):
    """Keep the original combobox, keyboard selection, aliases and order.

    The native combobox list cannot display pictures. Its dropdown uses the
    selected system/app menu with exactly the same choices as the control.
    """
    def __init__(self, parent, app):
        super().__init__(parent, width=22)
        self.app, self.statuses = app, {}
        for sequence in ('<ButtonPress-1>', '<space>', '<Down>', '<Alt-Down>', '<Return>'):
            self.bind(sequence, self.post)

    def prepare_statuses(self):
        app = self.app
        mode = app.preferences.values.get('account_menu_status', 'badge')
        if app.demo or is_locked(app) or app.preferences.values.get('ascii_text') or mode == 'photo':
            self.statuses.clear()
            return
        for key in app.account_keys:
            user, backend = account_user(app, key)
            document = active_status(user)
            if not document or not getattr(backend, 'client', None):
                self.statuses.pop(key, None)
                continue
            if self.statuses.get(key, ())[:2] == (document, mode):
                continue
            self.statuses[key] = (document, mode, None)
            def valid(key=key, document=document, backend=backend):
                if not self.winfo_exists() or is_locked(app) or key not in app.service.entries:
                    return False
                current, source = account_user(app, key)
                return (backend is source and active_status(current) == document and
                        app.preferences.values.get('account_menu_status', 'badge') == mode)
            def painted(value, key=key, document=document, valid=valid):
                if valid():
                    self.statuses[key] = (document, mode, value)
            def failed(_, key=key, valid=valid):
                if valid():
                    self.statuses.pop(key, None)
            if mode == 'unicode':
                app.worker.submit(unicode_status(backend, document), painted, failed)
                continue
            def ready(path, key=key, document=document, valid=valid, painted=painted, failed=failed):
                if not path or not valid():
                    failed(None)
                    return
                app.request_photo(path, (18, 18), painted, owner=self, enabled=False,
                                  tint=app.status_tint(document, key), valid=valid)
            app.emoji_art(document, key, backend, ready, valid=valid)

    def picture(self, key, label):
        from .account_photos import display_path, round_image
        from PIL import Image, ImageTk
        app = self.app
        entry = app.service.entries[key]
        user, _ = account_user(app, key)
        document, mode, badge = self.statuses.get(key, (None, None, None))
        try:
            path = display_path(app.service.root, key, entry.get('label') or label, entry.get('user_id'), app.preview_dir)
            with round_image(path, 26) as photo:
                if mode == 'badge' and badge and active_status(user) == document and not app.preferences.values.get('ascii_text'):
                    with Image.new('RGBA', (48, 26)) as joint, ImageTk.getimage(badge) as icon:
                        joint.alpha_composite(photo)
                        joint.alpha_composite(icon, (29, 4))
                        return ImageTk.PhotoImage(joint, master=self)
                return ImageTk.PhotoImage(photo, master=self)
        except (OSError, ValueError, AttributeError, Image.DecompressionBombError):
            return None

    def post(self, _event=None):
        app = self.app
        if (app.busy or is_locked(app) or self.instate(['disabled'])
                or getattr(app, '_switching_account', False)):
            return 'break'
        app.update_account_picker()
        origin = app.ui_account
        def choose(key):
            if (self.winfo_exists() and not is_locked(app) and origin == app.ui_account
                    and key in app.service.entries and key in app.account_keys and not app.busy):
                self.current(app.account_keys.index(key))
                app.account_selected()
        choices = []
        for key, label in zip(app.account_keys, self.cget('values')):
            document, mode, value = self.statuses.get(key, (None, None, None))
            if mode == 'unicode' and value and active_status(account_user(app, key)[0]) == document:
                alias = app.account_label(key)
                label = alias + ' ' + value + label[len(alias):]
            choices.append((AccountItem(label, self.picture(key, label)), lambda key=key: choose(key)))
        if choices:
            popup_menu(self, choices, anchor=self)
        return 'break'
