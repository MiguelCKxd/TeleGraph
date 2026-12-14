"""4.3 (punto 21): exceptions in the settings, as in Telegram.

* Notifications: the chats with their own settings by kind (private chats, groups, channels), adding one (its form
  saves it on Telegram's server) and taking one or all of them away (Telegram's defaults again).
* Privacy: every privacy setting of the account with its base rule and its «Always allow» / «Never allow» people,
  saved on Telegram's server; the groups Telegram apps may have added to those lists are kept.
* Automatic media download: photos, videos and files by contacts, other private chats, groups and channels, with
  the largest video and file, for each account. Telegram keeps these in each app, never on its server, and so does
  TeleGraph (in the mobile data folder). New media of the active account is fetched on its own, one at a time."""
import asyncio
import json
import time
from collections import OrderedDict
from pathlib import Path

TIMEOUT = 20
SAVE_TIMEOUT = 30
DOWNLOAD_TIMEOUT = 600
REMEMBERED = 2048
NOTIFY_KINDS = ('private', 'groups', 'channels')
PRIVACY_BASES = ('Everyone', 'Contacts only', 'Nobody')
# Telegram does not let «Find me by phone» be Nobody.
EVERYONE_OR_CONTACTS = {'Find me by phone'}
MEDIA = ('photos', 'videos', 'files')
PEERS = ('contacts', 'private', 'groups', 'channels')
SIZES = tuple(size << 20 for size in (1, 5, 10, 50, 100, 500)) + tuple(size << 30 for size in (1, 2, 4))
# Telegram's own defaults: photos everywhere, videos up to 10 MB and files up to 1 MB in private chats.
DEFAULTS = {
    'enabled': True,
    'photos': {'contacts': True, 'private': True, 'groups': True, 'channels': True},
    'videos': {'contacts': True, 'private': True, 'groups': False, 'channels': False, 'max_size': 10 << 20},
    'files': {'contacts': True, 'private': True, 'groups': False, 'channels': False, 'max_size': 1 << 20},
}


def peer_kind(entity):
    """Notifications' kind of a chat: a person or bot, a channel, or else a group."""
    name = type(entity).__name__
    if name == 'User':
        return 'private'
    if name == 'Channel' and getattr(entity, 'broadcast', False):
        return 'channels'
    return 'groups'


def check_account(core, account):
    if account != core.account or core.locked or core.backend is None:
        raise ValueError('The active account changed.')


# -- notifications ------------------------------------------------------------------------------------------------

async def notify_exceptions(core):
    """Every chat with its own notification settings: its kind and whether it is muted, by name."""
    from telethon import functions, types, utils
    result = await asyncio.wait_for(core.backend.client(functions.account.GetNotifyExceptionsRequest(
        compare_sound=True, compare_stories=True)), TIMEOUT)
    entities = {utils.get_peer_id(entity): entity for entity in (*getattr(result, 'users', ()), *getattr(result, 'chats', ()))}
    items = OrderedDict()
    moment = int(time.time())
    for update in getattr(result, 'updates', ()) or ():
        if not isinstance(update, types.UpdateNotifySettings) or not isinstance(update.peer, types.NotifyPeer):
            continue
        peer = utils.get_peer_id(update.peer.peer)
        if peer in items:
            continue
        entity = entities.get(peer)
        until = getattr(update.notify_settings, 'mute_until', None)
        items[peer] = {'id': peer, 'name': core.text(utils.get_display_name(entity)) if entity is not None else str(peer),
                       'kind': peer_kind(entity) if entity is not None else 'groups',
                       'muted': bool(until and until > moment)}
    return sorted(items.values(), key=lambda item: item['name'].casefold())


async def remove_notify_exception(core, peer, account):
    """Telegram's defaults again for one chat: it is no longer an exception."""
    from telethon import functions, types
    check_account(core, account)
    client = core.backend.client
    input_peer = await asyncio.wait_for(client.get_input_entity(int(peer)), TIMEOUT)
    await asyncio.wait_for(client(functions.account.UpdateNotifySettingsRequest(
        types.InputNotifyPeer(input_peer), types.InputPeerNotifySettings())), TIMEOUT)
    return True


async def clear_notify_exceptions(core, kind, account):
    """Every exception of a kind (or all of them, with no kind) back to Telegram's defaults; how many went."""
    check_account(core, account)
    if kind is not None and kind not in NOTIFY_KINDS:
        raise ValueError('Unknown kind of chat.')
    gone = 0
    for item in await notify_exceptions(core):
        if kind is None or item['kind'] == kind:
            await remove_notify_exception(core, item['id'], account)
            gone += 1
    return gone


# -- privacy --------------------------------------------------------------------------------------------------------

def read_rules(result, text=str):
    """A privacy setting from Telegram: its base rule, the people always and never allowed (by name) and how many
    groups Telegram apps added to each list (kept as they are)."""
    from telethon import utils
    names = {user.id: text(utils.get_display_name(user) or str(user.id)) for user in getattr(result, 'users', ()) or ()}
    base, allow, deny, allow_chats, deny_chats = 'Nobody', [], [], 0, 0
    for rule in getattr(result, 'rules', ()) or ():
        name = type(rule).__name__
        if name == 'PrivacyValueAllowAll':
            base = 'Everyone'
        elif name == 'PrivacyValueAllowContacts' and base != 'Everyone':
            base = 'Contacts only'
        elif name == 'PrivacyValueAllowUsers':
            allow += [{'id': user, 'name': names.get(user, str(user))} for user in getattr(rule, 'users', ()) or ()]
        elif name == 'PrivacyValueDisallowUsers':
            deny += [{'id': user, 'name': names.get(user, str(user))} for user in getattr(rule, 'users', ()) or ()]
        elif name == 'PrivacyValueAllowChatParticipants':
            allow_chats += len(getattr(rule, 'chats', ()) or ())
        elif name == 'PrivacyValueDisallowChatParticipants':
            deny_chats += len(getattr(rule, 'chats', ()) or ())
    return {'base': base, 'allow': allow, 'deny': deny, 'allow_chats': allow_chats, 'deny_chats': deny_chats}


async def privacy_rules(core, account):
    """Every privacy setting of the account; one Telegram does not give is left out."""
    from tg_ascii.messaging_features import PRIVACY_KEYS
    check_account(core, account)
    backend = core.backend
    labels = list(PRIVACY_KEYS)
    answers = await asyncio.gather(*(asyncio.wait_for(backend.privacy(label), TIMEOUT) for label in labels),
                                   return_exceptions=True)
    check_account(core, account)
    items = []
    for label, answer in zip(labels, answers):
        if isinstance(answer, BaseException):
            if isinstance(answer, asyncio.CancelledError):
                raise answer
            continue
        items.append({'key': label, 'everyone_or_contacts': label in EVERYONE_OR_CONTACTS, **read_rules(answer, core.text)})
    return items


def people(values):
    """A list of user ids from the apps: numbers only, each once, in order."""
    result = []
    for value in values or ():
        number = int(value)
        if number not in result:
            result.append(number)
    return result


async def set_privacy_rule(core, key, base, allow, deny, account):
    """Saves a privacy setting: Telegram's «Always allow» only counts when not everyone may, «Never allow» only
    when someone may, as in Telegram's apps. Returns the setting as Telegram keeps it."""
    from tg_ascii.messaging_features import PRIVACY_KEYS
    check_account(core, account)
    if key not in PRIVACY_KEYS or base not in PRIVACY_BASES or (key in EVERYONE_OR_CONTACTS and base == 'Nobody'):
        raise ValueError('Invalid privacy setting')
    allow = [] if base == 'Everyone' else people(allow)
    deny = [] if base == 'Nobody' else people(deny)
    if set(allow) & set(deny):
        raise ValueError('A contact cannot be in both exception lists.')
    backend = core.backend
    snapshot = await asyncio.wait_for(backend.privacy(key), TIMEOUT)
    await asyncio.wait_for(backend.save_privacy(key, base, snapshot, allow=allow, deny=deny), SAVE_TIMEOUT)
    check_account(core, account)
    return {'key': key, 'everyone_or_contacts': key in EVERYONE_OR_CONTACTS,
            **read_rules(await asyncio.wait_for(backend.privacy(key), TIMEOUT), core.text)}


# -- automatic media download ---------------------------------------------------------------------------------------

def clean_settings(raw):
    """Stored settings with Telegram's defaults for what is missing or wrong."""
    raw = raw if isinstance(raw, dict) else {}
    result = {'enabled': raw.get('enabled') if type(raw.get('enabled')) is bool else DEFAULTS['enabled']}
    for media in MEDIA:
        stored = raw.get(media) if isinstance(raw.get(media), dict) else {}
        own = {peer: stored[peer] if type(stored.get(peer)) is bool else DEFAULTS[media][peer] for peer in PEERS}
        if 'max_size' in DEFAULTS[media]:
            size = stored.get('max_size')
            own['max_size'] = size if type(size) is int and size in SIZES else DEFAULTS[media]['max_size']
        result[media] = own
    return result


def media_of(message):
    """photos, videos or files for a message worth fetching, with its size; None for anything else (stickers,
    GIFs, voice and round video messages, music, polls, links…)."""
    media = getattr(message, 'media', None)
    if media is None:
        return None
    name = type(media).__name__
    if name == 'MessageMediaPhoto' and getattr(media, 'photo', None) is not None:
        return 'photos', 0
    document = getattr(media, 'document', None)
    if name != 'MessageMediaDocument' or document is None:
        return None
    attributes = [type(attribute).__name__ for attribute in getattr(document, 'attributes', ()) or ()]
    if {'DocumentAttributeSticker', 'DocumentAttributeAnimated', 'DocumentAttributeAudio'} & set(attributes):
        return None
    size = getattr(document, 'size', 0) or 0
    if 'DocumentAttributeVideo' in attributes:
        video = next(a for a in document.attributes if type(a).__name__ == 'DocumentAttributeVideo')
        return None if getattr(video, 'round_message', False) else ('videos', size)
    return 'files', size


def peer_group(entity):
    """Which column of the settings a chat is: a contact, another private chat, a group or a channel."""
    kind = peer_kind(entity)
    if kind == 'private':
        return 'contacts' if getattr(entity, 'contact', False) else 'private'
    return kind


def wanted(settings, group, media, size):
    if not settings.get('enabled') or media is None:
        return False
    own = settings[media]
    if not own.get(group):
        return False
    limit = own.get('max_size')
    return limit is None or 0 < size <= limit


class AutoDownload:
    def __init__(self, core):
        self.core = core
        self.path = Path(core.root) / 'mobile' / 'auto-download.json'
        self.values = self.read()
        self.seen = OrderedDict()
        self.lock = asyncio.Lock()
        self.tasks = set()

    def read(self):
        try:
            raw = json.loads(self.path.read_text('utf-8'))
        except (OSError, ValueError):
            return {}
        return {key: clean_settings(own) for key, own in raw.items() if isinstance(key, str)} if isinstance(raw, dict) else {}

    def write(self, values):
        """Saves `values` and only then keeps them, so the app never shows settings the disk does not have."""
        temporary = self.path.with_suffix('.tmp')
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            temporary.write_text(json.dumps(values), 'utf-8')
            temporary.replace(self.path)
        except OSError as error:
            temporary.unlink(missing_ok=True)
            raise ValueError('The automatic download settings could not be saved.') from error
        self.values = values

    def settings(self, account):
        return clean_settings(self.values.get(account or ''))

    def set(self, account, media, name, value):
        own = self.settings(account)
        if media is None and name == 'enabled' and type(value) is bool:
            own['enabled'] = value
        elif media in MEDIA and name in PEERS and type(value) is bool:
            own[media][name] = value
        elif media in MEDIA and name == 'max_size' and 'max_size' in own[media] and type(value) is int and value in SIZES:
            own[media]['max_size'] = value
        else:
            raise ValueError('Unknown automatic download setting.')
        self.write({**self.values, account: own})
        return own

    def reset(self, account):
        self.forget(account)
        return self.settings(account)

    def forget(self, account=None):
        if account is None:
            try:
                self.path.unlink(missing_ok=True)
            except OSError as error:
                raise ValueError('The automatic download settings could not be deleted.') from error
            self.values = {}
        elif account in self.values:
            self.write({key: own for key, own in self.values.items() if key != account})

    def consider(self, key, peer, message):
        """A new incoming message of the active account: its media is fetched if the settings want it."""
        if getattr(message, 'out', False) or media_of(message) is None:
            return False
        mark = (key, peer, getattr(message, 'id', None))
        if mark in self.seen:
            return False
        self.seen[mark] = True
        while len(self.seen) > REMEMBERED:
            self.seen.popitem(last=False)
        task = asyncio.get_running_loop().create_task(self.fetch(key, peer, message))
        self.tasks.add(task)
        task.add_done_callback(self.tasks.discard)
        return True

    async def fetch(self, key, peer, message):
        core = self.core
        if key != core.account or core.locked or core.backend is None:
            return False
        found = media_of(message)
        entity = await self.entity(peer)
        if found is None or entity is None or getattr(message, 'ttl_period', None) or getattr(getattr(message, 'media', None), 'ttl_seconds', None):
            return False
        media, size = found
        if not wanted(self.settings(key), peer_group(entity), media, size):
            return False
        async with self.lock:
            if key != core.account or core.locked:
                return False
            try:
                await asyncio.wait_for(core.media_file(peer, message.id, False), DOWNLOAD_TIMEOUT)
            except Exception as exc:  # background work: Telegram's errors (RPCError), the disk's or a timeout
                print('auto-download:', type(exc).__name__, exc, flush=True)
                return False
        return True

    async def entity(self, peer):
        try:
            return await asyncio.wait_for(self.core.backend.client.get_entity(int(peer)), TIMEOUT)
        except Exception as exc:  # background work: Telegram's errors (RPCError), a timeout or an unknown chat
            print('auto-download:', type(exc).__name__, exc, flush=True)
            return None
