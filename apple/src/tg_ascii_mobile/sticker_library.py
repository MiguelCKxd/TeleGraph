"""Sticker catalogues. Telegram identifiers stay strings across the JSON boundary."""
import asyncio
import re
import tempfile
from pathlib import Path

from telethon import functions, types
from tg_ascii.sticker_search import cached, invalidate, emoji_query

messages = functions.messages
PAGE = 40


def _cover_documents(entry):
    items = getattr(entry, 'covers', None) or getattr(entry, 'documents', None)
    if items:
        return list(items)[:5]
    cover = getattr(entry, 'cover', None)
    return [cover] if isinstance(cover, types.Document) else []


def _still(data):
    return data and (data.startswith((b'\xff\xd8', b'\x89PNG\r\n\x1a\n')) or
                     (data[:4] == b'RIFF' and data[8:12] == b'WEBP'))


class StickerLibrary:
    async def sticker_cover(self, token):
        """One small static image per pack revision. Never trust a client-supplied path."""
        match = re.fullmatch(r'pack_(-?[0-9]{1,20})_(-?[0-9]{1,12})', token)
        if not match:
            raise ValueError('pack')
        ident, revision = map(int, match.groups())
        pack = self.__dict__.get('pack_store', {}).get(ident)
        if not pack or getattr(pack, 'hash', 0) != revision:
            raise LookupError('pack')
        owner, backend = self.account, self.backend
        folder = self.root / 'mobile-stickers'
        file = folder / (token + '.webp')

        async def fetch():
            limiter = self.__dict__.setdefault('_pack_downloads', asyncio.Semaphore(3))
            async with limiter:
                self.check_backend_context(owner, backend)
                if file.exists():
                    return file
                data = None
                if getattr(pack, 'thumb_version', None) is not None and pack.thumb_dc_id:
                    location = types.InputStickerSetThumb(
                        types.InputStickerSetID(pack.id, pack.access_hash), pack.thumb_version)
                    try:
                        data = await backend.client.download_file(location, file=bytes, dc_id=pack.thumb_dc_id)
                    except (OSError, ValueError):
                        pass
                    except Exception as error:
                        from telethon.errors import BadRequestError
                        if not isinstance(error, BadRequestError):
                            raise
                if not _still(data):
                    self.check_backend_context(owner, backend)
                    # Animated thumbnails and packs without a dedicated cover use a
                    # document's existing still, including the TGS outline fallback.
                    thumb = getattr(pack, 'thumb_document_id', None)
                    picture = None
                    if thumb:
                        try:
                            picture = await self.sticker_file(thumb)
                        except LookupError:
                            pass
                    if not picture:
                        docs = await backend.sticker_documents(pack)
                        self.check_backend_context(owner, backend)
                        if not docs:
                            return None
                        self.remember_documents(docs[:1])
                        picture = await self.sticker_file(docs[0].id)
                    if not picture:
                        return None
                    data = await asyncio.to_thread(picture.read_bytes)
                self.check_backend_context(owner, backend)
                if not _still(data) or len(data) > 2 * 1024 * 1024:
                    return None
                folder.mkdir(parents=True, exist_ok=True, mode=0o700)
                with tempfile.NamedTemporaryFile(dir=folder, delete=False) as handle:
                    temp = Path(handle.name)
                    try:
                        handle.write(data)
                        handle.close()
                        temp.replace(file)
                    finally:
                        temp.unlink(missing_ok=True)
                return file

        if file.is_file():
            return file
        return await cached(backend, ('cover', token), fetch, ttl=0)

    async def api_sticker_library(self, account, section='installed', custom=False, query='', offset=''):
        backend = self.backend
        self.check_backend_context(account, backend)
        custom = bool(custom)
        if section == 'settings':
            revision = self.__dict__.get('_reaction_write', 0)
            overrides = self.prefs.values.get('local_reaction_override') or {}
            if not overrides.get(account) and revision % 2 == 0:
                try:
                    config = await cached(backend, ('reaction_config', revision),
                                          lambda: asyncio.wait_for(backend.client(functions.help.GetConfigRequest()), 8),
                                          ttl=45)
                    reaction = config.reactions_default
                    value = getattr(reaction, 'emoticon', None) or getattr(reaction, 'document_id', None)
                except Exception:
                    value = None
                self.check_backend_context(account, backend)
                if value and revision == self.__dict__.get('_reaction_write', 0) and str(value) != self.default_reaction(account):
                    choices = dict(self.prefs.values.get('mobile_quick_reactions', {}))
                    choices[account] = str(value)
                    self.prefs.save({'mobile_quick_reactions': choices})
                    self.emit('settings', self.settings_snapshot())
            return {'current': self.default_reaction(account)}
        if section == 'installed':
            installed = await backend.sticker_packs(custom)
            self.check_backend_context(account, backend)
            return {'packs': self.pack_json(installed), 'count': len(installed), 'next': None}
        query = str(query or '').strip()[:100]
        cursor = int(offset or 0)
        if section == 'archived':
            request = messages.GetArchivedStickersRequest(cursor, PAGE, emojis=custom)
        elif section == 'featured':
            if query:
                search = messages.SearchEmojiStickerSetsRequest if custom else messages.SearchStickerSetsRequest
                request = search(q=query, hash=0)
            elif custom:
                request = messages.GetFeaturedEmojiStickersRequest(hash=0)
            elif offset:
                request = messages.GetOldFeaturedStickersRequest(max(0, cursor), PAGE, hash=0)
            else:
                request = messages.GetFeaturedStickersRequest(hash=0)
        else:
            raise ValueError('section')
        result = await cached(backend, ('library', section, custom, query, str(offset or '')),
                              lambda: backend.client(request), ttl=45)
        self.check_backend_context(account, backend)
        entries = list(getattr(result, 'sets', ()))
        packs = self.pack_json([item.set for item in entries])
        unread = set(getattr(result, 'unread', ()) or ())
        for row, item in zip(packs, entries):
            row['previews'] = self.remember_documents(_cover_documents(item))
            row['unread'] = item.set.id in unread
        count = int(getattr(result, 'count', len(packs)))
        more = None
        if packs and section == 'archived' and len(packs) >= PAGE and count > len(packs):
            more = packs[-1]['id']
        elif packs and section == 'featured' and not custom and not query:
            # getOldFeaturedStickers offsets refer to the older subset only.
            if not offset and count > len(packs):
                more = '0'
            elif offset and len(packs) >= PAGE and cursor + len(packs) < count:
                more = str(cursor + len(packs))
        return {'packs': packs, 'count': count, 'unread': len(unread), 'next': more}

    async def api_sticker_manage(self, action, account, custom=False, ids=None):
        backend = self.backend
        self.check_backend_context(account, backend)
        custom = bool(custom)
        if not isinstance(ids, (list, type(None))) or len(ids or []) > 1000:
            raise ValueError('packs')
        keys = [int(value) for value in (ids or [])]
        if len(set(keys)) != len(keys) or (not keys) != (action == 'clear_recent'):
            raise ValueError('packs')
        lock = self.__dict__.setdefault('_sticker_changes', asyncio.Lock())
        async with lock:
            self.check_backend_context(account, backend)
            packs = [self.__dict__.get('pack_store', {}).get(key) for key in keys]
            if any(not p or bool(getattr(p, 'emojis', False)) != custom for p in packs):
                raise LookupError('pack')
            references = [types.InputStickerSetID(p.id, p.access_hash) for p in packs]
            if action == 'clear_recent':
                if custom:
                    from tg_ascii.emoji_usage import clear
                    clear(backend)
                    invalidate(backend)
                    return {'ok': True}
                request = messages.ClearRecentStickersRequest()
            elif action == 'reorder':
                invalidate(backend)
                current = await backend.sticker_packs(custom)
                self.check_backend_context(account, backend)
                if set(keys) != {item.id for item in current}:
                    raise ValueError('Sticker packs changed. Refresh and try again.')
                request = messages.ReorderStickerSetsRequest(order=keys, emojis=custom)
            elif action == 'install' and len(keys) == 1:
                request = messages.InstallStickerSetRequest(references[0], archived=False)
            elif action in ('archive', 'uninstall', 'unarchive'):
                request = messages.ToggleStickerSetsRequest(references, **{action: True})
            elif action == 'read' and not custom:
                request = messages.ReadFeaturedStickersRequest(id=keys)
            else:
                raise ValueError('action')
            result = await asyncio.wait_for(backend.client(request), 30)
            invalidate(backend)
            self.check_backend_context(account, backend)
            if result is False:
                raise ValueError('Sticker pack update failed.')
            return {'ok': True, 'archived': isinstance(result, types.messages.StickerSetInstallResultArchive)}

    async def api_sticker_suggestions(self, account, emoji, custom=False, installed=False):
        backend = self.backend
        self.check_backend_context(account, backend)
        if not isinstance(emoji, str) or len(emoji) > 32 or not emoji_query(emoji):
            return []
        async def fetch():
            if custom:
                found = await backend.client(messages.SearchCustomEmojiRequest(emoji, hash=0))
                return await backend.custom_emoji_documents(found.document_id[:32])
            found = await backend.client(messages.GetStickersRequest(emoji, hash=0))
            return list(found.stickers)
        docs = await cached(backend, ('suggestions', emoji, bool(custom)), fetch, ttl=90)
        if installed:
            allowed = {pack.id for pack in await backend.sticker_packs(bool(custom))}
            docs = [doc for doc in docs if any(getattr(getattr(attr, 'stickerset', None), 'id', None)
                                                in allowed for attr in doc.attributes)]
        self.check_backend_context(account, backend)
        return self.remember_documents(docs[:24])
