"""4.3 (punto 22): guardado automático de fotos y vídeos en la galería, como en Telegram.

Los ajustes son los de la cuenta de Telegram (`account.getAutoSaveSettings`), así que se comparten con
las demás apps de la cuenta: privados, grupos y canales por separado (fotos, vídeos y tamaño máximo de
vídeo) y excepciones por chat. Cuando llega una foto o un vídeo a la cuenta activa y su chat lo pide, se
descarga y se guarda en Fotos (iPhone) o en la galería (Android) sin mostrar nada.
"""
import asyncio
import time
from collections import OrderedDict

KINDS = ('users', 'chats', 'broadcasts')
# Telegram's own steps for «Tamaño máximo de vídeo».
VIDEO_SIZES = (1 << 20, 5 << 20, 10 << 20, 50 << 20, 100 << 20, 500 << 20, 1 << 30, 2 << 30, 4 << 30)
DEFAULT_VIDEO_SIZE = 100 << 20
TIMEOUT = 30
DOWNLOAD_TIMEOUT = 600
SAVE_TIMEOUT = 120
REFRESH = 600  # seconds the server's settings are trusted before asking again
REMEMBERED = 2048


def kind_of(chat):
    """Which of Telegram's three groups a chat belongs to."""
    kind = getattr(chat, 'kind', 'user')
    return 'users' if kind in ('user', 'bot') else 'broadcasts' if kind == 'channel' else 'chats'


def settings_json(settings):
    size = int(getattr(settings, 'video_max_size', None) or DEFAULT_VIDEO_SIZE)
    return {'photos': bool(getattr(settings, 'photos', False)), 'videos': bool(getattr(settings, 'videos', False)),
            'video_max_size': size}


def to_settings(values):
    from telethon.tl import types
    size = int(values.get('video_max_size') or DEFAULT_VIDEO_SIZE)
    if size not in VIDEO_SIZES:
        raise ValueError('video_max_size')
    return types.AutoSaveSettings(photos=bool(values.get('photos')) or None, videos=bool(values.get('videos')) or None,
                                  video_max_size=size)


def describe(result):
    """The server's answer as plain data, exceptions with the chat's name."""
    from telethon import utils
    names = {}
    for entity in [*(getattr(result, 'chats', None) or ()), *(getattr(result, 'users', None) or ())]:
        try:
            names[utils.get_peer_id(entity)] = utils.get_display_name(entity) or ''
        except Exception:
            continue
    data = {kind: settings_json(getattr(result, kind + '_settings', None)) for kind in KINDS}
    exceptions = []
    for item in getattr(result, 'exceptions', None) or ():
        try:
            peer = utils.get_peer_id(item.peer)
        except Exception:
            continue
        exceptions.append({'peer': peer, 'name': names.get(peer, ''), **settings_json(item.settings)})
    data['exceptions'] = exceptions
    return data


def media_wanted(settings, message):
    """True for a photo, or a video under the size limit, that `settings` saves; never stickers, GIFs or
    round videos, which Telegram does not save either."""
    kind = getattr(message, 'media_kind', '')
    if kind == 'image':
        return settings['photos']
    if kind != 'video' or not settings['videos']:
        return False
    document = getattr(getattr(message, 'media', None), 'document', None)
    for attribute in getattr(document, 'attributes', None) or ():
        name = type(attribute).__name__
        if name == 'DocumentAttributeAnimated' or name == 'DocumentAttributeVideo' and getattr(attribute, 'round_message', False):
            return False
    size = int(getattr(document, 'size', 0) or getattr(message, 'size', 0) or 0)
    return 0 < size <= settings['video_max_size']


class AutoSave:
    def __init__(self, core):
        self.core = core
        self.cache = {}  # account -> (monotonic time, data)
        self.seen = OrderedDict()
        self.lock = asyncio.Lock()

    async def load(self, account, backend, fresh=False):
        cached = self.cache.get(account)
        if cached is not None and not fresh and time.monotonic() - cached[0] < REFRESH:
            return cached[1]
        from telethon.tl import functions
        result = await asyncio.wait_for(backend.client(functions.account.GetAutoSaveSettingsRequest()), TIMEOUT)
        data = describe(result)
        self.cache[account] = (time.monotonic(), data)
        return data

    def forget(self, account=None):
        if account is None:
            self.cache.clear()
        else:
            self.cache.pop(account, None)

    def settings_for(self, data, peer, chat):
        own = next((item for item in data['exceptions'] if item['peer'] == peer), None)
        return own or data[kind_of(chat)]

    def consider(self, key, peer, message):
        """Called for every new message; starts a save in the background when it applies."""
        if getattr(message, 'outgoing', True) or getattr(message, 'media', None) is None:
            return None
        if getattr(message, 'media_kind', '') not in ('image', 'video'):
            return None
        identity = (key, peer, message.id)
        if identity in self.seen:
            return None
        self.seen[identity] = True
        while len(self.seen) > REMEMBERED:
            self.seen.popitem(last=False)
        task = self.core.loop.create_task(self.save(key, peer, message))
        task.add_done_callback(lambda done: done.cancelled() or done.exception())
        return task

    async def save(self, key, peer, message):
        core = self.core
        if key != core.account or core.locked or core.backend is None or core.native_open is None:
            return False
        if getattr(message, 'media', None) is None:
            return False
        from tg_ascii.media_cache import has_expiry
        from tg_ascii.secret_chats import is_secret_peer
        chat = next((item for item in core.chats if item.id == peer), None)
        if chat is None or is_secret_peer(int(peer)):
            return False
        if (getattr(message, 'protected', False) or has_expiry(message)
                or getattr(getattr(chat, 'entity', None), 'noforwards', False)):
            return False
        backend = core.backend
        try:
            data = await self.load(key, backend)
        except Exception as error:
            print('auto-save settings:', type(error).__name__)
            return False
        if not media_wanted(self.settings_for(data, int(peer), chat), message):
            return False
        async with self.lock:  # One at a time, so a busy group never floods the connection.
            if key != core.account or core.backend is not backend or core.locked:
                return False
            try:
                path = await asyncio.wait_for(core.media_file(int(peer), int(message.id), False), DOWNLOAD_TIMEOUT)
            except Exception as error:
                print('auto-save download:', type(error).__name__)
                return False
            if path is None or key != core.account or core.backend is not backend or core.locked:
                return False
            future = core.loop.create_future()

            def done(ok):
                core.loop.call_soon_threadsafe(lambda: future.done() or future.set_result(bool(ok)))

            core.native_open('save_gallery', str(path), done)
            try:
                return await asyncio.wait_for(future, SAVE_TIMEOUT)
            except asyncio.TimeoutError:
                return False


# ---- the API the settings screen uses ---------------------------------------------------------------
async def settings(core, account=None, fresh=True):
    core.check_active_account(account)
    return await core.auto_save.load(core.account, core.backend, fresh=fresh)


async def set_kind(core, kind, values, account=None):
    """Saves one of the three groups (private chats, groups or channels) on the server."""
    if kind not in KINDS:
        raise ValueError('kind')
    core.check_active_account(account)
    from telethon.tl import functions
    owner, backend = core.account, core.backend
    await asyncio.wait_for(backend.client(functions.account.SaveAutoSaveSettingsRequest(
        settings=to_settings(values), **{kind: True})), TIMEOUT)
    if core.account != owner or core.backend is not backend:
        raise PermissionError('The active account changed.')
    return await core.auto_save.load(owner, backend, fresh=True)


async def set_exception(core, peer, values, account=None):
    """A chat's own settings (Telegram keeps them until «Eliminar todas las excepciones»)."""
    core.check_active_account(account)
    from telethon.tl import functions
    owner, backend = core.account, core.backend
    entity = await asyncio.wait_for(backend.client.get_input_entity(int(peer)), TIMEOUT)
    settings = to_settings(values)
    await asyncio.wait_for(backend.client(functions.account.SaveAutoSaveSettingsRequest(settings=settings, peer=entity)),
                           TIMEOUT)
    if core.account != owner or core.backend is not backend:
        raise PermissionError('The active account changed.')
    return await core.auto_save.load(owner, backend, fresh=True)


async def remove_exception(core, peer, account=None):
    """One chat back to its kind's settings. Telegram only deletes every exception at once, so the others are
    saved again right after, with their own settings."""
    core.check_active_account(account)
    from telethon.tl import functions
    owner, backend = core.account, core.backend
    data = await core.auto_save.load(owner, backend, fresh=True)
    others = [item for item in data.get('exceptions') or () if item['peer'] != int(peer)]
    if len(others) == len(data.get('exceptions') or ()):
        return data
    # Every other chat is found first: if one cannot be, nothing has been deleted yet.
    entities = [await asyncio.wait_for(backend.client.get_input_entity(item['peer']), TIMEOUT) for item in others]
    if core.account != owner or core.backend is not backend:
        raise PermissionError('The active account changed.')
    await asyncio.wait_for(backend.client(functions.account.DeleteAutoSaveExceptionsRequest()), TIMEOUT)
    lost = []
    for item, entity in zip(others, entities):
        # One that Telegram refuses does not stop the others from being saved again.
        try:
            await asyncio.wait_for(backend.client(functions.account.SaveAutoSaveSettingsRequest(
                settings=to_settings(item), peer=entity)), TIMEOUT)
        except Exception as exc:
            print('auto-save:', type(exc).__name__, exc, flush=True)
            lost.append(item.get('name') or str(item['peer']))
    data = await core.auto_save.load(owner, backend, fresh=True)
    if lost:
        raise ValueError('These exceptions could not be saved again: ' + ', '.join(lost))
    return data


async def clear_exceptions(core, account=None):
    core.check_active_account(account)
    from telethon.tl import functions
    owner, backend = core.account, core.backend
    await asyncio.wait_for(backend.client(functions.account.DeleteAutoSaveExceptionsRequest()), TIMEOUT)
    if core.account != owner or core.backend is not backend:
        raise PermissionError('The active account changed.')
    return await core.auto_save.load(owner, backend, fresh=True)
