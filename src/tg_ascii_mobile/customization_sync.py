"""Telegram colour themes for native conversations, scoped to the current account."""
import asyncio
import copy
import re

from tg_ascii.preferences import read_json, write_json
from tg_ascii.sticker_search import cached


def _hex(value):
    return f'#{value & 0xffffff:06x}'


def _base(item):
    return type(item.base_theme).__name__.removeprefix('BaseTheme').lower()


def _views(theme):
    # A Telegram Theme may hold both Night and Tinted, or Day, Classic and
    # Arctic together. Preserve old ids and expose extra bases as distinct
    # choices without discarding the other settings when editing a variant.
    yield str(theme.id), theme
    primary = _variants(theme)
    seen = {_base(item) for item in primary.values()}
    for item in getattr(theme, 'settings', None) or ():
        key = _base(item)
        if key in seen:
            continue
        seen.add(key)
        alias = copy.copy(theme)
        alias._tg_base = key
        yield f'{theme.id}:{key}', alias


def _variants(theme):
    from telethon import types
    found = {}
    for item in (getattr(theme, 'settings', None) or getattr(theme, 'theme_settings', None) or []):
        if getattr(theme, '_tg_base', '') and theme._tg_base != _base(item):
            continue
        dark = isinstance(item.base_theme, (types.BaseThemeNight, types.BaseThemeTinted))
        found.setdefault('dark' if dark else 'light', item)
    return found


def _palette(item, dark):
    from telethon import types
    from .wallpapers import COLOR_FIELDS
    # ThemeSettings specifies outgoing colours. Received messages use the base theme.
    from .incoming_settings import official_color
    tinted = isinstance(item.base_theme, types.BaseThemeTinted)
    incoming = ('#25354a' if tinted else '#182533') if dark else '#ffffff'
    if getattr(item, 'file_incoming', None) is not None:
        incoming = _hex(item.file_incoming)
    default = 0x2b5278 if dark else 0xeffdde
    outbox = item.outbox_accent_color if item.outbox_accent_color is not None else item.accent_color
    settings = getattr(item.wallpaper, 'settings', None)
    return dict(accent=_hex(item.accent_color), outbox=_hex(outbox), incoming=incoming,
                incoming_tinted=tinted, incoming_custom=getattr(item, 'file_incoming', None) is not None,
                incoming_telegram=official_color(_hex(item.accent_color), tinted) if dark else '#ffffff',
                outgoing=[_hex(color) for color in (item.message_colors or [default])],
                colors=[_hex(getattr(settings, key)) for key in COLOR_FIELDS if getattr(settings, key, None) is not None],
                motion=bool(getattr(settings, 'motion', False)), animated=bool(item.message_colors_animated),
                blur=bool(getattr(settings, 'blur', False)),
                photo=str(item.wallpaper.id) if isinstance(item.wallpaper, types.WallPaper)
                and not item.wallpaper.pattern else '',
                rotation=getattr(settings, 'rotation', None) or 0, intensity=getattr(settings, 'intensity', None) or 0,
                pattern=str(item.wallpaper.id) if getattr(item.wallpaper, 'pattern', False) else '')


def _local_stops(settings):
    local = {}
    for key in ('incoming_colors', 'accent_colors'):
        if key not in settings and not (key == 'incoming_colors' and settings.get('incoming')):
            continue
        stops = settings[key] if key in settings else [settings['incoming']]
        if not isinstance(stops, list) or len(stops) > 4 or any(
                not isinstance(c, str) or not re.fullmatch(r'#[0-9a-fA-F]{6}', c) for c in stops):
            raise ValueError('Invalid theme colors')
        local[key] = [c.lower() for c in stops]
    return local


def _describe(theme, overrides=None):
    gift = getattr(theme, 'gift', None)
    emoji = getattr(theme, 'emoticon', None) or ''
    slug = getattr(theme, 'slug', '') or ''
    data = dict(id='gift:' + gift.slug if gift else str(theme.id), emoticon=emoji,
                name=gift.title if gift else ((theme.title or '').strip() or emoji or slug or str(theme.id)))
    data.update(creator=bool(getattr(theme, 'creator', False)),
                link=f'https://t.me/addtheme/{slug}' if re.fullmatch(r'[a-zA-Z0-9_-]+', slug) else '')
    if getattr(theme, '_tg_base', ''):
        data['id'] += ':' + theme._tg_base
    for mode, item in _variants(theme).items():
        palette = data[mode] = _palette(item, mode == 'dark')
        local = (overrides or {}).get(data['id'] + '/' + mode, {})
        if local.get('incoming_colors'):
            palette['incoming_custom'] = True
            palette['incoming_colors'] = local['incoming_colors']
            palette['incoming'] = local['incoming_colors'][0]
        if local.get('accent_colors'):
            # The first stop is shared. Follow Telegram if another device
            # updates it, retaining only this device's additional stops.
            palette['accent_colors'] = [palette['accent'], *local['accent_colors'][1:]]
    return data


def _as_input(item):
    from telethon import types
    wall = item.wallpaper
    settings = None
    if wall:
        settings = wall.settings or types.WallPaperSettings()
        wall = (types.InputWallPaper(wall.id, wall.access_hash) if isinstance(wall, types.WallPaper)
                else types.InputWallPaperNoFile(wall.id))
    return types.InputThemeSettings(item.base_theme, item.accent_color, item.message_colors_animated,
                                   item.outbox_accent_color, item.message_colors, wall, settings)


class ChatThemes:
    def saved_chat_themes(self, account):
        data = read_json(self.wallpaper_dir(account) / 'themes.json', {})
        return data if isinstance(data, dict) else {}

    def _local_colors(self, account):
        raw = read_json(self.wallpaper_dir(account) / 'theme-colors.json', {})
        valid = {}
        if isinstance(raw, dict):
            for key, entry in raw.items():
                if isinstance(entry, dict):
                    try:
                        valid[key] = _local_stops(entry)
                    except ValueError:
                        continue
        return valid

    def _theme_format(self):
        return 'ios' if self.system == 'iOS' else 'android'

    async def _theme_catalogue(self, backend, general, *, refresh=False):
        from telethon import functions, types
        # The shared backend coalesces GetChatThemes and validates set_chat_theme against the same catalogue.
        themes = {str(item.id): item for item in await backend.chat_themes() if _variants(item)}
        library = set()
        if general:
            fmt = self._theme_format()
            saved = await cached(backend, ('mobile-themes', fmt, getattr(backend, '_theme_version', 0)),
                                 lambda: backend.client(functions.account.GetThemesRequest(fmt, 0)),
                                 ttl=0 if refresh else 300)
            for theme in saved.themes:
                if _variants(theme) or isinstance(theme.document, types.Document):
                    key = str(theme.id)
                    themes[key] = theme
                    library.add(key)
            for theme in list(themes.values()):
                for key, view in _views(theme):
                    themes[key] = view
                    if str(theme.id) in library:
                        library.add(key)
        return themes, library

    async def _resolve_theme(self, account, backend, theme):
        """Only fetch a theme document when selected or already installed."""
        if _variants(theme):
            return theme
        from .theme_files import read_palette
        doc = theme.document
        item = await cached(backend, ('mobile-theme-file', doc.id, doc.access_hash),
                            lambda: read_palette(backend.client, doc), ttl=3600)
        self.check_backend_context(account, backend)
        resolved = copy.copy(theme)
        resolved.settings = [item]
        return resolved

    def watch_chat_themes(self, client):
        """Keep installed cloud themes in sync with edits received during an open session."""
        from telethon import events, types
        if getattr(client, '_tg_chat_theme_events', False) is True:
            return

        async def changed(update):
            backend = self.backend
            if getattr(backend, 'client', None) is not client or self.locked:
                return
            backend._theme_version = getattr(backend, '_theme_version', 0) + 1
            if not _variants(update.theme) and not isinstance(update.theme.document, types.Document):
                return
            self.loop.create_task(self._receive_account_theme(self.account, backend, update.theme))

        client.add_event_handler(changed, events.Raw(types.UpdateTheme))
        client._tg_chat_theme_events = True

    async def _receive_account_theme(self, account, backend, theme):
        from telethon import errors
        try:
            self.check_backend_context(account, backend)
            await self._refresh_installed(account, backend, dict(_views(theme)))
        except (errors.RPCError, OSError, ValueError, RuntimeError, asyncio.TimeoutError):
            pass  # Retry against the account library when reconnecting.

    async def refresh_account_themes(self):
        """Refresh the *known* installed slots. getThemes is a library, not the current selection."""
        from telethon import errors, TelegramClient
        account, backend = self.account, self.backend
        client = getattr(backend, 'client', None)
        if isinstance(client, TelegramClient):
            self.watch_chat_themes(client)
        if not account or not backend or not self.saved_chat_themes(account).get('all'):
            return
        try:
            catalogue, _ = await self._theme_catalogue(backend, True, refresh=True)
            self.check_backend_context(account, backend)
            await self._refresh_installed(account, backend, catalogue)
        except (errors.RPCError, OSError, ValueError, RuntimeError, asyncio.TimeoutError):
            pass  # The device retains its last working settings when offline.

    async def _refresh_installed(self, account, backend, catalogue):
        from telethon import errors
        before = self.saved_chat_themes(account).get('all', {})
        updated = before.copy()
        for mode, slot in before.items():
            theme = catalogue.get(slot.get('id'))
            if theme:
                try:
                    theme = await self._resolve_theme(account, backend, theme)
                    catalogue[slot['id']] = theme
                    if mode in _variants(theme):
                        updated[mode] = await self._draw_theme(account, backend, theme, mode)
                except (errors.RPCError, OSError, ValueError, asyncio.TimeoutError):
                    # Keep the working palette. A bad document must not hide the rest of the library.
                    self.check_backend_context(account, backend)
        self.check_backend_context(account, backend)
        if updated == before or (account, 'all') in getattr(self, '_writing_wallpapers', ()):
            return
        themes = self.saved_chat_themes(account)
        if themes.get('all') == before:
            themes['all'] = updated
            write_json(self.wallpaper_dir(account) / 'themes.json', themes)
            self.emit('appearance', self.appearance())

    async def api_chat_themes(self, account, target='all', theme_id=None):
        """List Telegram colour themes. Only shared emoji themes can be applied to a conversation."""
        self.check_active_account(account)
        from tg_ascii.peer_tools import is_secret_peer
        backend = self.backend
        if target != 'all' and is_secret_peer(int(target)):
            return []
        general = target == 'all'
        catalogue, library = await self._theme_catalogue(backend, general, refresh=theme_id is None)
        self.check_backend_context(account, backend)
        if theme_id is not None:
            key = str(theme_id)
            if key not in library:
                raise ValueError('This theme is no longer available.')
            catalogue = {key: await self._resolve_theme(account, backend, catalogue[key])}
        elif general:
            await self._refresh_installed(account, backend, catalogue)
        overrides = self._local_colors(account)
        return [dict(_describe(theme, overrides), saved=key in library, document=not _variants(theme))
                for key, theme in catalogue.items()]

    async def _draw_theme(self, account, backend, theme, slot=None, colors=None):
        data = _describe(theme, self._local_colors(account) if colors is None else colors)
        for mode, item in _variants(theme).items():
            if slot and mode != slot:
                continue
            if item.wallpaper:
                data[mode].update(await self._remote_background(account, backend, item.wallpaper))
                self.check_backend_context(account, backend)
        if slot:
            return dict(data[slot], **{k: data[k] for k in ('id', 'name', 'emoticon', 'creator', 'link')})
        return data

    async def api_save_chat_theme(self, account, theme_id, name, dark, settings):
        """Create or edit a cloud theme and install the edited day/night variant."""
        if not isinstance(name, str) or not name.strip() or len(name.strip()) > 128:
            raise ValueError('Invalid theme name')
        if not isinstance(settings, dict) or not isinstance(dark, bool):
            raise ValueError('Invalid theme settings')
        return await self._set_theme(account, 'all', theme_id, dark, (name.strip(), settings))

    def _theme_wallpaper(self, settings, original):
        from telethon import types
        from .wallpapers import wallpaper_options
        if original and settings.get('keep_background') is True:
            # Photos and existing patterns need not be in the current gallery.
            previous = _as_input(original)
            return previous.wallpaper, previous.wallpaper_settings
        photo, pattern = settings.get('photo'), settings.get('pattern')
        if photo and pattern:
            raise ValueError('Choose a single background')
        previous = getattr(original, 'wallpaper', None)
        options = {} if photo else dict(colors=settings.get('colors'), rotation=settings.get('rotation', 0))
        if 'motion' in settings:
            options['motion'] = settings['motion']
        key = photo or pattern
        if key:
            owner, catalog = getattr(self, '_wallpaper_catalog', (None, {}))
            if previous and str(previous.id) == str(key):
                record = previous
            elif owner is self.backend:
                record = catalog.get(str(key))
                if record is None:
                    # Multiple gallery looks can refer to the same file.
                    record = next((w for w in catalog.values() if str(w.id) == str(key)), None)
            else:
                record = None
            if not isinstance(record, types.WallPaper) or bool(record.pattern) != bool(pattern):
                raise ValueError('Reopen the wallpaper gallery')
            wall = types.InputWallPaper(record.id, record.access_hash)
            if photo:
                options['intensity'] = max(0, min(100, int(settings.get('intensity', 0))))
                options['blur'] = bool(settings.get('blur'))
            else:
                options['intensity'] = settings.get('intensity', 50)
        else:
            wall = types.InputWallPaperNoFile(0)
        return wall, wallpaper_options(options, previous.settings if previous and previous.id == wall.id else None)

    async def _save_theme(self, account, backend, theme, mode, name, settings):
        from telethon import functions, types
        duplicate = bool(settings.get('source_id'))
        if theme and not duplicate and not theme.creator:
            raise ValueError('Only the creator can edit a theme')

        def color(value):
            if not isinstance(value, str) or not re.fullmatch(r'#[0-9A-Fa-f]{6}', value):
                raise ValueError('Invalid theme color')
            return int(value[1:], 16)

        outgoing = settings.get('outgoing')
        if not isinstance(outgoing, list) or not 1 <= len(outgoing) <= 4:
            raise ValueError('Invalid message colors')
        original = _variants(theme).get(mode)
        wall, options = self._theme_wallpaper(settings, original)
        base = original.base_theme if original else (types.BaseThemeNight() if mode == 'dark' else types.BaseThemeDay())
        edited = types.InputThemeSettings(base, color(settings.get('accent')),
            message_colors_animated=bool(settings.get('animated')) and len(outgoing) > 1,
            outbox_accent_color=color(settings.get('outbox', settings.get('accent'))),
            message_colors=[color(entry) for entry in outgoing], wallpaper=wall, wallpaper_settings=options)
        if original:
            # Preserve optional colours and original ARGB values on a rename or a wallpaper edit.
            before = _palette(original, mode == 'dark')
            if _hex(edited.accent_color) == before['accent']:
                edited.accent_color = original.accent_color
            if _hex(edited.outbox_accent_color) == before['outbox']:
                edited.outbox_accent_color = original.outbox_accent_color
            if [_hex(c) for c in edited.message_colors] == before['outgoing']:
                edited.message_colors = original.message_colors

        # updateTheme replaces the entire vector. Copies need the other base variants too.
        other = [_as_input(item) for item in (theme.settings if theme else [])
                 if type(item.base_theme) is not type(base)]
        # Keep the original precedence of alternative day/night bases.
        vector = [edited, *other]
        if theme and getattr(theme, '_tg_base', '') and original:
            vector = [edited if type(item.base_theme) is type(base) else _as_input(item)
                      for item in theme.settings]
        if theme and not duplicate:
            request = functions.account.UpdateThemeRequest(self._theme_format(),
                        types.InputTheme(theme.id, theme.access_hash), title=name, settings=vector)
        else:
            # Empty slug asks Telegram to generate a unique shareable link.
            request = functions.account.CreateThemeRequest('', name, settings=vector)

        # The create, library and install calls are separate RPCs. Retrying an interrupted
        # save on this account must not create another copy.
        signature = bytes(request)
        last, saved = getattr(backend, '_pending_saved_theme', (None, None))
        if last != signature:
            saved = await backend.client(request)
            backend._theme_version = getattr(backend, '_theme_version', 0) + 1
            if getattr(theme, '_tg_base', ''):
                saved = dict(_views(saved)).get(f'{saved.id}:{theme._tg_base}', saved)
            if mode not in _variants(saved):
                raise ValueError('Telegram did not return this theme variant.')
            backend._pending_saved_theme = signature, saved
        self.check_backend_context(account, backend)
        added = await backend.client(functions.account.SaveThemeRequest(
            types.InputTheme(saved.id, saved.access_hash), unsave=False))
        self.check_backend_context(account, backend)
        if not added:
            # createTheme / updateTheme has already returned a valid Theme.
            # A false acknowledgement does not tell us whether it is already
            # in the library. Do not retry writes or trust the gallery cache.
            response = await backend.client(functions.account.GetThemesRequest(self._theme_format(), 0))
            self.check_backend_context(account, backend)
            current = next((item for item in getattr(response, 'themes', ()) if item.id == saved.id), None)
            if current is not None and getattr(saved, '_tg_base', ''):
                current = dict(_views(current)).get(f'{saved.id}:{saved._tg_base}')
            version = _variants(current).get(mode)
            expected = _variants(saved)[mode]
            if (version is None or current.title != saved.title
                    or type(version.base_theme) is not type(expected.base_theme)
                    or getattr(version.wallpaper, 'id', None) != getattr(expected.wallpaper, 'id', None)
                    or _palette(version, mode == 'dark') != _palette(expected, mode == 'dark')):
                raise ValueError('Telegram could not save this theme.')
            # The library can return a refreshed access hash. Install that
            # exact record, keeping the pending signature until installation.
            saved = current
            backend._pending_saved_theme = signature, saved
        backend._theme_version = getattr(backend, '_theme_version', 0) + 1
        return saved

    async def api_apply_chat_theme(self, account, target, theme_id, dark=False):
        """Install one day/night variant for the account, or both for a chat. Empty id restores the default."""
        return await self._set_theme(account, target, theme_id, dark)

    async def _set_theme(self, account, target, theme_id, dark, edit=None):
        from telethon import functions, types
        self.check_active_account(account)
        target = 'all' if target == 'all' else str(int(target))
        from tg_ascii.peer_tools import is_secret_peer
        general = target == 'all'
        if not general and is_secret_peer(int(target)):
            raise ValueError('Invalid chat theme target')
        mode = 'dark' if dark else 'light'
        backend = self.backend
        self.check_backend_context(account, backend)
        pending = self.__dict__.setdefault('_writing_wallpapers', set())
        identity = (account, target)
        if identity in pending:
            raise RuntimeError('Wallpaper change in progress')
        pending.add(identity)
        try:
            theme = choice = None
            source_id = edit[1].get('source_id') if edit else ''
            if source_id and theme_id != '':
                raise ValueError('Invalid theme source')
            document = False
            if theme_id != '' or source_id:
                catalogue, library = await self._theme_catalogue(backend, general, refresh=bool(edit))
                self.check_backend_context(account, backend)
                theme = catalogue.get(str(source_id or theme_id))
                if not theme:
                    raise ValueError('This chat theme is no longer available.')
                document = not _variants(theme)
                theme = await self._resolve_theme(account, backend, theme)
                if not edit and general and mode not in _variants(theme):
                    raise ValueError('This chat theme is no longer available.')
            colors = None
            if edit:
                name, settings = edit
                local = _local_stops(settings)
                if local.get('accent_colors'):
                    settings = dict(settings, accent=local['accent_colors'][0])
                theme = await self._save_theme(account, backend, theme, mode, name, settings)
                if local:
                    colors = self._local_colors(account)
                    key = _describe(theme)['id'] + '/' + mode
                    merged = dict(colors.get(key, {}), **local)
                    if any(merged.values()):
                        colors[key] = {k: v for k, v in merged.items() if v}
                    else:
                        colors.pop(key, None)
            if theme:
                choice = await self._draw_theme(account, backend, theme, mode if general else None, colors)
            self.check_backend_context(account, backend)
            if general:
                request = functions.account.InstallThemeRequest(
                    dark=bool(dark), format=self._theme_format(),
                    theme=types.InputTheme(theme.id, theme.access_hash) if theme else None,
                    base_theme=_variants(theme)[mode].base_theme if theme and (edit or not document) else None)
                # Telegram-iOS Themes.swift treats installTheme as a signal
                # after choosing a local slot. BoolFalse is a valid reply,
                # not an RPC failure or an indication to discard the palette.
                # Actual RPC failures still leave the previous slot intact.
                accepted = await backend.client(request)
                if not accepted and theme and not edit:
                    # An existing selection may be from an outdated gallery.
                    # Check availability before replacing a working local slot.
                    # createTheme / updateTheme already returned fresh data.
                    self.check_backend_context(account, backend)
                    query = (functions.account.GetThemesRequest(self._theme_format(), 0)
                             if str(theme_id) in library else functions.account.GetChatThemesRequest(0))
                    response = await backend.client(query)
                    self.check_backend_context(account, backend)
                    fresh = next((t for t in (getattr(response, 'themes', None) or ()) if t.id == theme.id), None)
                    if fresh is None:
                        raise ValueError('This theme is no longer available.')
                    fresh = dict(_views(fresh)).get(str(theme_id))
                    if fresh is None:
                        raise ValueError('This theme variant is no longer available.')
                    fresh = await self._resolve_theme(account, backend, fresh)
                    if mode not in _variants(fresh):
                        raise ValueError('This theme variant is no longer available.')
                    if _describe(fresh) != _describe(theme):
                        choice = await self._draw_theme(account, backend, fresh, mode)
            else:
                await backend.set_chat_theme(int(target), theme.emoticon if theme else '')
            self.check_backend_context(account, backend)
            themes = self.saved_chat_themes(account)
            if general:
                variants = themes.setdefault('all', {})
                if choice:
                    variants[mode] = choice
                    if edit:
                        # Title and share link belong to the theme, not the selected variant.
                        for item in variants.values():
                            if item.get('id', '').split(':')[0] == choice['id'].split(':')[0]:
                                item.update(name=choice['name'], link=choice['link'])
                else:
                    variants.pop(mode, None)
                if not variants:
                    themes.pop('all')
            elif choice:
                themes[target] = choice
            else:
                themes.pop(target, None)
            folder = self.wallpaper_dir(account)
            if colors is not None:
                write_json(folder / 'theme-colors.json', colors)
            write_json(folder / 'themes.json', themes)
            if edit:
                backend._pending_saved_theme = None, None
            self._theme_background(account, target, target in themes, replacing=bool(choice))
            appearance = self.appearance()
            if choice and target in appearance['chats']:
                appearance['chats'].pop(target)
                appearance['chat_sync'].pop(target, None)
                return self.save_appearance(appearance)
            self.emit('appearance', appearance)
            return appearance
        finally:
            pending.discard(identity)

    def _theme_background(self, account, target, active, replacing):
        """Suspend explicit backgrounds while a theme is in use, including a photo's editable original."""
        walls = self.chat_wallpapers(account)
        if replacing and target in walls:
            walls.setdefault('_under_theme', {})[target] = walls.pop(target)
        elif not active and target in walls.get('_under_theme', {}):
            walls.setdefault(target, walls['_under_theme'].pop(target))
            if not walls['_under_theme']:
                walls.pop('_under_theme')
        else:
            return
        write_json(self.wallpaper_dir(account) / 'settings.json', walls)

    async def _receive_theme(self, account, backend, peer, full, before):
        """UserFull carries a ChatTheme, groups carry the emoticon. A missing theme means reset."""
        from telethon import types
        current = getattr(full, 'theme', None)
        emoji = getattr(current, 'emoticon', None) or getattr(full, 'theme_emoticon', None)
        theme = current if isinstance(current, types.ChatThemeUniqueGift) else None
        if emoji:
            theme = next((t for t in await backend.chat_themes() if t.emoticon == emoji), None)
            self.check_backend_context(account, backend)
            if theme is None:
                return  # Keep a known theme when the current catalogue lacks it.
        choice = await self._draw_theme(account, backend, theme) if theme else None
        if before == choice or (account, peer) in getattr(self, '_writing_wallpapers', ()):
            return
        themes = self.saved_chat_themes(account)
        if themes.get(peer) != before:
            return  # A newer selection won while fetching the profile or its pattern.
        if choice:
            themes[peer] = choice
        else:
            themes.pop(peer, None)
        write_json(self.wallpaper_dir(account) / 'themes.json', themes)
        if not choice:
            self._theme_background(account, peer, False, replacing=False)
        self.emit('appearance', self.appearance())

    async def refresh_chat_theme(self, account, peer):
        """An incoming service message invalidates the open conversation immediately."""
        from telethon import errors
        try:
            await asyncio.wait_for(self.api_remote_chat_wallpaper(account, peer, themes=True), 30)
        except (errors.RPCError, OSError, ValueError, RuntimeError, asyncio.TimeoutError):
            pass  # The next open retries, keeping the last usable colours offline.
