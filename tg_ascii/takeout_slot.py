"""One Telegram data export at a time for a given account, across client instances."""
from threading import Lock

_active = set()
_lock = Lock()


def claim(client, account):
    with _lock:
        if account in _active or getattr(client.session, 'takeout_id', None):
            return False
        _active.add(account)
        return True


def release(account):
    with _lock:
        _active.discard(account)
