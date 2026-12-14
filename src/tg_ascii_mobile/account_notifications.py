"""4.3 (punto 23): each account's own notification settings in this app.

The app-wide switches in Ajustes › Notificaciones stay the master ones; on top of them every account can turn its
notifications, their preview and sound off, and choose «Notify for the open chat» for itself, so with several
accounts one may stay silent or quieter than another. Telegram's own settings (Ajustes › Notificaciones ›
Telegram) were already per account. Kept in the mobile data folder, never in the desktop's preferences."""
import json
from pathlib import Path

# The app settings an account can change for itself, with the value an account has until it chooses.
NAMES = {'notifications': True, 'notify_preview': True, 'notify_sound': True, 'notify_active': False}


class AccountNotifications:
    def __init__(self, root):
        self.path = Path(root) / 'mobile' / 'account-notifications.json'
        self.values = self.read()

    def read(self):
        try:
            raw = json.loads(self.path.read_text('utf-8'))
        except (OSError, ValueError):
            return {}
        if not isinstance(raw, dict):
            return {}
        return {key: {name: value for name, value in own.items() if name in NAMES and type(value) is bool}
                for key, own in raw.items() if isinstance(key, str) and isinstance(own, dict)}

    def write(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix('.tmp')
        temporary.write_text(json.dumps(self.values), 'utf-8')
        temporary.replace(self.path)

    def own(self, account):
        """The account's choices, with the defaults for what it never changed."""
        return {**NAMES, **self.values.get(account or '', {})}

    def effective(self, name, app_values, account):
        """`name` as it applies to `account`: on/off settings need the app-wide switch and the account's; «Notify
        for the open chat» is the account's choice once it made one, the app-wide one before."""
        default = NAMES[name]
        app_wide = app_values.get(name, default)
        own = self.values.get(account or '', {})
        if name == 'notify_active':
            return bool(own.get(name, app_wide))
        return app_wide is not False and own.get(name, True) is not False

    def set(self, account, name, value):
        if name not in NAMES or type(value) is not bool:
            raise ValueError('Unknown notification setting.')
        own = dict(self.values.get(account, {}))
        own[name] = value
        self.values = {**self.values, account: own}
        self.write()

    def forget(self, account):
        if account in self.values:
            self.values = {key: own for key, own in self.values.items() if key != account}
            self.write()

    def clear(self):
        self.values = {}
        try:
            self.path.unlink()
        except FileNotFoundError:
            pass
