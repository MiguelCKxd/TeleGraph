"""Telegram colour themes for native conversations, scoped to the current account."""
import asyncio
import copy
import re

from tg_ascii.preferences import read_json, write_json
from tg_ascii.sticker_search import cached


def _hex(value):
    return f'#{value & 0xffffff:06x}'


def _variants(theme):
    from telethon import types
    found = {}
    for item in (getattr(theme, 'settings', None) or getattr(theme, 'theme_settings', None) or []):
        dark = isinstance(item.base_theme, (types.BaseThemeNight, types.BaseThemeTinted))
        found.setdefault('dark' if dark else 'light', item)
    return found


def _palette(item, dark):
    from telethon import types
    from .wallpapers import COLOR_FIELDS
    # ThemeSettings specifies outgoing colours. Received messages use the base theme.
    tinted = isinstance(item.base_theme, types.BaseThemeTinted)
    incoming = ('#25354a' if tinted else '#182533') if dark else '#ffffff'
    if getattr(item, 'file_incoming', None) is not None:
        incoming = _hex(item.file_incoming)
    default = 0x2b5278 if dark else 0xeffdde
    outbox = item.outbox_accent_color if item.outbox_accent_color is not None else item.accent_color
    settings = getattr(item.wallpaper, 'settings', None)
    return dict(accent=_hex(item.accent_color), outbox=_hex(outbox), incoming=incoming,
                outgoing=[_hex(color) for color in (item.message_colors or [default])],
                colors=[_hex(getattr(settings, key)) for key in COLOR_FIELDS if getattr(settings, key, None) is not None],
                motion=bool(getattr(settings, 'motion', False)), animated=bool(item.message_colors_animated),
                rotation=getattr(settings, 'rotation', None) or 0, intensity=getattr(settings, 'intensity', None) or 0,
                pattern=str(item.wallpaper.id) if getattr(item.wallpaper, 'pattern', False) else '')


def _describe(theme):
    gift = getattr(theme, 'gift', None)
    emoji = getattr(theme, 'emoticon', None) or ''
    slug = getattr(theme, 'slug', '') or ''
    data = dict(id='gift:' + gift.slug if gift else str(theme.id), emoticon=emoji,
                name=gift.title if gift else ((theme.title or '').strip() or emoji or slug or str(theme.id)))
    data.update(creator=bool(getattr(theme, 'creator', False)),
                link=f'https://t.me/addtheme/{slug}' if re.fullmatch(r'[a-zA-Z0-9_-]+', slug) else '')
    for mode, item in _variants(theme).items():
        data[mode] = _palette(item, mode == 'dark')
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
            await self._refresh_installed(account, backend, {str(theme.id): theme})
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
        return [dict(_describe(theme), saved=key in library, document=not _variants(theme))
                for key, theme in catalogue.items()]

    async def _draw_theme(self, account, backend, theme, slot=None):
        data = _describe(theme)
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
        options = dict(colors=settings.get('colors'), rotation=settings.get('rotation', 0))
        pattern = settings.get('pattern')
        previous = getattr(original, 'wallpaper', None)
        if pattern:
            owner, catalog = getattr(self, '_wallpaper_catalog', (None, {}))
            record = catalog.get(str(pattern))
            if record is None:
                # The dark gallery can expose a pattern only with its -dN variant suffix.
                record = next((wall for wall in catalog.values() if str(wall.id) == str(pattern)), None)
            if owner is not self.backend or not getattr(record, 'pattern', False):
                raise ValueError('Reopen the wallpaper gallery')
            wall = types.InputWallPaper(record.id, record.access_hash)
            options['intensity'] = settings.get('intensity', 50)
        else:
            wall = types.InputWallPaperNoFile(0)
        if previous and previous.id == wall.id:
            return wall, wallpaper_options(options, previous.settings)
        return wall, wallpaper_options(options)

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
        if theme and not duplicate:
            request = functions.account.UpdateThemeRequest(self._theme_format(),
                        types.InputTheme(theme.id, theme.access_hash), title=name, settings=[edited, *other])
        else:
            # Empty slug asks Telegram to generate a unique shareable link.
            request = functions.account.CreateThemeRequest('', name, settings=[edited, *other])

        # The create, library and install calls are separate RPCs. Retrying an interrupted
        # save on this account must not create another copy.
        signature = bytes(request)
        last, saved = getattr(backend, '_pending_saved_theme', (None, None))
        if last != signature:
            saved = await backend.client(request)
            backend._theme_version = getattr(backend, '_theme_version', 0) + 1
            if mode not in _variants(saved):
                raise ValueError('Telegram did not return this theme variant.')
            backend._pending_saved_theme = signature, saved
        self.check_backend_context(account, backend)
        added = await backend.client(functions.account.SaveThemeRequest(
            types.InputTheme(saved.id, saved.access_hash), unsave=False))
        self.check_backend_context(account, backend)
        if not added:
            raise ValueError('Telegram could not save this theme.')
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
                catalogue, _ = await self._theme_catalogue(backend, general, refresh=bool(edit))
                self.check_backend_context(account, backend)
                theme = catalogue.get(str(source_id or theme_id))
                if not theme:
                    raise ValueError('This chat theme is no longer available.')
                document = not _variants(theme)
                theme = await self._resolve_theme(account, backend, theme)
                if not edit and general and mode not in _variants(theme):
                    raise ValueError('This chat theme is no longer available.')
            if edit:
                theme = await self._save_theme(account, backend, theme, mode, *edit)
            if theme:
                choice = await self._draw_theme(account, backend, theme, mode if general else None)
            self.check_backend_context(account, backend)
            if general:
                request = functions.account.InstallThemeRequest(
                    dark=bool(dark), format=self._theme_format(),
                    theme=types.InputTheme(theme.id, theme.access_hash) if theme else None,
                    base_theme=_variants(theme)[mode].base_theme if theme and (edit or not document) else None)
                if not await backend.client(request):
                    raise ValueError('Telegram could not install this theme.')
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
                            if item.get('id') == choice['id']:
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
