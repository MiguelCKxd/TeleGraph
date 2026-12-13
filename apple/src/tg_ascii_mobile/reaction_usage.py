"""Per-account quick reactions. Keep no chat, message or sender identifiers."""
import asyncio
import json
import os
from pathlib import Path
import tempfile


def _path(backend):
    name = getattr(getattr(getattr(backend, 'client', None), 'session', None), 'filename', None)
    return Path(name).with_suffix('.reactions.json') if isinstance(name, (str, Path)) and name else None


def _counts(backend):
    if not hasattr(backend, '_mobile_reaction_counts'):
        data = {}
        path = _path(backend)
        if path:
            try:
                raw = json.loads(path.read_text('utf-8'))
                if isinstance(raw, dict):
                    data = {k: v for k, v in raw.items() if isinstance(v, int) and v > 0}
            except (OSError, ValueError):
                pass
        backend._mobile_reaction_counts = data
    return backend._mobile_reaction_counts


def record(backend, value):
    """Count additions only. The most recent addition wins ties."""
    counts = _counts(backend)
    counts = {value: counts.get(value, 0) + 1, **{k: n for k, n in counts.items() if k != value}}
    backend._mobile_reaction_counts = dict(sorted(counts.items(), key=lambda pair: -pair[1])[:200])
    path = _path(backend)
    if path:
        temporary = None
        try:
            with tempfile.NamedTemporaryFile('w', dir=path.parent, delete=False) as out:
                temporary = Path(out.name)
                json.dump(backend._mobile_reaction_counts, out)
            os.replace(temporary, path)
        except OSError:
            # Failing to save usage must never cause a successful reaction to be sent twice.
            if temporary:
                try:
                    temporary.unlink(missing_ok=True)
                except OSError:
                    pass


async def suggestions(backend):
    from telethon import functions
    from tg_ascii.sticker_search import cached
    from tg_ascii.messaging_features import reaction_id

    async def get(key, request, ttl):
        try:
            data = await cached(backend, key, lambda: backend.client(request), ttl=ttl)
            return [value for item in data.reactions if (value := reaction_id(item)) is not None]
        except Exception:
            return []

    return await asyncio.gather(
        get(('top-reactions',), functions.messages.GetTopReactionsRequest(limit=50, hash=0), 300),
        get(('recent-reactions', getattr(backend, '_reaction_epoch', 0)),
            functions.messages.GetRecentReactionsRequest(limit=50, hash=0), 60))


def frequent(backend, standard, top, recent, policy=None):
    from tg_ascii.messaging_features import reaction_allowed
    local = [int(k) if k.isascii() and k.isdecimal() else k for k in _counts(backend)]
    values = dict.fromkeys([*local, *top, *recent, *standard])
    return [str(v) for v in values if (isinstance(v, int) or v in standard)
            and (policy is None or reaction_allowed(v, policy))][:7]
