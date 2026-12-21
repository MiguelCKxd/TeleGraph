"""Install a selected account tone for compatible Apple local notifications."""
import asyncio
import base64
import hashlib
import time


def key_for(account, tone):
    return hashlib.sha256(f'{account}:{tone}'.encode()).hexdigest()


def playable(data):
    raw = base64.b64decode(data['base64'], validate=True)
    if raw.startswith(b'OggS'):
        from .opus_mux import _read_ogg, write_caf
        audio = write_caf(*_read_ogg(raw))
        return dict(mime='audio/x-caf', filename='preview.caf', base64=base64.b64encode(audio).decode('ascii'))
    return data


def _bridge(key, operation, data=None):
    from rubicon.objc import ObjCClass
    cls = ObjCClass('TGNotificationTone')
    if operation == 'remove':
        cls.remove_(key)
        return
    if operation == 'install':
        raw = ObjCClass('NSData').alloc().initWithBase64EncodedString_options_(playable(data)['base64'], 0)
        name = cls.install_data_(key, raw)
    else:
        name = cls.filename_(key)
    if name and str(name) == f'tg-{key}.caf':
        return str(name)


async def remove(backend, account, tone):
    key = key_for(account, tone)
    async with backend.__dict__.setdefault('_local_tone_lock', asyncio.Lock()):
        try:
            await asyncio.to_thread(_bridge, key, 'remove')
        except Exception:
            pass


async def prepare(backend, account, tone):
    """Reuse an installed clip; collapse simultaneous misses and throttle decoder failures."""
    if not isinstance(tone, str) or not tone.startswith('ringtone:') or not tone[9:].isdigit():
        return None
    from tg_ascii.account_tools import tone_preview
    key = key_for(account, tone)
    async with backend.__dict__.setdefault('_local_tone_lock', asyncio.Lock()):
        failures = backend.__dict__.setdefault('_tone_failures', {})
        if failures.get(key, 0) > time.monotonic():
            return None
        try:
            name = await asyncio.to_thread(_bridge, key, 'filename')
            if not name:
                data = await tone_preview(backend, tone)
                name = await asyncio.to_thread(_bridge, key, 'install', data)
            if name:
                failures.pop(key, None)
                return name
        except Exception:
            pass  # An invalid custom clip must not silence an otherwise allowed notification.
        if len(failures) >= 128:
            failures.pop(next(iter(failures)))
        failures[key] = time.monotonic() + 300
        return None
