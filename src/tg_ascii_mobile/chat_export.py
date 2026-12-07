"""User-initiated exports. Files remain private until the owner opens a system destination."""
import asyncio
import hashlib
import os
import shutil
import tempfile
import time
import uuid
from pathlib import Path


class MobileChatExports:
    def export_backend(self, account):
        if not account or account != self.account or self.locked or self.stage != 'ready' or self.backend is None:
            raise PermissionError('account')
        return self.backend

    async def api_export_info(self, peer, account):
        from tg_ascii.peer_tools import is_secret_peer
        from telethon.utils import get_display_name, get_peer_id
        backend = self.export_backend(account)
        if type(peer) is not int or not peer or is_secret_peer(peer):
            raise ValueError('unsupported_chat')
        entity = await backend.client.get_entity(peer)
        if self.export_backend(account) is not backend or get_peer_id(entity) != peer:
            raise PermissionError('account')
        if getattr(entity, 'noforwards', False):
            raise PermissionError('protected_chat')
        job = getattr(self, '_chat_exports', {}).get((account, peer))
        if job and job['backend'] is not backend:
            raise PermissionError('account')
        return {'peer': peer, 'account': account, 'name': get_display_name(entity) or str(peer),
                'job': dict(job['view']) if job else None}

    def export_job(self, account, peer, id):
        backend = self.export_backend(account)
        job = getattr(self, '_chat_exports', {}).get((account, peer))
        if not job or job['backend'] is not backend or job['view']['id'] != id:
            raise LookupError('export')
        return job

    def publish_export(self, job):
        view = job['view']
        view['revision'] += 1
        if not job['removed'] and not self.locked and self.account == view['account'] and self.backend is job['backend']:
            self.emit('chat_export', dict(view))

    @staticmethod
    def clean_export(job):
        if not job['sharing'] and job['directory']:
            shutil.rmtree(job['directory'], ignore_errors=True)
            job['directory'] = None

    def invalidate_exports(self, account=None):
        jobs = getattr(self, '_chat_exports', {})
        for key, job in tuple(jobs.items()):
            if account is not None and key[0] != account:
                continue
            jobs.pop(key)
            job['removed'] = True
            task = job['task']
            if task and not task.done():
                task.cancel()
            else:
                self.clean_export(job)

    async def api_export_start(self, peer, account, format='html', include_media=False, max_file_bytes=20*1024*1024):
        from tg_ascii.peer_tools import is_secret_peer
        if (type(peer) is not int or not peer or is_secret_peer(peer) or format not in ('html', 'json', 'both')
                or type(include_media) is not bool or type(max_file_bytes) is not int or not 1 <= max_file_bytes <= 4*1024**3):
            raise ValueError('invalid_export_options')
        backend = self.export_backend(account)
        if not getattr(self, 'native_open', None):
            raise RuntimeError('destination_unavailable')
        # Repeated taps and HTTP retries retain the original job, even if it has just finished.
        jobs = self.__dict__.setdefault('_chat_exports', {})
        key = (account, peer)
        if key in jobs:
            existing = jobs[key]
            if existing['backend'] is not backend:
                raise PermissionError('account')
            return dict(existing['view'])
        from tg_ascii.chat_export import ChatExportError, export_chat
        # The app-private cache may contain an orphan if the previous process was killed.
        # Sweep it on the next explicit export, without a periodic cleanup task.
        if not hasattr(self, '_export_cache'):
            sandbox = hashlib.sha256(os.fsencode(self.root)).hexdigest()[:16]
            self._export_cache = Path(tempfile.gettempdir()) / ('telegraph-chat-exports-' + sandbox)
            shutil.rmtree(self._export_cache, ignore_errors=True)
            self._export_cache.mkdir(mode=0o700, parents=True, exist_ok=True)
        view = {'account': account, 'peer': peer, 'id': uuid.uuid4().hex, 'state': 'working', 'revision': 0, 'phase': 'preparing',
                'messages': 0, 'files': 0, 'bytes': 0, 'skipped': 0, 'error': None, 'retry_after': 0, 'scope': None}
        job = jobs[key] = {'view': view, 'backend': backend, 'task': None, 'directory': None,
                           'sharing': False, 'removed': False, 'last_emit': 0}

        async def run():
            try:
                # The engine writes exclusively to a new private folder, without exposing its name to WebView.
                job['directory'] = Path(tempfile.mkdtemp(dir=self._export_cache))
                def cancelled():
                    return job['removed'] or self.locked or self.stage != 'ready' or self.account != account or self.backend is not backend
                def progress(update):
                    if cancelled():
                        raise asyncio.CancelledError()
                    for k in ('phase', 'messages', 'files', 'bytes', 'skipped', 'scope'):
                        if k in update: view[k] = update[k]
                    now = time.monotonic()
                    if now - job['last_emit'] >= .25:
                        job['last_emit'] = now
                        self.publish_export(job)
                report = await export_chat(backend.client, peer, job['directory'] / 'TeleGraph.zip', format=format,
                                           include_media=include_media, max_file_bytes=max_file_bytes,
                                           progress=progress, cancelled=cancelled)
                if cancelled(): raise asyncio.CancelledError()
                for k in ('messages', 'files', 'bytes', 'skipped', 'scope'): view[k] = report[k]
                view['state'] = 'ready'
            except asyncio.CancelledError:
                view['state'] = 'cancelled'
            except ChatExportError as error:
                label = {
                    'access_denied': 'Este archivo está protegido o la cuenta ya no está disponible.',
                    'account_changed': 'Este archivo está protegido o la cuenta ya no está disponible.',
                    'protected': 'Este archivo está protegido o la cuenta ya no está disponible.',
                    'history_incomplete': 'Reintentar desde el principio',
                    'takeout_delay': 'Reintentar',
                    'flood_wait': 'Reintentar',
                    'io_error': 'Error',
                }.get(error.code, 'No disponible')
                view.update(state='error', error=error.code, error_label=label, retry_after=error.retry_after or 0)
            except Exception:
                view.update(state='error', error='unavailable')
            finally:
                if view['state'] != 'ready' or job['removed']:
                    self.clean_export(job)
                self.publish_export(job)
        job['task'] = asyncio.create_task(run())
        return dict(view)

    async def api_export_status(self, peer, account, id):
        return dict(self.export_job(account, peer, id)['view'])

    async def api_export_cancel(self, peer, account, id):
        job = self.export_job(account, peer, id)
        if job['view']['state'] == 'working':
            job['task'].cancel()
            await asyncio.gather(job['task'], return_exceptions=True)
            # Tasks cancelled before their first turn never enter the coroutine's finally clause.
            if job['view']['state'] == 'working':
                job['view']['state'] = 'cancelled'
                self.publish_export(job)
        return dict(job['view'])

    async def api_export_discard(self, peer, account, id):
        job = self.export_job(account, peer, id)
        if job['view']['state'] == 'working':
            await self.api_export_cancel(peer, account, id)
        if getattr(self, '_chat_exports', {}).get((account, peer)) is job:
            self._chat_exports.pop((account, peer))
        job['removed'] = True
        self.clean_export(job)
        return True

    async def api_export_open(self, peer, account, id, action='share'):
        job = self.export_job(account, peer, id)
        if job['view']['state'] != 'ready' or job['sharing'] or action not in ('share', 'choose', 'save'):
            raise ValueError('destination_unavailable')
        job['sharing'] = True
        def release():
            job['sharing'] = False
            if job['removed']:
                self.clean_export(job)
        hold = False
        try:
            apple = self.system == 'iOS'
            result = await self.open_file_with_system(job['directory'] / 'TeleGraph.zip', 'share' if apple else action,
                                                      release=release if apple else None)
            hold = apple and result['opened']
            return result
        finally:
            if not hold:
                release()
