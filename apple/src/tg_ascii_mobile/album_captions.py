"""4.3 (point 9): albums as Telegram sends them.

The shared core sends an album with the written text on its first file only. A caption set on another
photo in the photo editor is kept here, by its staged file, and the mobile outbox puts it on that photo in
the same Telegram request (an ordinary chat or a forum topic). Secret chats keep only the first caption."""
import json
import os
from pathlib import Path

from telethon.tl import functions

CAPTIONS_FILE = 'album-captions.json'
CAPTION_LIMIT = 4096  # Telegram's caption length


class AlbumCaptions:
    """Own captions of files waiting to be sent, by staged path; finished files drop out on the next write."""

    def __init__(self, folder):
        self.path = Path(folder) / CAPTIONS_FILE

    def load(self):
        try:
            data = json.loads(self.path.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            return {}
        if not isinstance(data, dict):
            return {}
        return {str(key): value for key, value in data.items() if isinstance(value, str) and value}

    def remember(self, captions):
        """Keep `{staged path: caption}`; captions of files no longer on the phone are dropped."""
        kept = {path: text for path, text in self.load().items() if Path(path).exists()}
        kept.update({str(path): str(text)[:CAPTION_LIMIT] for path, text in captions.items() if text})
        self._write(kept)

    def for_paths(self, paths):
        data = self.load()
        return [data.get(str(path), '') for path in paths]

    def _write(self, data):
        if not data and not self.path.exists():
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        partial = self.path.with_name(self.path.name + '.partial')
        partial.write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
        os.replace(partial, self.path)


def album_delivery(backend, item, captions):
    """The backend to send `item` with: unchanged unless a file after the first has its own caption."""
    if len(item.paths) < 2 or captions is None:
        return backend
    try:
        own = captions.for_paths(item.paths)
    except OSError:
        return backend
    if not any(own[1:]):
        return backend
    return _AlbumDelivery(backend, own)


class _AlbumDelivery:
    """The backend, except that its album sends go through a client that adds each file's own caption.
    Every other attribute (read or written) is the backend's own, so transfers and caches stay shared."""

    def __init__(self, backend, captions):
        object.__setattr__(self, '_backend', backend)
        object.__setattr__(self, 'client', _CaptionClient(backend.client, captions))

    def __getattr__(self, name):
        if name in ('send_batch', 'forum_send'):
            # Run the core's own method with this object as `self`, so it reaches the client below.
            return getattr(type(self._backend), name).__get__(self)
        return getattr(self._backend, name)

    def __setattr__(self, name, value):
        setattr(self._backend, name, value)


class _CaptionClient:
    def __init__(self, client, captions):
        self._client, self._captions = client, captions

    def __getattr__(self, name):
        return getattr(self._client, name)

    def _own(self, index):
        return self._captions[index] if 0 < index < len(self._captions) else ''

    async def send_file(self, entity, file, *args, caption=None, **kwargs):
        if isinstance(caption, list):
            caption = [text or self._own(index) for index, text in enumerate(caption)]
        return await self._client.send_file(entity, file, *args, caption=caption, **kwargs)

    async def __call__(self, request, *args, **kwargs):
        if isinstance(request, functions.messages.SendMultiMediaRequest):
            for index, media in enumerate(request.multi_media):
                if index and not media.message:
                    media.message = self._own(index)
        return await self._client(request, *args, **kwargs)
