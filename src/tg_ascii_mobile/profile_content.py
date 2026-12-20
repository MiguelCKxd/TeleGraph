"""Profile music and the first-contact introduction. Telegram documents stay with their session."""
import asyncio
from collections import OrderedDict
from pathlib import Path
import secrets
import time

from telethon import errors, functions, types, utils


def music_info(document):
    attr = next((a for a in getattr(document, 'attributes', ())
                 if isinstance(a, types.DocumentAttributeAudio) and not a.voice), None)
    if attr is None:
        return None
    return dict(id=str(document.id), title=attr.title or '', performer=attr.performer or '',
                duration=max(0, int(attr.duration or 0)))


class ProfileContent:
    def _music(self, account, backend):
        if not account or not backend or self.gallery_backend(account) is not backend:
            raise PermissionError('Music session changed')
        owner, session = getattr(self, '_music_session', (None, None))
        if owner != account or session is not backend:
            self._music_session = account, backend
            self._music_docs = OrderedDict()
            self._music_locks = {}
        return self._music_docs

    def remember_music(self, account, backend, documents):
        cache = self._music(account, backend)
        items = []
        for doc in documents:
            info = music_info(doc)
            if info is not None:
                cache[doc.id] = doc
                cache.move_to_end(doc.id)
                items.append(info)
        while len(cache) > 512:
            cache.popitem(last=False)
        return items

    async def api_profile_music_ids(self, account):
        """IDs in the current user's own playlist, for Add/Remove controls."""
        backend = self.gallery_backend(account)
        result = await asyncio.wait_for(backend.client(functions.account.GetSavedMusicIdsRequest(hash=0)), 15)
        self.check_backend_context(account, backend)
        return [str(i) for i in getattr(result, 'ids', ())]

    async def api_profile_music_search(self, account, query=''):
        """Recent shareable music or matching songs, without downloading audio."""
        from tg_ascii.peer_tools import profile_music_search
        backend = self.gallery_backend(account)
        songs = await asyncio.wait_for(profile_music_search(backend.client, query, self.restriction), 20)
        self.check_backend_context(account, backend)
        return songs

    async def api_profile_music_save(self, account, id, remove=False, peer=None, expected=None):
        """Add a song from a playlist or an accessible audio message, or remove it from this profile."""
        backend = self.gallery_backend(account)
        if type(remove) is not bool:
            raise ValueError('Invalid music action')
        if peer is not None:
            from tg_ascii.peer_tools import profile_music_source
            if remove:
                raise ValueError('Invalid music source')
            doc = await asyncio.wait_for(
                profile_music_source(backend, int(peer), int(id), expected, self.restriction), 15)
        else:
            if expected is not None:
                raise ValueError('Invalid music source')
            doc = self._music(account, backend).get(int(id))
        if music_info(doc) is None:
            raise LookupError('Music unavailable')
        self.check_backend_context(account, backend)
        ok = await asyncio.wait_for(backend.save_profile_music(doc, remove=remove), 30)
        self.check_backend_context(account, backend)
        if not ok:
            raise ValueError('Music unavailable')
        self.forget_details()
        return True

    async def profile_music_file(self, account, ident):
        backend = self.gallery_backend(account)
        cache = self._music(account, backend)
        doc = cache.get(int(ident))
        if doc is None or music_info(doc) is None:
            raise PermissionError('Unknown music')
        ext = {'audio/mpeg': '.mp3', 'audio/mp4': '.m4a', 'audio/x-m4a': '.m4a',
               'audio/ogg': '.ogg', 'audio/flac': '.flac', 'audio/wav': '.wav'}.get(doc.mime_type, '.audio')
        target = self.media_folder() / f'profile-audio-{doc.id}{ext}'
        locks = self._music_locks
        lock = locks.setdefault(doc.id, asyncio.Lock())
        try:
            async with lock:
                self.check_backend_context(account, backend)
                if target.is_file() and target.stat().st_size == doc.size:
                    return target
                saved = await backend.download_media(doc, target)
                self.check_backend_context(account, backend)
                return Path(saved) if saved else None
        finally:
            if not lock.locked() and locks.get(doc.id) is lock:
                locks.pop(doc.id, None)

    async def api_greeting(self, account, peer):
        """Introduction for a confirmed empty private chat. A Business intro takes precedence."""
        backend = self.gallery_backend(account)
        peer = int(peer)
        if peer <= 0 or peer == getattr(backend.client, '_self_id', None):
            return None
        data = await asyncio.wait_for(backend.profile(peer), 15)
        self.check_backend_context(account, backend)
        user = data.get('entity')
        if (not isinstance(user, types.User) or user.id != peer or user.bot or user.is_self or user.deleted
                or user.support or user.scam or data.get('blocked') or self.restriction(user) is not None):
            return None
        intro = data.get('business_intro')
        if not intro and (data.get('send_paid_messages_stars') or getattr(user, 'send_paid_messages_stars', None)):
            return None
        if getattr(user, 'contact_require_premium', False) or data.get('contact_require_premium'):
            premium = await asyncio.wait_for(backend.premium_enabled(), 15)
            self.check_backend_context(account, backend)
            if not premium:
                return None
        result = dict(business=bool(intro), title=self.text(intro.title or '') if intro else '',
                      description=self.text(intro.description or '') if intro else '', sticker=None)
        if intro and intro.sticker:
            stickers = self.remember_documents([intro.sticker])
            result['sticker'] = stickers[0] if stickers else None
            return result
        # A text-only Business intro still uses Telegram's rotating greeting pack.
        try:
            result['sticker'] = await self._random_greeting(account, backend)
        except (OSError, errors.RPCError):
            if not intro:
                raise
            self.check_backend_context(account, backend)
        return result if intro or result['sticker'] else None

    async def _random_greeting(self, account, backend):
        now = time.monotonic()
        known = getattr(backend, '_greeting_pack', None)
        if not known or known[0] <= now:
            result = await asyncio.wait_for(backend.client(functions.messages.GetStickersRequest('👋⭐️', hash=0)), 15)
            self.check_backend_context(account, backend)
            docs = [doc for doc in getattr(result, 'stickers', ()) if isinstance(doc, types.Document)]
            if not docs:
                return None
            backend._greeting_pack = known = now + 1800, docs
        docs = known[1]
        previous = getattr(backend, '_last_greeting_id', None)
        chosen = secrets.choice([d for d in docs if d.id != previous] or docs)
        backend._last_greeting_id = chosen.id
        return self.remember_documents([chosen])[0]

    async def api_business_intro(self, account, title='', description='', sticker=None):
        """Set the introduction for empty chats. An entirely empty selection restores the default."""
        backend = self.gallery_backend(account)
        chosen = None
        if sticker:
            document = self.__dict__.get('sticker_store', {}).get(int(sticker))
            if not any(isinstance(a, types.DocumentAttributeSticker) for a in getattr(document, 'attributes', ())):
                raise LookupError('Sticker unavailable')
            chosen = utils.get_input_document(document)
        title, description = title.strip(), description.strip()
        if len(title) > 32 or len(description) > 70:
            raise ValueError('Introduction too long')
        intro = types.InputBusinessIntro(title, description, sticker=chosen) if title or description or chosen else None
        ok = await asyncio.wait_for(backend.client(functions.account.UpdateBusinessIntroRequest(intro=intro)), 30)
        self.check_backend_context(account, backend)
        if not ok:
            raise ValueError('Introduction unavailable')
        self.forget_details()
        return True
