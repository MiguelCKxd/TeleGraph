"""Optional data for an open person's card. Dates are Unix seconds from Telegram."""
import asyncio
import time
from datetime import datetime, timezone

from telethon import errors, functions as f, types as t, utils
from . import takeout_slot
from .peer_tools import is_secret_peer


def reciprocal(user):
    if (isinstance(user, t.User) and user.contact and not user.min
            and not (user.is_self or user.deleted or user.bot)):
        return bool(user.mutual_contact)
    return None


def _timestamp(date):
    if isinstance(date, datetime):
        if date.tzinfo is None:
            date = date.replace(tzinfo=timezone.utc)
        date = date.timestamp()
    return int(date) if type(date) in (float, int) and date > 0 else None


async def _first_message(client, user):
    async for msg in client.iter_messages(user, reverse=True):
        if (isinstance(msg, t.Message) and not getattr(msg, 'action', None)
                and isinstance(msg.peer_id, t.PeerUser) and msg.peer_id.user_id == user.id):
            return _timestamp(msg.date)
    return None


async def _phone_dates(client, account):
    if not takeout_slot.claim(client, account):
        return {}
    try:
        # Own only this contacts-only takeout, never resume/finalize an existing export.
        session = await client(f.account.InitTakeoutSessionRequest(contacts=True), flood_sleep_threshold=0)
        def invoke(request):
            return client(f.InvokeWithTakeoutRequest(session.id, request), flood_sleep_threshold=0)
        success = False
        try:
            records = await invoke(f.contacts.GetSavedRequest())
            success = True
        finally:
            await asyncio.wait_for(invoke(f.account.FinishTakeoutSessionRequest(success=success)), 4)
    finally:
        takeout_slot.release(account)
    dates = {}
    for item in records:
        phone = utils.parse_phone(item.phone)
        if phone:
            stamp = _timestamp(item.date)
            # Ambiguous entries cannot establish a single date.
            dates[phone] = stamp if phone not in dates or dates[phone] == stamp else None
    return dates


class _SavedDates:
    def __init__(self):
        self.lock = asyncio.Lock()
        self.account = None
        self.until = 0
        self.dates = {}

    async def lookup(self, client, phone):
        async with self.lock:
            me = await client.get_me(input_peer=True)
            if me is None:
                return None
            if self.account != me.user_id:
                self.account, self.until, self.dates = me.user_id, 0, {}
            if time.monotonic() >= self.until:
                self.dates = {}
                try:
                    self.dates = await _phone_dates(client, self.account)
                except (errors.TakeoutInitDelayError, errors.FloodWaitError) as error:
                    self.until = time.monotonic() + max(1, error.seconds)
                else:
                    self.until = time.monotonic() + 300
            return self.dates.get(phone)


def forget_saved_dates(client):
    client.__dict__.pop('_tg_card_saved_dates', None)


async def _optional(operation):
    try:
        return await asyncio.wait_for(operation, timeout=6)
    except (errors.RPCError, OSError, ValueError, TimeoutError):
        return None


async def contact_facts(client, peer, secret_chats=None, *, user=None):
    """Read each fact independently. A secret conversation uses only its own surviving history."""
    first = None
    secret = is_secret_peer(peer)
    person = peer
    if secret:
        if not secret_chats:
            return {}
        session = secret_chats.session_for_peer(peer)
        person = session.user_id
        first = secret_chats.first_message_date(peer)
    if type(person) is not int or person <= 0:
        return {}
    if user is None:
        user = await _optional(client.get_entity(person))
    if not isinstance(user, t.User):
        return {'first_message_at': first} if secret and first else {}
    if user.id != person or user.bot or user.is_self or user.deleted:
        return {}
    mutual = reciprocal(user)
    phone = utils.parse_phone(user.phone) if mutual is not None else None
    operations = {}
    if phone:
        cache = client.__dict__.get('_tg_card_saved_dates')
        if cache is None:
            cache = client._tg_card_saved_dates = _SavedDates()
        operations['saved_contact_at'] = cache.lookup(client, phone)
    if not secret:
        operations['first_message_at'] = _first_message(client, user)
    values = await asyncio.gather(*(_optional(op) for op in operations.values()))
    return {'mutual_contact': mutual, 'first_message_at': first, **dict(zip(operations, values))}


def display_rows(facts):
    """Compact text rows for desktop, Wear OS and an explicitly shared television card."""
    from .i18n import tr
    rows = []
    mutual = facts.get('mutual_contact')
    if isinstance(mutual, bool):
        rows.append((tr('Contactos'), tr('Has you in their contacts' if mutual else 'Does not have you in their contacts')))
    for key, label in (('saved_contact_at', 'Saved in your contacts'), ('first_message_at', 'First retained message')):
        if facts.get(key):
            rows.append((tr(label), datetime.fromtimestamp(facts[key]).strftime('%d/%m/%Y')))
    return rows
