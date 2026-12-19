"""3.5: where a notification reply goes when the process that showed the card is gone.

macOS keeps a card in Notification Center after TeleGraph quits and relaunches the
app to deliver a reply typed into it. The card itself carries only an opaque random
token. This store maps that token to the account, chat and message, locally:

* a private SQLite file next to the other notification records (0600, folder 0700);
* no text, names or sessions, only the three identifiers and an expiry;
* each token is claimed once, atomically, and stays marked until it expires, so a
  duplicated delivery or a second process neither sends the reply again nor reports it;
* tokens expire after a day and are all forgotten when the app locks.

The reply is then checked again like any other (lock, account, message, permission)
before it reaches Telegram. Without a valid entry the text is shown to copy, never sent.
"""
from collections import OrderedDict
from pathlib import Path
import sqlite3
import threading
import time


TAKEN = 'taken'  # claimed by an earlier delivery: a duplicate sends and shows nothing


class ReplyTargets:
    LIFETIME = 86400
    LIMIT = 500

    def __init__(self, path=None, *, clock=time.time):
        self.path = Path(path) if path else None
        self.clock = clock
        self._lock = threading.RLock()
        self._connection = None
        self._memory = OrderedDict()

    @property
    def persistent(self):
        return self.path is not None

    def _database(self):
        if self.path is None:
            return None
        if self._connection is None:
            try:
                self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
                self._connection = sqlite3.connect(self.path, timeout=1, check_same_thread=False)
                self._connection.execute('PRAGMA journal_mode=DELETE')
                self._connection.execute('CREATE TABLE IF NOT EXISTS reply_target (token TEXT PRIMARY KEY, '
                                         'account TEXT NOT NULL, peer INTEGER NOT NULL, message INTEGER NOT NULL, '
                                         'expires REAL NOT NULL, taken INTEGER NOT NULL DEFAULT 0)')
                self._connection.commit()
                try:
                    self.path.chmod(0o600)
                except OSError:
                    pass
            except (OSError, sqlite3.Error):
                self._degrade()
        return self._connection

    def _degrade(self):
        # An unwritable store only loses replies after a restart; they are then shown to copy.
        if self._connection is not None:
            try:
                self._connection.close()
            except sqlite3.Error:
                pass
        self._connection, self.path = None, None

    def put(self, token, account, peer, message_id):
        row = (str(token), str(account), int(peer), int(message_id), self.clock() + self.LIFETIME)
        with self._lock:
            self._memory[row[0]] = row[1:]
            while len(self._memory) > self.LIMIT:
                self._memory.popitem(last=False)
            db = self._database()
            if db is None:
                return
            try:
                with db:
                    db.execute('INSERT OR REPLACE INTO reply_target VALUES (?, ?, ?, ?, ?, 0)', row)
                    db.execute('DELETE FROM reply_target WHERE expires <= ?', (self.clock(),))
                    db.execute('DELETE FROM reply_target WHERE token IN (SELECT token FROM reply_target '
                               'ORDER BY expires DESC LIMIT -1 OFFSET ?)', (self.LIMIT,))
                # Other processes can now claim this token. A stale memory copy
                # must never authorize a second send if the database goes away.
                self._memory.pop(token, None)
            except sqlite3.Error:
                self._degrade()

    def _read(self, token, claim):
        """(account, peer, message) while pending; TAKEN once claimed; None if unknown or expired."""
        now, token = self.clock(), str(token)
        with self._lock:
            db = self._database()
            if db is not None:
                try:
                    with db:
                        row = db.execute('SELECT account, peer, message, expires, taken FROM reply_target '
                                         'WHERE token=?', (token,)).fetchone()
                        if row is None or row[3] <= now:
                            return None
                        if row[4]:
                            return TAKEN
                        # The update is the claim: only one caller, in any process, sees rowcount 1.
                        if claim and db.execute('UPDATE reply_target SET taken=1 WHERE token=? AND taken=0',
                                                (token,)).rowcount != 1:
                            return TAKEN
                    if claim:
                        self._memory.pop(token, None)
                    return row[0], int(row[1]), int(row[2])
                except sqlite3.Error as error:
                    code = (getattr(error, 'sqlite_errorcode', None) or 0) & 0xff
                    if code in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED):
                        return None
                    self._degrade()
            row = self._memory.get(token)
            if row is None or row[3] <= now:
                return None
            if len(row) > 4:
                return TAKEN
            if claim:
                self._memory[token] = (*row, True)
            return row[0], row[1], row[2]

    def peek(self, token):
        return self._read(token, False) if token else None

    def take(self, token):
        """Claim a pending target once. Anything else (TAKEN, None) means: do not send."""
        target = self._read(token, True) if token else None
        return target if isinstance(target, tuple) else None

    def clear(self):
        with self._lock:
            self._memory.clear()
            db = self._database()
            if db is None:
                return
            try:
                with db:
                    db.execute('DELETE FROM reply_target')
            except sqlite3.Error:
                self._degrade()
