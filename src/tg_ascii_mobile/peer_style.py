"""Telegram's public peer palettes and small, account-local reply headers for the native UI."""
import asyncio
import time

from tg_ascii.media_cache import has_expiry


# 5.1: a reply's preview line, as Telegram cuts it.
REPLY_TEXT_LIMIT = 120


def _hex(values):
    return ['#%06x' % (value & 0xFFFFFF) for value in (values or ())[:3] if type(value) is int]


def _option(option, profile):
    """The picker swatches are not necessarily the actual background or reply stripe colours."""
    prefix = 'profile_' if profile else ''
    result = {}
    for mode, source in [('light', option.colors), ('dark', option.dark_colors or option.colors)]:
        background = getattr(source, 'bg_colors', None) if profile else None
        colors = _hex(background or getattr(source, 'colors', None))
        if colors:
            result[prefix + mode] = colors
    return result


async def _fetch(backend, epoch, profile):
    from telethon import functions
    from tg_ascii.sticker_search import cached
    # Share requests with profile_customization.color_options. Hidden choices are still rendered
    # for people who selected one before it was removed from the settings picker.
    request = functions.help.GetPeerProfileColorsRequest if profile else functions.help.GetPeerColorsRequest
    key = ('profile-colors' if profile else 'name-colors', epoch)
    result = await cached(backend, key, lambda: backend.client(request(hash=0)), ttl=3600)
    return {item.color_id: colors for item in result.colors[:256] if (colors := _option(item, profile))}


def _attributes(palette, ident, icon, source=None, prefix=''):
    result = {}
    if type(ident) is int and ident >= 0:
        result[prefix + 'color'] = ident
        result.update(palette.get(ident, {}))
    if type(icon) is int and icon > 0:
        result[prefix + 'icon'] = str(icon)  # 64-bit document IDs must not pass through a JSON double.
    # A collectible carries the colours directly, without a palette ID.
    if getattr(source, 'accent_color', None) is not None:
        for mode, key in [('light', 'colors'), ('dark', 'dark_colors')]:
            colors = getattr(source, key, None) or source.colors
            accent = getattr(source, 'dark_accent_color', None) if mode == 'dark' else None
            if accent is None:
                accent = source.accent_color
            result[prefix + mode] = _hex([accent] + [v for v in colors if v != accent])
    return result


class PeerStyles:
    def __init__(self):
        self.names = {}
        self.profiles = {}
        self.epoch = None
        self.retry_at = 0
        self.palettes = None
        self.jobs = {}
        self.pending = {}
        self.headers = {}
        self.collectibles = {}
        self.replies_retry_at = 0

    def reset(self):
        tasks = [*self.jobs.values()]
        if self.palettes is not None:
            tasks.append(self.palettes)
        for task in tasks:
            task.cancel()
        self.__init__()
        return tasks

    def prepare(self, core):
        """Start one independent read per catalogue. Never hold up opening a conversation."""
        backend = core.backend
        # Web also consumes the public palettes. Reply lookups stay native-only below.
        if core.connection != 'online' or core.locked or not callable(getattr(backend, 'client', None)):
            return
        epoch = getattr(backend, '_config_epoch', 0)
        if self.palettes is not None or (self.epoch == epoch and time.monotonic() < self.retry_at):
            return
        self.palettes = core.loop.create_task(self._load(core, core.account, backend, epoch))

    async def _load(self, core, account, backend, epoch):
        try:
            names, profiles = await asyncio.gather(_fetch(backend, epoch, False), _fetch(backend, epoch, True),
                                                   return_exceptions=True)
            if core.account != account or backend is not core.backend or core.locked:
                return
            self.epoch = epoch
            ok = isinstance(names, dict) and isinstance(profiles, dict)
            self.retry_at = time.monotonic() + (3600 if ok else 60)
            if isinstance(names, dict):
                self.names = names
            if isinstance(profiles, dict):
                self.profiles = profiles
            if self.names or self.profiles:
                core.emit('peer_palettes', {
                    'styles': [dict(color=ident, **colors) for ident, colors in self.names.items()],
                    'profiles': [dict(profile_color=ident, **colors) for ident, colors in self.profiles.items()]})
        finally:
            if self.palettes is asyncio.current_task():
                self.palettes = None

    def entity(self, entity, profile=None):
        data = profile or {}
        name = data.get('color', getattr(entity, 'color', None))
        background = data.get('profile_color', getattr(entity, 'profile_color', None))
        result = _attributes(self.names, getattr(name, 'color', None), getattr(name, 'background_emoji_id', None), name)
        # Message has only the sender ID and icon for a collectible, not its inline palette.
        # A visible dialog/contact can supply that palette, even when writing in a group.
        if 'light' in result and 'color' not in result and 'icon' in result:
            from telethon import utils
            try:
                peer = utils.get_peer_id(entity)
            except (TypeError, ValueError):
                peer = None
            if peer:
                self.collectibles[peer] = result.copy()
                while len(self.collectibles) > 256:
                    self.collectibles.pop(next(iter(self.collectibles)))
        result.update(_attributes(self.profiles, getattr(background, 'color', None),
                                  getattr(background, 'background_emoji_id', None), background, 'profile_'))
        return {'peer_style': result} if result else {}

    def message(self, message):
        result = _attributes(self.names, message.sender_color, message.reply_icon_id)
        if 'color' not in result and 'icon' in result:
            gift = self.collectibles.get(message.sender_id)
            if gift and gift['icon'] == result['icon']:
                result = gift
        return {'peer_style': result} if result else {}

    def _header(self, core, message):
        if not message or message.service or message.protected or has_expiry(message):
            return {}
        result = {'reply_sender': core.text(message.sender)}
        # 5.1: the replied message's words (and what it holds), for a reply whose original is not on screen.
        words = ' '.join((message.raw_text or '').split())[:REPLY_TEXT_LIMIT]
        if words:
            result['reply_text'] = core.text(words)
        if message.media_kind:
            result['reply_kind'] = message.media_kind
        style = self.message(message)
        if style:
            result['reply_style'] = style['peer_style']
        return result

    @staticmethod
    def _visible(core, peer):
        return (peer == core.open_peer or peer in core.window_peers or peer in core.floating_peers
                or any(context and context[:2] == (core.account, peer) for context, _ in core.active_discussions()))

    def rows(self, core, peer, messages):
        """Enrich from this page or the local history first. Only request missing originals in batches."""
        rows = [core.message_json(message) for message in messages]
        attach = getattr(core, 'attach_transcripts', None)
        if attach is not None:  # 4.3: voice messages show the transcription already made of them
            attach(peer, rows)
        replies = [row for row in rows if row and row.get('reply_to')]
        if not replies:
            return rows
        present = {message.id: message for message in messages}
        if any(row['reply_to'] not in present for row in replies):
            for message in core.histories.get(peer, ()):
                present.setdefault(message.id, message)
            for context, originals in core.active_discussions():
                if context and context[:2] == (core.account, peer):
                    present.update(originals)
        missing = set()
        now = time.monotonic()
        for row in replies:
            ident = row['reply_to']
            if ident in present:
                row.update(self._header(core, present[ident]))
                continue
            expires, header = self.headers.get((peer, ident), (0, {}))
            if expires > now:
                row.update(header)
            else:
                missing.add(ident)
        if (missing and now >= self.replies_retry_at and self._visible(core, peer)
                and core.connection == 'online' and not core.locked
                and callable(getattr(core.backend, 'reply_contexts', None)) and core.native_interface_enabled()):
            pending = self.pending.setdefault(peer, set())
            pending.update(sorted(missing, reverse=True)[:max(0, 80 - len(pending))])
            if peer not in self.jobs:
                self.jobs[peer] = core.loop.create_task(self._load_replies(core, core.account, core.backend, peer))
        return rows

    def delete(self, peer, ids):
        for ident in ids:
            self.headers.pop((peer, ident), None)
            if peer in self.pending:
                self.pending[peer].discard(ident)

    async def _load_replies(self, core, account, backend, peer):
        def current():
            return (core.account == account and backend is core.backend and not core.locked
                    and core.connection == 'online' and self._visible(core, peer))
        try:
            pending = self.pending[peer]
            while pending:
                # Coalesce overlapping launches, paging and live replies. Publish after the history.
                await asyncio.sleep(.1)
                if not current() or not pending:
                    return
                ids = pending.copy()
                try:
                    originals = await asyncio.wait_for(backend.reply_contexts(peer, ids), 15)
                except Exception as error:
                    if current():
                        self.replies_retry_at = time.monotonic() + max(30, getattr(error, 'seconds', 0) or 0)
                    return
                if not current():
                    return
                updates = []
                expires = time.monotonic() + 300
                for ident in ids.intersection(pending):
                    header = self._header(core, originals.get(ident))
                    # Retain neither bodies nor media for messages outside the loaded history: only the
                    # header, whose preview line is at most REPLY_TEXT_LIMIT characters.
                    self.headers[peer, ident] = (expires, header)
                    if header:
                        updates.append(dict(id=ident, **header))
                pending.difference_update(ids)
                while len(self.headers) > 512:
                    self.headers.pop(next(iter(self.headers)))
                if updates:
                    core.emit('reply_styles', {'peer': peer, 'replies': updates})
        finally:
            if self.jobs.get(peer) is asyncio.current_task():
                self.jobs.pop(peer, None)
                self.pending.pop(peer, None)
