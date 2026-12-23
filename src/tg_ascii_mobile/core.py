"""Bridge between the shared TG-ASCII core (``tg_ascii``) and the mobile UI.

Everything that talks to Telegram runs on one worker thread with its own
asyncio loop, exactly like the desktop app: the UI thread only hosts the
WebView. The desktop service layer is reused unchanged: ``Accounts`` /
``DesktopService`` (sessions, sign-in, offline start, Recovery),
``pending_actions`` (offline action queue), ``outbox`` (send queue with
exactly-once delivery), ``offline_store`` (local copy) and ``i18n``.
"""
import asyncio
import functools
from collections import OrderedDict
from contextlib import contextmanager, suppress
from functools import partial
from inspect import isawaitable
import json
import math
import os
from pathlib import Path
import secrets
import sys
import tempfile
import threading
import time
import types
from weakref import WeakValueDictionary
from tg_ascii.color_gradients import GRADIENT_KEYS, gradients
from . import color_stops
from tg_ascii.media_cache import has_expiry

from .siri_vocabulary import SiriVocabulary, suspend_vocabulary
from .gallery import ProfileGallery
from .profile_content import ProfileContent
from .forward_origin import ForwardOrigins
from .download_manager import MobileDownloads
from .chat_export import MobileChatExports
from . import native_dialogs
from .stories import MobileStories
from .wallpapers import ChatWallpapers
from .account_edit import AccountEditor
from .folder_editor import FolderEditor
from .qr_card import QrCards
from .native_logos import NAMES, NATIVE_LOGOS

SAVE_DELAY = 3.0
VISUAL_KINDS = ('image', 'sticker', 'video')
MEDIA_FOLDER = 'mobile-media'
MOBILE_CACHE_FOLDERS = (MEDIA_FOLDER, 'mobile-stickers', 'mobile-avatars')
STAGING_FOLDER = 'mobile-outgoing'
STAGING_DAYS = 14
PREVIEW_LIMIT = 160
ACTION_TIMEOUT = 90
# A failed avatar fetch (network, Telegram or local write error, never a
# confirmed absence) is not asked again for this long; FLOOD_WAIT extends it.
AVATAR_ERROR_PAUSE = 60
AVATAR_PAUSE_LIMIT = 256
AVATAR_FLOOD_LIMIT = 86400
avatar_clock = time.monotonic  # Separate name: tests move it without touching asyncio's clock.


def _install_window_shim(core):
    """``outbox`` reports delivered messages through ``interface_windows``,
    a Tk module on the desktop. On mobile the same call reaches the core."""
    shim = types.ModuleType('tg_ascii.interface_windows')

    def publish_local_message(app, account, peer, message):
        core.local_message(account, peer, message)

    shim.publish_local_message = publish_local_message
    sys.modules['tg_ascii.interface_windows'] = shim



def window_layout(windows, account):
    """Keep up to eight floating chats, in stacking order, for the current account."""
    result = []
    for item in windows[:8]:
        if isinstance(item, dict) and isinstance(item.get('peer'), int):
            geometry = {key: int(item[key]) for key in ('x', 'y', 'w', 'h') if isinstance(item.get(key), (int, float))}
            result.append({'account': account, 'peer': item['peer'], 'name': str(item.get('name', ''))[:120],
                           'docked': bool(item.get('docked')), 'minimized': bool(item.get('minimized')), **geometry})
    return result


def history_range(period=None, start=None, end=None, now=None):
    """3.5.1 «Delete by period»: (start, end) seconds from a preset or two numbers
    the web computed from local dates (start None = from the beginning)."""
    from tg_ascii.history_retention import period_range
    now = time.time() if now is None else now
    if period is not None:
        return period_range(str(period), now)
    number = lambda value: type(value) in (int, float) and math.isfinite(value)
    if not number(end) or (start is not None and not number(start)):
        raise ValueError('range')
    if start is not None and start > end:
        start, end = end, start
    return (None if start is None else float(start)), float(end)


class _Timers:
    def __init__(self, loop):
        self.loop = loop

    def after(self, milliseconds, callback):
        return self.loop.call_later(milliseconds / 1000, callback)

    def after_cancel(self, handle):
        handle.cancel()


class _Worker:
    """The subset of the desktop worker that ``Outbox`` uses."""

    def __init__(self, core):
        self.core = core
        self.events = self
        self.tasks = set()

    def put(self, event):
        callback, value = event
        self.core.loop.call_soon(callback, value)

    def submit(self, coroutine, done, failed):
        task = self.core.loop.create_task(coroutine)
        self.tasks.add(task)

        def finished(task):
            self.tasks.discard(task)
            if task.cancelled():
                return
            error = task.exception()
            if error is not None:
                failed(error)
            else:
                done(task.result())
        task.add_done_callback(finished)
        return task

    async def close(self):
        tasks = tuple(self.tasks)
        for task in tasks:
            task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)


class _Status:
    def __init__(self, core):
        self.core = core

    def set(self, text):
        self.core.emit('status', {'text': str(text)})


class _OutboxHost:
    demo = False
    closed = False

    def __init__(self, core):
        self.core = core
        self.root = _Timers(core.loop)
        self.worker = _Worker(core)
        self.status = _Status(core)

    @property
    def service(self):
        return self.core.accounts

    def refresh_open_history(self, account, peer):
        if account == self.core.account:
            self.core.loop.create_task(self.core.reload_history(peer))


def _timestamp(value):
    try:
        return value.timestamp() if value is not None else None
    except (AttributeError, OSError, ValueError):
        return None


def _plus(phone):
    """Telegram gives contacts' numbers without '+'; the core wants it."""
    phone = str(phone or '').strip()
    return '+' + phone if phone and phone[0].isdigit() else phone


def _picture_thumbs(document):
    """The thumbnails Telethon can download as a picture (an outline, PhotoPathSize, is not one)."""
    from telethon import types
    return [thumb for thumb in getattr(document, 'thumbs', None) or () if not isinstance(thumb, types.PhotoPathSize)]


def _outline_thumb(document):
    from telethon import types
    return next((thumb for thumb in getattr(document, 'thumbs', None) or () if isinstance(thumb, types.PhotoPathSize)), None)


@functools.lru_cache(maxsize=1)
def _safe_mimetypes():
    """Python reads the system's mime.types files; inside the macOS sandbox
    (the iOS app running on a Mac) that read is refused and the import of
    Telethon failed. Use the built-in table when they cannot be read."""
    import mimetypes
    try:
        mimetypes.init()
    except OSError:
        mimetypes.knownfiles[:] = []
        mimetypes.init()


from .push_receipt import APNSRegistrationReceipt, ERROR_CODES, RPC_CODES
from .forums import MobileForums, remember_topic_count
from .news import MobileNews
from .transcripts import MobileTranscripts
from .sticker_editor import StickerEditor
from .sticker_library import StickerLibrary
from .reminders import Reminders
from .mini_apps import MiniApps, public_bot_username
from .ai_writer import AIWriter
from .saved_messages import SavedMessages
from .account_tools import AccountTools
from . import chat_media, message_extras, send_rules, store_restrictions
from .native_ui import NativeInterface, legacy_navigation, native_options, qr_matrix
from .peer_style import PeerStyles


async def _share_read(pending, key, read):
    """Deduplicate overlapping reads. Cancelling one view must not cancel the others."""
    task = pending.get(key)
    if task is None or task.done():
        task = pending[key] = asyncio.create_task(read())

        def finished(done):
            if pending.get(key) is done:
                pending.pop(key)
            if not done.cancelled():
                done.exception()  # the last viewer may already have left
        task.add_done_callback(finished)
    return await asyncio.shield(task)


class Core(NativeInterface, MobileNews, MobileTranscripts, MobileDownloads, MobileChatExports, MobileStories, ChatWallpapers, ProfileGallery, ProfileContent, ForwardOrigins, MobileForums, AccountEditor, FolderEditor, QrCards, StickerEditor, StickerLibrary, Reminders, MiniApps, AIWriter, SavedMessages, AccountTools):
    def __init__(self, data_dir, system, locale=''):
        self.root = Path(data_dir)
        self.root.mkdir(parents=True, exist_ok=True, mode=0o700)
        os.environ['TG_ASCII_DATA_DIR'] = str(self.root)
        self.siri_vocabulary = SiriVocabulary(self.root)
        self.system = system
        self.locale = locale
        from tg_ascii.backend import TelegramBackend
        # 5.1: «Forwarded from», views, signature, «via @bot» and reply quotes (message_extras.py). First, so
        # a message the App Store restrictions below replace loses them with the rest of its content.
        message_extras.install(TelegramBackend)
        # Only in the App Store review build: Telegram's iOS restrictions (store_restrictions.py).
        if store_restrictions.active():
            from tg_ascii.i18n import tr
            store_restrictions.install(TelegramBackend, lambda: tr('No disponible'))
        # A plain selector loop for the worker thread. On iOS Toga installs an
        # event loop policy whose loops run on the main NSRunLoop; using it
        # here would block start-up.
        self.loop = asyncio.SelectorEventLoop()
        self.thread = threading.Thread(target=self._run, name='tg-ascii-core', daemon=True)
        self.token = secrets.token_urlsafe(32)
        self.subscribers = set()
        self.stage, self.error = 'loading', ''
        self.connection = 'connecting'
        self.accounts = self.prefs = self.outbox = None
        self.chats, self.previews, self.histories = [], {}, {}
        self._online_timers = {}
        self.peer_styles = PeerStyles()
        self.history_requests = {}
        self._sticker_locks = WeakValueDictionary()
        self._sticker_downloads = asyncio.Semaphore(4)
        self.open_peer = None
        self.open_revision = 0
        self._opening_thread = None
        self._discussion_source = None
        self._pane_reads = {}
        self.open_discussion = None
        self.discussion_messages = {}
        self.qr_task = None
        self._save_handle = None
        self._refreshing = {}
        self._history_refreshing = {}
        self._resume_tasks = {}
        self._snapshot_write_lock = threading.Lock()
        self._snapshot_sequence = 0
        self._snapshot_written = {}
        self._prune_handle = None
        self.port = None
        self.native_picker = None  # set by the Android shell
        self.native_open = None    # set by the mobile shell: open a file or URL outside
        self.native_icon = None    # set by the mobile shell: switch the launcher icon
        self.native_wear_appearance = None
        self._push_ready = asyncio.Event()
        self._startup_account_gate = asyncio.Lock()
        # 5.0: one account change at a time (select, add, log out); a second tap waits for the first to finish
        # instead of interleaving with it, and nothing builds the call manager on the account being left.
        self._account_switch = asyncio.Lock()
        self.switching_account = False
        self._push_gate = asyncio.Lock()
        self._push_registered = {}
        self._push_registered_at = {}
        self._push_privacy = {}
        self._push_logging_out = set()
        self._push_check = None
        self._push_retry_delay = 5
        self._push_retry_native = False
        self._push_stopped = False
        self._push_generation = 0
        # Per account: (client, period, generation, code) of a failed UpdateDeviceLocked
        # whose registration was still accepted (previews allowed). Diagnostic only.
        self._push_privacy_warnings = {}
        self._push_status = {'state': 'waiting', 'provider': None, 'phase': None, 'error': None}
        self._push_permission = 'unknown'
        self._push_receipt = APNSRegistrationReceipt(self.root) if system == 'iOS' else None
        self._push_receipt_errors = {}
        self.native_push_retry = None
        self.native_incoming_call = None
        self.native_telecom = None
        self.native_telecom_outgoing = None
        self.native_callkit_update = None
        self.native_callkit_answer = None
        self._incoming_call_notice = None
        self.native_call_manager = None
        self.native_call_engine = None
        self.call_pip = None
        self.native_call_available = None
        self.native_call_permission = None
        self.native_call_media_start = None
        self.native_call_media_end = None
        self.native_call_media_camera = None
        self.native_group_call_manager = None  # set by the Android shell (android_group_calls)
        self.native_window = None  # (peer, name, account, done) -> bool: a chat in its own system window
        self.window_peers = set()
        self.floating_peers = set()
        self.companion_peers = set()  # chats a watch is reading right now: kept while the request lasts
        self.window_revisions = {}
        self.window_discussions = {}
        self.call_manager = None
        self.group_call_manager = None
        self._channel_calls = None
        self.call_manager_lock = asyncio.Lock()
        self.native_quit = None    # set by the Android shell: close the app completely
        self.native_scan = None    # (done(text or None)) - camera QR scanner
        self.native_notify = None  # (account, peer, title, body, count, sound) - system notification
        self.native_notify_clear = None       # (account, peer)
        self.native_notify_deleted = None     # authenticated Telegram deletion, scoped to recipient
        self.native_notify_disable = None
        self.native_notify_permission = None  # () - ask once to show notifications
        self.native_notify_refresh = None    # () - recheck OS permission without asking
        self.native_keep_alive = None         # (on, title, text) - stay connected in the background
        self.native_battery_exemption = None  # () - Android: do not pause the network
        self.in_background = False
        self.notify_counts = {}
        from tg_ascii.notification_history import NotificationHistory
        self.notification_history = NotificationHistory(self.root / 'mobile' / 'notification-history.sqlite3',
                                                        retention=self.history_retention)
        self.recent_incoming_messages = OrderedDict()
        self.native_voice = None  # {'start', 'stop', 'level', 'cancel'} - microphone (voice_native)
        self.voice_recording = None
        self.voice_gate = asyncio.Lock()
        self.native_qr_image = None  # (path) -> text or None - QR in a picture
        self.native_biometric = None            # (reason, done(ok)) - device authentication
        self.native_biometric_available = None  # () -> bool
        self.hidden_at = None
        self.external_until = 0.0  # a picker/system screen of ours is in front until then
        from tg_ascii.drafts import DraftStore
        self.draft_store = DraftStore(self.root / 'mobile')
        self.draft_jobs = {}
        self.draft_pull_jobs = {}
        self.draft_sync_locks = {}
        self.loaded_draft_accounts = set()
        self.folder_records = []
        self.locked = False
        self.pin_verifying = False
        self.preview = False
        self._avatar_slots = None

    # -- thread and loop ----------------------------------------------------
    def _run(self):
        asyncio.set_event_loop(self.loop)
        self.loop.run_forever()

    # 4.3: background jobs (push, replies) may wait this long for the local server; the window never waits.
    START_TIMEOUT = 90

    def start(self, wait=True):
        """Start the worker thread and the local server. With wait=False the caller gets the future of the port
        instead of blocking: the window keeps its launch screen while a slow or busy device starts, rather than
        closing on a timeout (iOS also ends apps that take too long inside didFinishLaunching)."""
        _safe_mimetypes()
        # Read before the window draws its launch screen, so a locked app never shows the account's logo.
        self.locked = self.lock_record() is not None
        self.thread.start()
        self.started = asyncio.run_coroutine_threadsafe(self._start(), self.loop)
        if not wait:
            return self.started
        return self.started.result(timeout=self.START_TIMEOUT)

    async def _start(self):
        from .server import Server
        self.server = Server(self)
        self.port = await self.server.start()
        self.loop.create_task(self.boot())
        return self.port

    # -- events to the UI -----------------------------------------------------
    def emit(self, kind, payload=None):
        self.emit_event(kind, payload)
        if kind in ('chats', 'chat', 'chat_patch') and self.stage == 'ready':
            try:
                self.publish_archived_unread(always=kind == 'chats')
            except Exception:
                pass  # a summary never stops the list

    def emit_event(self, kind, payload=None):
        icons = getattr(self, 'home_icons', None)
        if icons:
            icons.event(kind)
        if kind in ('stage', 'lock'):
            news = getattr(self, '_watch_news', None)
            expired = news and (self.locked or self.stage != 'ready' or self.account != news.owner
                                or id(getattr(self.backend, 'client', None)) != news.client_id)
            if expired:
                self._watch_news = None
            # A lock or account switch must reach a paired watch even when News was never opened.
            previous = getattr(self, '_watch_owner', None)
            changed = previous is not None and (previous != self.account or self.stage not in ('ready', 'loading'))
            if changed or self.locked:
                self._watch_owner = None
            reset = changed or kind == 'lock' or self.locked
            if expired or reset:
                invalidate = getattr(self, 'native_invalidate_watch_news', None)
                if invalidate:
                    invalidate(reset=reset)
        if kind in ('stage', 'lock', 'chats'):
            self.siri_vocabulary.sync(self)
        if self.locked and kind not in ('stage', 'connection', 'lock'):
            return  # Nothing about chats reaches the page while it is locked.
        if not self.subscribers:
            return
        data = json.dumps({'type': kind, 'data': payload, 'account': None if self.locked else self.account},
                          ensure_ascii=False, default=str)
        inactive_event = None
        packet = None
        for queue in tuple(self.subscribers):
            event = data
            account = getattr(queue, 'window_account', None)
            if kind == 'message_notice' and account is not None:
                continue
            inactive = account is not None and account != self.account
            if inactive:
                if kind not in ('stage', 'lock'):
                    continue
                if inactive_event is None:
                    public = self.state_snapshot(window_account=account) if kind == 'stage' else payload
                    inactive_event = json.dumps({'type': kind, 'data': public, 'account': None}, ensure_ascii=False)
                event = inactive_event
            # SSE writes UTF-8. One emoji otherwise quadruples the memory charged for a
            # whole dialog list and causes every newly connected client to disconnect.
            if getattr(queue, 'wire_format', False):
                from .event_queue import wire_event
                if inactive:
                    event = wire_event(event)
                else:
                    if packet is None:
                        packet = wire_event(event)
                    event = packet
            budget = getattr(queue, 'would_overflow', None)
            overflow = budget(event) if budget is not None else queue.qsize() >= 500
            if overflow or (kind == 'lock' and self.locked) or (inactive and kind == 'stage'):
                while not queue.empty():
                    queue.get_nowait()
            if overflow:
                self.subscribers.discard(queue)
                queue.put_nowait(None)
            else:
                queue.put_nowait(event)

    def set_stage(self, stage, error=''):
        if stage != 'ready':
            self.invalidate_mini_apps()
            self.disconnect_tv()
        self.stage, self.error = stage, error
        if stage == 'loading':
            self._push_ready.clear()
        else:
            self._push_ready.set()
        self.emit('stage', self.state_snapshot())

    # -- start-up -------------------------------------------------------------
    @property
    def account(self):
        return self.accounts.current if self.accounts else 'account'

    @property
    def backend(self):
        service = self.accounts.services.get(self.account) if self.accounts else None
        return getattr(service, 'backend', None)

    def client_factory(self, session, api_id, api_hash, **options):
        from telethon import TelegramClient
        from . import __version__
        options['device_model'] = f'TeleGraph {self.system}'  # shown in Telegram's device list
        options['system_version'] = self.system
        options['app_version'] = __version__
        from .chat_activity import install
        return install(TelegramClient(session, api_id, api_hash, **options))

    async def boot(self):
        try:
            await self._boot()
        except Exception as exc:  # Show the problem instead of loading forever.
            import traceback
            traceback.print_exc()
            self.set_stage('error', f'{type(exc).__name__}: {exc}')

    async def _boot(self):
        _safe_mimetypes()
        from tg_ascii.preferences import Preferences
        from tg_ascii.i18n import LANGUAGES, set_language
        from . import strings
        strings.install()
        first_run = not (self.root / 'preferences.json').exists()
        from tg_ascii.local_state import LocalPins
        self.local_pins = LocalPins(self.root)
        self.prefs = Preferences(self.root)
        if getattr(self, 'native_display_name', None):
            self.native_display_name(self.prefs.values.get('app_display_name'))
        if first_run:
            language = self.guess_language(LANGUAGES)
            if language:
                self.prefs.save({'language': language})
        set_language(self.prefs.values['language'])
        self.apply_keep_loaded()
        self.locked = self.lock_record() is not None
        self.make_accounts()
        _install_window_shim(self)
        from .video_notes import MobileOutbox
        self.outbox = MobileOutbox(_OutboxHost(self))
        self.outbox.subscribe(self.outbox_changed)
        # Sent attachments do not stay on the phone (an hour covers files
        # chosen but not sent yet).
        self.outbox.subscribe(self.schedule_prune_sent)
        self.load_snapshot()
        self.purge_secret_previews()
        try:
            self.prune_staging()
        except OSError:
            pass
        if self.should_choose_account():
            # Desktop behaviour: with several saved accounts, ask which one to
            # open before connecting any (Settings can turn this off).
            self.set_stage('choose_account')
            return
        await self.connect()

    def should_choose_account(self):
        return (len(self.accounts.entries) > 1 and bool(self.prefs.values.get('ask_account_startup', True))
                and any(self.accounts.labels.get(key) for key in self.accounts.entries))

    async def api_choose_account(self, key, ask=True):
        async with self._startup_account_gate:
            if self.stage != 'choose_account':
                raise ValueError('not choosing')
            if key not in self.accounts.entries:
                raise ValueError('account')
            self.prefs.save({'ask_account_startup': bool(ask)})
            self.accounts.current = key
            try:
                self.accounts.persist()
            except Exception:
                pass
            self.load_snapshot()
            self.set_stage('loading')
            self.loop.create_task(self.connect())
            return True

    def make_accounts(self):
        from tg_ascii.accounts import Accounts
        from tg_ascii.desktop_service import DesktopService
        self.accounts = Accounts(root=self.root, factory=partial(DesktopService, client_factory=self.client_factory))
        if self.system == 'Wear OS':
            # 3.6: the watch opens its account without waiting for the other saved ones.
            self.accounts.restore_in_background = True
        self.accounts.on_message = self.on_message
        self.accounts.on_change = self.on_change
        self.accounts.on_registry = lambda: self.emit('accounts', self.account_list())

    # -- connection and app lifetime (desktop: Reconnect / Restart / Quit) ---------------
    async def api_reconnect(self):
        """Reconnect to Telegram now instead of waiting for the next retry."""
        service = self.accounts.services.get(self.account) if self.accounts else None
        if self.stage != 'ready' or service is None or service.backend is None:
            await self.connect()
            return self.connection
        account, backend = self.account, service.backend
        self.connection = 'reconnecting'
        self.emit('connection', 'reconnecting')
        try:
            await asyncio.wait_for(service.recovery.ensure(force=True), 60)
            connection = getattr(service.recovery, 'state', 'online') or 'online'
        except Exception:
            connection = 'offline'
        if self.account != account or self.backend is not backend or self.stage != 'ready':
            return self.connection
        self.connection = connection
        self.emit('connection', self.connection)
        if self.connection == 'online':
            self.history_when_online()
            self.schedule_draft_sync(pull=True)
            self.outbox.kick()
            self.loop.create_task(self.refresh_chats())
        return self.connection

    async def shutdown(self):
        """Save the local copy and close the Telegram sessions (never log out)."""
        self.stage = 'loading'
        self._push_stopped = True
        self.invalidate_news()
        self._push_generation = getattr(self, '_push_generation', 0) + 1
        self._push_privacy_warnings = {}
        self._push_receipt_errors = {}
        if getattr(self, 'ios_notice_cache', None):
            self.ios_notice_cache.close()
        if getattr(self, '_push_check', None) is not None:
            self._push_check.cancel()
            self._push_check = None
        native_dialogs.cancel(self)
        self.invalidate_exports()
        self.invalidate_mini_apps()
        await self.close_downloads()
        await self.close_media_requests()
        if self.outbox is not None:
            self.outbox.app.closed = True
            if self.outbox.timer is not None:
                self.outbox.timer.cancel()
                self.outbox.timer = None
            await self.outbox.app.worker.close()
            for item in self.outbox.inflight.values():
                item.state, item.progress, item.retry_at = 'waiting', -1, 0.0
            self.outbox.inflight.clear()
            self.outbox.save()
        self._reset_history_retries()
        refreshing = (list(self._refreshing.values()) + list(self._history_refreshing.values())
                      + list(self.__dict__.get('_detail_pending', {}).values())
                      + list(self.draft_jobs.values()) + list(self.draft_pull_jobs.values())
                      + list(self._resume_tasks.values()) + self.peer_styles.reset())
        if self.qr_task is not None:
            refreshing.append(self.qr_task)
            self.qr_task = None
        for task in refreshing:
            task.cancel()
        if refreshing:
            await asyncio.gather(*refreshing, return_exceptions=True)
        self._resume_tasks.clear()
        self.draft_jobs.clear()
        self.draft_pull_jobs.clear()
        if self._prune_handle is not None:
            self._prune_handle.cancel()
            self._prune_handle = None
        self.siri_vocabulary.sync(self)
        self._push_ready.clear()
        await self.cancel_current_voice()
        try:
            await asyncio.wait_for(self.save_snapshot(), 10)
        except Exception:
            pass
        await self.close_call_manager()
        if self.accounts is not None:
            try:
                await asyncio.wait_for(self.accounts.close(), 15)
            except Exception:
                pass

    async def api_restart(self):
        """Start the app again: sessions, chats and interface (the page reloads)."""
        await self.shutdown()
        self.open_peer, self.preview = None, False
        self.open_revision += 1
        self.open_discussion = None
        self.discussion_messages.clear()
        self.window_discussions.clear()
        self.window_revisions.clear()
        self.window_peers.clear()
        self.floating_peers.clear()
        self._pane_reads.clear()
        self._opening_thread = self._discussion_source = None
        self.make_accounts()
        self.load_snapshot()
        self.loop.create_task(self.connect())
        return True

    async def api_quit(self):
        """Android: close the app completely (iOS does not allow apps to quit)."""
        if self.native_quit is None:
            raise LookupError('quit')
        if self.native_keep_alive is not None:
            self.native_keep_alive(False)
        await self.shutdown()
        self.native_quit()
        return True

    def guess_language(self, languages):
        from .languages import device_language
        return device_language(self.locale, languages)

    async def connect(self):
        from tg_ascii.auth import error_message
        self._push_stopped = False
        if self.outbox is not None:
            self.outbox.app.closed = False
        account, registry = self.account, self.accounts
        self._cached_session = None
        self.set_stage('loading')
        service = None

        def current(*, failed=False):
            # Registering a duplicate account closes and removes its service before raising.
            return (self._connect_attempt is saved_session and self.accounts is registry
                    and self.account == account and self.stage == 'loading' and not self._push_stopped
                    and (registry.services.get(account) is service or (failed and account not in registry.services)))

        def saved_session():
            if current():
                self._cached_session = service
                if self._can_show_saved_chats():
                    self.emit('stage', self.state_snapshot())

        self._connect_attempt = saved_session
        try:
            service = registry.service(account)
            service.on_saved_session = saved_session
            state = await registry.connect()
            if not current():
                return
        except Exception as exc:
            if current(failed=True):
                self.set_stage('error', error_message(exc))
            return
        finally:
            if service is not None and service.on_saved_session is saved_session:
                service.on_saved_session = None
            if self._connect_attempt is saved_session:
                self._connect_attempt = self._cached_session = None
        self.after_login(state)

    def _can_show_saved_chats(self):
        service = getattr(self, '_cached_session', None)
        return (self.stage == 'loading' and not self.locked and bool(self.chats)
                and self.prefs is not None and self.prefs.values.get('offline_copy', True)
                and service is not None and self.accounts.services.get(self.account) is service
                and getattr(self, '_snapshot_owner', None) == self.account
                and bool(self._snapshot_identity) and self._snapshot_identity == self.accounts.identities.get(self.account)
                and service.saved_session())

    def after_login(self, state):
        if state == 'ready':
            identity = getattr(self.accounts, 'identities', {}).get(self.account)
            if (getattr(self, '_snapshot_owner', None) == self.account
                    and identity and self._snapshot_identity != identity):
                # Authentication reused a slot. Never publish the old user's rows.
                self.chats, self.histories, self.previews, self.folder_records = [], {}, {}, []
                self._snapshot_owner = None
            service = self.accounts.services.get(self.account)
            recovery = getattr(service, 'recovery', None)
            # Recovery only reports changes; read where it starts from.
            if getattr(service, 'offline_start', False) or self.accounts.failures.get(self.account):
                self.connection = 'offline'
            else:
                self.connection = getattr(recovery, 'state', None) or 'online'
            self.load_drafts()
            if getattr(self.accounts, 'identities', {}).get(self.account):
                self.loop.create_task(self.cache_account_portrait(self.account, self.backend))
            self.set_stage('ready')
            if store_restrictions.active() and self.backend is not None:
                self.loop.create_task(self.load_restriction_config(self.backend))
            self.schedule_draft_sync(pull=True)
            if getattr(self, '_push_token', None):
                self.loop.create_task(self.sync_push_registration())
            self.loop.create_task(self._sync_background())
            self.loop.create_task(self.refresh_account_themes())
            self.apply_notification_permission()
            self.keep_connected()
            self.publish_wear_appearance()
            self.loop.create_task(self.enable_call_manager())
            # The local copy first (works offline), then Telegram's list.
            self.emit('chats', self.visible_chat_rows())
            self.outbox.kick()
            self.loop.create_task(self.refresh_chats())
            if self.connection == 'online':
                self.prefetch_news_soon(self.account)
        else:
            self.set_stage(state)

    # -- local copy (offline_store, 1.5.3) -----------------------------------
    def previews_path(self):
        return self.root / 'mobile' / f'previews-{self.account}.json'

    @staticmethod
    def _bind_snapshot(marker, identity):
        # Both data files must have the same owner. The marker is committed only after both
        # writes, or on first read of a legacy copy, before connecting to Telegram.
        marker.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        temporary = marker.with_suffix('.owner.tmp')
        descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(descriptor, 'w', encoding='ascii') as stream:
            stream.write(str(identity))
        os.replace(temporary, marker)

    def load_snapshot(self):
        from tg_ascii import offline_store
        self._reset_history_retries()
        self.forget_fresh_histories()
        self.forget_details()
        self.peer_styles.reset()
        self._clear_online_timers()
        self.chats, self.histories, self.previews, self.folder_records = [], {}, {}, []
        self.__dict__.pop('sticker_store', None)
        self.__dict__.pop('pack_store', None)
        self.__dict__.pop('_list_media', None)
        self._snapshot_owner = self.account
        self._snapshot_identity = getattr(self.accounts, 'identities', {}).get(self.account)
        if self.prefs and not self.prefs.values.get('offline_copy', True):
            return
        marker = offline_store.path(self.root, self.account).with_suffix('.owner')
        try:
            if marker.exists():
                if marker.read_text('ascii') != str(self._snapshot_identity):
                    self._snapshot_owner = None
                    return
            elif self._snapshot_identity and (offline_store.path(self.root, self.account).is_file()
                                               or self.previews_path().is_file()):
                self._bind_snapshot(marker, self._snapshot_identity)
        except (OSError, UnicodeError):
            self._snapshot_owner = None
            return
        snapshot = offline_store.read(self.root, self.account)
        if snapshot is not None:
            self.chats, folders, self.histories = snapshot
            self.folder_records = folders or []
        self.trim_histories()
        self.previews = {}
        try:
            stored = json.loads(self.previews_path().read_text('utf-8'))
        except (OSError, ValueError):
            return
        if isinstance(stored, dict):
            for key, row in stored.items():
                if isinstance(row, dict):
                    try:
                        self.previews[int(key)] = row
                    except ValueError:
                        continue

    def trim_histories(self, peer=None):
        """Keep recently used chats within the existing offline-copy budget.

        Open views and active requests retain their full scrolling context.
        Eviction affects only the in-memory copy, never server messages.
        """
        from tg_ascii import offline_store
        if peer in self.histories:
            self.histories[peer] = self.histories.pop(peer)
        protected = self.floating_peers | self.window_peers | self.companion_peers | {self.open_peer, peer}
        protected.update(p for account, p, _ in self.history_requests.values() if account == self.account)
        protected.update(key[2] for key in self._history_refreshing if key[0] == self.account)
        limit = offline_store.chat_limit()
        for ident in tuple(self.histories):
            if ident in protected:
                continue
            del self.histories[ident][:-400]
            if len(self.histories) > limit:
                self.histories.pop(ident, None)
                self.__dict__.get('history_fresh', {}).pop(ident, None)

    def schedule_save(self):
        if not self.prefs or not self.prefs.values.get('offline_copy', True):
            return
        if self._save_handle is not None:
            self._save_handle.cancel()
        self._save_handle = self.loop.call_later(SAVE_DELAY, lambda: self.loop.create_task(self.save_snapshot()))

    async def save_snapshot(self):
        from tg_ascii import offline_store
        from tg_ascii.secret_chats import is_secret_peer
        if self._save_handle is not None:
            self._save_handle.cancel()
            self._save_handle = None
        identity = getattr(self.accounts, 'identities', {}).get(self.account)
        if ((self.prefs and not self.prefs.values.get('offline_copy', True))
                or (getattr(self, '_snapshot_owner', None) is not None
                    and (self._snapshot_owner != self.account or self._snapshot_identity != identity))):
            return  # A registration in progress cannot save the previous user's data as its own.
        self.trim_histories()
        self._snapshot_sequence += 1
        sequence = self._snapshot_sequence
        account, chats, folders = self.account, list(self.chats), list(self.folder_records)
        histories = {peer: list(messages) for peer, messages in self.histories.items()}
        previews = {peer: value for peer, value in self.previews.items() if not is_secret_peer(peer)}
        path = self.previews_path()
        marker = offline_store.path(self.root, account).with_suffix('.owner')

        def write():
            # A cancelled coroutine does not stop its worker thread. Serialize
            # the complete snapshot + previews transaction in the threads, and
            # skip an older snapshot if the executor started it out of order.
            with self._snapshot_write_lock:
                if sequence <= self._snapshot_written.get(account, 0):
                    return
                offline_store.write(self.root, account, chats, folders, histories)
                path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
                temporary = path.with_suffix('.tmp')
                descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
                with os.fdopen(descriptor, 'w', encoding='utf-8') as stream:
                    json.dump(previews, stream, ensure_ascii=False)
                os.replace(temporary, path)
                if identity and (not marker.exists() or marker.read_text('ascii') != str(identity)):
                    self._bind_snapshot(marker, identity)
                self._snapshot_written[account] = sequence
        try:
            await asyncio.to_thread(write)
        except Exception as exc:
            from tg_ascii.recovery import record_failure
            record_failure(self.root, 'mobile_snapshot', exc)

    # -- serialisation --------------------------------------------------------
    def text(self, value):
        if self.prefs and self.prefs.values.get('ascii_text'):
            from tg_ascii.backend import display
            return display(value)
        return value

    def chat_status(self, chat, preview):
        """Ticks of the last message in the list: ◷ waiting, ✓ sent, ✓✓ read (desktop/official)."""
        waiting = self.outbox.pending(self.account, chat.id) if self.outbox else []
        if waiting:
            return 'failed' if any(item.state == 'failed' for item in waiting) else 'pending', waiting[-1]
        if not preview.get('out'):
            return None, None
        if chat.id == getattr(getattr(self.backend, 'client', None), '_self_id', None):
            return 'read', None
        read_max = getattr(self.backend, 'read_max', {}).get(chat.id, 0) if self.backend else 0
        return ('read' if preview.get('id') and read_max >= preview['id'] else 'sent'), None

    def visible_chat_rows(self, archived=False):
        return [self.chat_json(chat, listed=True) for chat in self.visible_chats(archived)]

    def dialog_badges(self):
        """5.1: {peer: (unread mentions, unread reactions)} as Telegram's dialogs gave them with the last list,
        kept per account (on its backend) and updated by what arrives and what is read here."""
        backend = self.backend
        return backend.__dict__.setdefault('dialog_badges', {}) if backend is not None and hasattr(backend, '__dict__') else {}

    def _mention_count(self, peer, count):
        badges = self.dialog_badges()
        old, reactions = badges.get(peer, (0, 0))
        if old == count:
            return
        if count or reactions:
            badges[peer] = (count, reactions)
        else:
            badges.pop(peer, None)
        chat = next((item for item in self.chats if item.id == peer), None)
        if chat is not None:
            chat.mentions = count
            self.emit('chat_patch', self.chat_json(chat, listed=True))

    def archived_unread(self):
        """5.1: the archive row's news: archived chats with something unread, whether any of them is unmuted
        (Telegram's badge is grey when every one is muted), and ``total``, every archived chat this account's list
        holds (the row shows while there is one)."""
        archived = [chat for chat in self.chats if chat.archived]
        unread = [chat for chat in archived if chat.unread or chat.unread_mark]
        return {'chats': len(unread), 'unmuted': any(not chat.muted for chat in unread), 'total': len(archived)}

    async def api_archived_unread(self):
        """5.1: what the ``archived_unread`` event says, for a screen that opens after it."""
        return self.archived_unread()

    def publish_archived_unread(self, always=False):
        """Sent after every ``chats`` event, and after ``chat``/``chat_patch`` when the summary changed."""
        summary = self.archived_unread()
        sent = self.__dict__.setdefault('_archived_unread_sent', {})
        if always or sent.get(self.account) != summary:
            sent[self.account] = summary
            self.emit('archived_unread', summary)

    def chat_json(self, chat, *, listed=False):
        preview = self.previews.get(chat.id) or {}
        status, waiting = self.chat_status(chat, preview)
        if waiting is not None:
            preview = {'text': self.text(waiting.preview(PREVIEW_LIMIT)), 'out': True,
                       'date': waiting.created, 'emojis': []}
        hidden = self.restriction(chat.entity)
        if hidden is not None:
            # App Store build: a chat Telegram restricts on iOS shows only Telegram's text.
            preview = {'text': hidden, 'out': False, 'date': preview.get('date'), 'emojis': []}
        from tg_ascii.secret_chats import is_secret_peer
        draft_record = (self.secret_draft(chat.id) if is_secret_peer(chat.id)
                        else self.draft_store.get(self.account, chat.id)) or {}
        photo = self.entity_photo_id(chat.entity) if listed else self.photo_id(chat.id)
        admin = getattr(chat.entity, 'admin_rights', None)
        mentions, reactions = self.dialog_badges().get(chat.id, (0, 0))
        from tg_ascii.send_as import selection
        from tg_ascii.capability_cache import cached_stats
        sender_id, sender_name = selection(self.backend, chat.id)
        # 5.1: «Ana: …» in a group's row, from its last message (never one's own, a service line or a pending one).
        author = preview.get('author') if chat.kind == 'group' and not preview.get('out') else None
        return {'status': status,'id': chat.id, 'name': self.text(chat.name), 'unread': chat.unread, 'pinned': self.is_pinned(chat),
                'forum_as_messages': bool(getattr(chat, 'forum_as_messages', False)),
                'protected': bool(getattr(chat, 'protected', False) or getattr(chat.entity, 'noforwards', False)),
                'kind': chat.kind, 'muted': chat.muted, 'archived': chat.archived,
                'forum': bool(getattr(chat, 'forum', False) or getattr(chat.entity, 'forum', False)),
                'has_link': bool(getattr(chat, 'has_link', False) or getattr(chat.entity, 'has_link', False)),
                'color': getattr(getattr(chat.entity, 'color', None), 'color', None),
                'bot_username': public_bot_username(chat.entity) if hidden is None and getattr(chat.entity, 'bot_has_main_app', False) else None,
                'bot_has_main_app': hidden is None and bool(getattr(chat.entity, 'bot_has_main_app', False)),
                'bot_active_users': getattr(chat.entity, 'bot_active_users', None),
                'username': getattr(chat.entity, 'username', None),
                **name_art(chat.name, chat.entity), **self.peer_styles.entity(chat.entity),
                'bot_verification_icon': verification_icon(chat.entity),
                'emoji_status': emoji_status_id(chat.entity),
                'emoji_status_until': emoji_status_expiry(getattr(chat.entity, 'emoji_status', None)),
                'photo': str(photo) if photo is not None else None,
                'delete_received': bool(getattr(chat.entity, 'creator', False) or getattr(admin, 'delete_messages', False)),
                'send_when_online': self._sends_when_online(chat),
                'delete_local': chat.kind != 'channel' and not (chat.kind == 'group' and chat.id <= -1_000_000_000_000),
                'online': self._online_until(chat) > time.time(),
                'unread_mark': chat.unread_mark, 'preview': self.text(preview.get('text', '')),
                'out': preview.get('out', False), 'date': preview.get('date'),
                'author': self.text(author) if author else None, 'mentions': mentions, 'reactions': reactions,
                'poll_votes': getattr(chat, 'unread_poll_votes', 0),
                'sender_id': sender_id, 'sender_name': sender_name,
                'can_admin': hidden is None and bool(getattr(chat.entity, 'creator', False) or admin),
                'can_view_stats': hidden is None and cached_stats(self.backend, chat.id),
                'can_send_as': hidden is None and chat.id <= -1_000_000_000_000 and not is_secret_peer(chat.id),
                **{mark: bool(getattr(chat.entity, mark, False)) for mark in ('verified', 'scam', 'fake')},
                'emojis': preview.get('emojis') or [],
                'preview_id': preview.get('id'),
                'preview_revision': preview.get('preview_revision', ''),
                'preview_media': preview.get('preview_media') or '',
                # An older snapshot without formatting metadata is not a verified
                # spoiler-free preview. The watch suppresses excerpts in that case.
                'preview_formats': (preview.get('preview_formats') if self.system == 'Wear OS'
                                    else preview.get('preview_formats') or []),
                'preview_thumb': bool(preview.get('preview_thumb') and preview.get('id')
                    and not getattr(chat, 'protected', False) and not getattr(chat.entity, 'noforwards', False)
                    and not is_secret_peer(chat.id) and (not self.prefs or self.prefs.values.get('photo_previews',True))),
                'self': chat.id == getattr(getattr(self.backend, 'client', None), '_self_id', None),  # Saved Messages
                'draft_emojis': [[str(doc), alt] for _, _, doc, alt in draft_record.get('custom', ())][:120],
                'draft': ' '.join(draft_record.get('text', '').split())[:120]}

    def restriction(self, *items):
        """App Store build: Telegram's text for restricted content (store_restrictions.py), else None."""
        if not store_restrictions.active():
            return None
        from tg_ascii.i18n import tr
        ignored = store_restrictions.ignored_reasons(getattr(self.backend, '_capability_config', None) or {})
        text = store_restrictions.restriction(*items, ignored=ignored)
        return None if text is None else text or tr('No disponible')

    async def load_restriction_config(self, backend):
        """App Store build: Telegram's ignore_restriction_reasons (help.getAppConfig, cached by the core)."""
        try:
            await backend.app_config()
        except Exception:
            pass

    def message_json(self, message):
        from tg_ascii.backend import Message
        if not isinstance(message, Message):
            return None
        seconds = self.prefs.values.get('show_seconds') if self.prefs else False
        stamp = _timestamp(message.date)
        clock = message.time
        if seconds and message.date is not None:
            clock = message.date.astimezone().strftime('%H:%M:%S')
        visual = message.media_kind in VISUAL_KINDS and message.media is not None
        width, height = media_dimensions(message.media) if visual else (0, 0)
        audio = audio_json(message)
        if audio.get('voice') or audio.get('round'):
            # 5.1: the dot of a voice or round message not played yet (api_played clears it).
            audio['media_unread'] = bool(message_extras.of(message).get('media_unread'))
        # A voice message shows its player, not "[File] voice.ogg (size)".
        text = message.raw_text or '' if audio.get('voice') else message.text
        editable = chat_media.edit_policy(getattr(self, 'backend', None), message)
        if editable['edit_text'] is not None and not visual and text != editable['edit_text']:
            editable['edit_formats'] = formats_json(message, message.raw_text, True)
            editable['edit_custom'] = message_emoji_spans(message, message.raw_text, True)
        return {'id': message.id, 'sender': self.text(message.sender), 'text': self.text(text),
                **editable,
                'quote_text': getattr(message,'quote_text',''), 'quote_peer': getattr(message,'quote_peer',None),
                'quote_offset': getattr(message,'quote_offset',None), 'caption_above': getattr(message,'caption_above',False),
                'member_tag': getattr(message,'member_tag',''), 'via_username': getattr(message,'via_username',''),
                'effect_id': getattr(message,'effect_id',''), 'effect_emoji': getattr(message,'effect_emoji',''),
                'gif': getattr(message,'gif',False), 'preview_size': getattr(message,'preview_size','auto'),
                'expires_at': stamp+message.ttl_period if stamp and message.ttl_period else None,
                'sticker_effect': bool(message.media_kind == 'sticker' and chat_media.premium_thumb(
                    getattr(message.media, 'document', None))),
                'caption': self.text(message.raw_text or '') if visual else None, 'visual': visual,
                'w': width, 'h': height, 'album': str(message.grouped_id) if message.grouped_id is not None else None,
                'time': clock, 'date': stamp, 'out': message.outgoing, 'kind': message.media_kind,
                'filename': message.filename, 'size': message.size, 'reply_to': message.reply_to_id,
                'thread_root': message.thread_id, 'topic_id': getattr(message, 'topic_id', None),
                'read': message.read, 'sender_id': message.sender_id, 'color': message.sender_color,
                **self.peer_styles.message(message),
                'service': message.service, 'forwarded': message.forwarded,
                'edited_at': _timestamp(message.edited_at), 'edited': message.edited_at is not None, 'protected': bool(message.protected or has_expiry(message)),
                'unseen_reaction': bool(getattr(message, 'unseen_reaction', False)),
                'unseen_mention': bool(getattr(message, 'unseen_mention', False)),
                'unread_poll_votes': bool(getattr(message, 'unread_poll_votes', False)),
                'reactions': [[str(value), count, chosen] for value, count, chosen in message.reactions],
                **({'saved_tags': list(message.saved_tags), 'legacy_reactions': message.legacy_reactions}
                   if message.saved_tags or message.legacy_reactions else {}),
                'poll': poll_json(message.media), 'keyboard': keyboard_json(message.reply_markup),
                # 5.1: a bot's reply keyboard, apart: apps before 5.1 drew every «keyboard» button under the message.
                **reply_keyboard_json(message),
                # 5.1: forward_from, views, post_author, via_bot and reply_quote, when Telegram sent them.
                **{key: self.text(value) if isinstance(value, str) else value
                   for key, value in message_extras.of(message).items()},
                'custom_emojis': [[str(ident), alt] for ident, alt in (message.custom_emojis or ())][:200],
                'custom_spans': message_emoji_spans(message, text, visual),
                'sticker_id': self.sticker_id(message), **audio,
                # Channel posts with a discussion group: number of comments.
                'comments': getattr(message, 'comments_count', None),
                'formats': formats_json(message, text, visual),
                'webpage': self.webpage_json(getattr(message, 'webpage', None)),
                'translatable': bool((message.raw_text or (text if message.media is None else '')).strip())}

    def webpage_json(self, page):
        """A link preview (types.WebPage): what the card shows."""
        url = getattr(page, 'url', None)
        if not url:
            return None
        clip = lambda value, size: self.text(str(value or '')[:size])
        return {'url': str(url), 'site': clip(getattr(page, 'site_name', ''), 80),
                'title': clip(getattr(page, 'title', ''), 200),
                'description': clip(getattr(page, 'description', ''), 600),
                'photo': getattr(page, 'photo', None) is not None,
                # 5.1: the photo's size, so the card reserves its final shape before the photo arrives (0 unknown).
                **dict(zip(('w', 'h'), webpage_photo_size(page)))}

    def sticker_id(self, message):
        """A sticker message's document (View pack from the message menu)."""
        if message.media_kind != 'sticker':
            return None
        document = getattr(message.media, 'document', None)
        if document is None or not hasattr(document, 'id'):
            return None
        self.remember_documents([document])
        return str(document.id)

    def outbox_changed(self, account, peer):
        payload = self.outbox_items(account, peer)
        self.emit('outbox', payload)
        # 5.1: an upload's every step sends «outbox»; the list's ◷ / ✓ changes only with what is pending.
        shape = tuple((item['key'], item['state'], item['error']) for item in payload['items'])
        shapes = self.__dict__.setdefault('_outbox_shapes', {})
        if account == self.account and shapes.get((account, peer)) != shape:  # the list's ◷ / ✓ for that chat
            shapes[account, peer] = shape
            while len(shapes) > 256:
                shapes.pop(next(iter(shapes)))
            self.patch_chat(peer)

    def _sends_when_online(self, chat):
        """4.3: Telegram offers «Send when online» in a private chat with a person whose last seen it shows
        (offline now, with a time), never with a bot or with yourself."""
        backend = self.backend
        if (chat.kind != 'user' or getattr(chat.entity, 'bot', False) or getattr(chat.entity, 'is_self', False)
                or chat.id == getattr(getattr(backend, 'client', None), '_self_id', None)):
            return False
        presence = getattr(backend, '_presence', None) or {}
        status = presence.get(chat.id, getattr(chat.entity, 'status', None))
        return type(status).__name__ == 'UserStatusOffline'

    def _online_until(self, chat):
        """Only explicit Telegram presence counts. Never infer it from typing or last seen."""
        backend = self.backend
        if (chat.kind != 'user' or getattr(chat.entity, 'bot', False) or getattr(chat.entity, 'is_self', False)
                or chat.id == getattr(getattr(backend, 'client', None), '_self_id', None)):
            return 0
        presence = getattr(backend, '_presence', None) or {}
        status = presence.get(chat.id, getattr(chat.entity, 'status', None))
        if type(status).__name__ != 'UserStatusOnline':
            return 0
        return _timestamp(status.expires) or 0

    def _clear_online_timers(self):
        for timer in self._online_timers.values():
            timer.cancel()
        self._online_timers.clear()

    def _watch_online(self, chat):
        # Telegram may let a status expire without sending a second update.
        # A renewal replaces the old deadline. No polling or per-user request.
        previous = self._online_timers.pop(chat.id, None)
        if previous is not None:
            previous.cancel()
        remaining = self._online_until(chat) - time.time()
        if remaining > 0:
            self._online_timers[chat.id] = self.loop.call_later(remaining, self._presence_changed, self.account, chat.id)

    def _presence_changed(self, account, peer):
        if account != self.account:
            return
        chat = next((item for item in self.chats if item.id == peer), None)
        if chat is None:
            self._online_timers.pop(peer, None)
            return
        self._watch_online(chat)
        # In-place, including archived rows. Do not treat presence as a new message.
        self.emit('chat_patch', self.chat_json(chat, listed=True))

    def patch_chat(self, peer):
        """One row of the list changed in place: send that row, not the whole list."""
        chat = next((item for item in self.chats if item.id == peer), None)
        if chat is not None and not chat.archived:
            self.emit('chat_patch', self.chat_json(chat))

    def outbox_items(self, account, peer):
        items = self.outbox.pending(account, peer) if self.outbox else []
        return {'account': account, 'peer': peer,
                'items': [{'key': item.key, 'text': self.text(item.preview(400)), 'state': item.state, 'files': bool(item.paths), 'full': item.text,
                           'error': item.error, 'reply_to': item.reply_to, 'created': item.created, 'thread_root': item.thread_root, 'topic_id': getattr(item, 'topic_id', None),
                           'sender_id': getattr(item, 'sender_id', None), 'sender_name': getattr(item, 'sender_name', ''),
                           'photo_quality': getattr(item, 'photo_quality', None), **self.outbox_media(item)}
                          for item in items]}

    @staticmethod
    def outbox_media(item):
        """5.1: a pending message's files (``media``: staged key, kind, w, h, size each) and its upload
        (``progress`` 0-100, -1 before it starts; ``sent``/``total`` bytes). Each step of the upload sends the
        ``outbox`` event again, so the ring fills."""
        from . import outbox_media
        from .video_notes import VIDEO_NOTE
        voice = bool(getattr(item, 'voice', 0))
        round_video = getattr(item, 'photo_quality', None) == VIDEO_NOTE
        media = [outbox_media.file_facts(path, voice, round_video) for path in item.paths]
        progress = item.progress if item.state == 'sending' else -1
        sent, total = outbox_media.progress_bytes(media, progress)
        return {'media': media, 'progress': progress, 'sent': sent, 'total': total}

    def account_portrait(self, key):
        # The startup chooser reads only the portrait of a registered account.
        entry = (self.accounts.entries if self.accounts else {}).get(key)
        if not entry or type(entry.get('user_id')) is not int:
            return None
        peer = entry['user_id']
        folder = self.root / 'mobile-avatars' / key
        return folder / f'{peer}.jpg'

    async def cache_account_portrait(self, account, backend):
        path = self.account_portrait(account)
        if not path or not getattr(backend, 'client', None):
            return
        try:
            me = await asyncio.wait_for(backend.client.get_me(), 10)
            if me is None or self.account != account or self.backend is not backend:
                return
            version = path.with_suffix('.id')
            photo = getattr(me, 'photo', None)
            revision = getattr(photo, 'photo_id', None)
            if not revision:
                path.unlink(missing_ok=True)
                version.unlink(missing_ok=True)
                return
            if path.is_file() and version.is_file() and version.read_text() == str(revision):
                return
            path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            if self._avatar_slots is None:
                self._avatar_slots = asyncio.Semaphore(4)
            downloaded = await self._download_avatar(backend, me, path, path.with_suffix('.none'), False)
            if downloaded and self.account == account and self.account_portrait(account) == path:
                version.write_text(str(revision))
        except (OSError, ValueError, TimeoutError):
            return
        except Exception:
            # A failed or offline portrait request must leave login usable.
            return

    def account_list(self):
        if not self.accounts:
            return []
        aliases = (self.prefs.values.get('account_aliases') or {}) if self.prefs else {}
        def profile(key, entry):
            if self.locked:
                return {}
            service = getattr(self.accounts, 'services', {}).get(key)
            me = getattr(getattr(getattr(service, 'backend', None), 'account_profile', None), 'user', None)
            if me is None or me.id != entry.get('user_id'):
                return {}
            badge = emoji_status_id(me)
            return {'emoji_status':badge, 'emoji_status_until':emoji_status_expiry(me.emoji_status)} if badge else {}
        return [{'key': key, 'label': self.accounts.labels.get(key, ''), 'alias': aliases.get(key, ''),
                 'user_id': entry.get('user_id'), 'current': key == self.account, 'failure': self.accounts.failures.get(key, ''),
                 'premium': bool(entry.get('premium')),
                 **profile(key, entry)}
                for key, entry in self.accounts.entries.items()]

    def state_snapshot(self, window_account=None):
        from tg_ascii.i18n import get_language, is_rtl
        from . import __version__
        info = self.lock_info()
        snapshot = {'stage': self.stage, 'connection': self.connection, 'language': get_language(),
                    'rtl': is_rtl(), 'version': __version__, 'system': self.system,
                    'locked': self.locked, 'lock_enabled': info['enabled'], 'lock': info}
        if self.locked or (window_account is not None and window_account != self.account):
            theme = self.prefs.values.get('theme') if self.prefs else None
            return {**snapshot, 'error': '', 'account': None, 'accounts': [], 'settings': {'theme': theme}, 'appearance': {}}
        if self._can_show_saved_chats():
            snapshot['cached_chats'] = True
        manager = self.__dict__.get('_downloads')
        if self.stage == 'ready' and manager is not None and not manager.closed:
            snapshot['downloads'] = manager.status(self.account)
        return {**snapshot, 'error': self.error, 'account': self.account, 'accounts': self.account_list(),
                'settings': self.settings_snapshot(), 'appearance': self.appearance() if self.prefs else {}}

    def history_retention(self):
        """3.5.1 «Keep histories»: seconds to keep history entries, None = unlimited."""
        from tg_ascii.history_retention import retention_seconds
        return retention_seconds(self.prefs.values if self.prefs else {})

    def prune_histories(self):
        self.notification_history.prune()
        manager = self.__dict__.get('_downloads')
        if manager is not None:
            manager.history.prune()

    def settings_snapshot(self):
        if not self.prefs:
            return {}
        keys = ('language', 'theme', 'font_size', 'enter_send', 'offline_copy', 'ascii_text',
                'show_seconds', 'notifications', 'notify_preview', 'bubbles', 'compact',
                'ask_account_startup', 'animated_emoji', 'reduce_animations', 'notify_sound', 'notify_active', 'inline_media',
                'local_pins', 'history_retention_days', 'app_display_name', 'bubble_in_color', 'bubble_out_color', 'accent_color', 'text_color', 'background_color', 'bubble_radius', 'button_radius', 'menu_radius')
        snapshot = {key: self.prefs.values.get(key) for key in (*keys, *GRADIENT_KEYS)}
        if any(snapshot[key] for key in GRADIENT_KEYS):
            # The web client can switch between device themes without a new request.
            stops = color_stops.validated(self.stored_appearance().get('color_stops'))
            snapshot['color_gradients'] = {
                name: color_stops.with_stops(gradients(self.prefs.values, name == 'light'), stops)
                for name in ('light', 'dark')}
        from tg_ascii.preferences import FONT_SIZE_RANGE, RADIUS_RANGE
        snapshot.update(font_min=FONT_SIZE_RANGE[0], font_max=FONT_SIZE_RANGE[1], radius_max=RADIUS_RANGE[1],
                        photo_previews=self.prefs.values.get('photo_previews', True))
        snapshot['advanced_features'] = mobile_features(self.prefs.values)
        snapshot['quick_reaction'] = self.default_reaction(self.account)
        return snapshot

    # -- Telegram events (worker loop) ---------------------------------------
    def on_message(self, key, peer, message):
        if not message.outgoing:
            identity = (key, peer, message.id)
            if identity in self.recent_incoming_messages:
                return self.recent_incoming_messages[identity]
        delivery = self.loop.create_task(self.notify(key, peer, message))
        if not message.outgoing:
            self.recent_incoming_messages[identity] = delivery
            def finished(task):
                if self.recent_incoming_messages.get(identity) is task:
                    self.recent_incoming_messages[identity] = None
                if not task.cancelled():
                    task.exception()  # Socket deliveries are fire-and-forget.
            delivery.add_done_callback(finished)
            if len(self.recent_incoming_messages) > 4096:
                self.recent_incoming_messages.popitem(last=False)
        if key != self.account:
            if not message.outgoing and getattr(self, 'home_icons', None):
                self.home_icons.incoming(key)
            self.emit('other_account', {'account': key})
            return delivery
        self.record_history_change(peer, 'message', message)
        history = self.histories.get(peer)
        if history is not None and not any(item.id == message.id for item in history):
            history.append(message)
            del history[:-400]
        self.remember_preview(peer, message)
        chat = next((item for item in self.chats if item.id == peer), None)
        if chat is not None:
            if not message.outgoing and not self.reading_message(key, peer, message):
                chat.unread += 1
            if not message.outgoing and (getattr(message, 'unseen_mention', False) or
                    message_extras.facts_of(message).get('mentioned') and not self.reading_message(key, peer, message)):
                badges = self.dialog_badges()
                mentions, reactions = badges.get(peer, (0, 0))
                badges[peer] = (mentions + 1, reactions)
                topic, _ = self.message_scope(peer, message)
                if topic and self.backend is not None:
                    counts = self.backend.__dict__.setdefault('_topic_mentions', {})
                    counts[peer, topic] = counts.get((peer, topic), 0) + 1
                    remember_topic_count(self.backend, (peer, topic), 'mentions', counts[peer, topic])
            if not self.is_pinned(chat):
                self.chats.remove(chat)
                self.chats.insert(0, chat)
            self.emit('chat', self.chat_json(chat))
        else:
            self.loop.create_task(self.refresh_chats())
        in_thread = False
        _, root = self.message_scope(peer, message)
        for context, messages in self.active_discussions():
            if root is not None and context == (key, peer, root):
                messages[message.id] = message
                in_thread = True
        self.emit('message', {'peer': peer, 'message': self.peer_styles.rows(self, peer, [message])[0]})
        self.auto_save.consider(key, peer, message)  # 4.3 (punto 22): «Guardar en Fotos» de Telegram.
        self.auto_download.consider(key, peer, message)  # 4.3 (punto 21): descarga automática.
        if in_thread and not self.in_background and not self.locked and not message.outgoing:
            self.loop.create_task(self._read_comments(self.backend, peer, root, [message]))
        self.schedule_save()
        return delivery

    async def notify(self, key, peer, message):
        """Apply the account's notification policy before choosing the presentation."""
        from tg_ascii.i18n import tr
        if message.outgoing or message.service or not self.prefs:
            return
        # As on desktop: with the app in front, other chats notify; the chat being
        # read only with "Notify for the open chat" (notify_active).
        def reading_here():
            if key != self.account or self.in_background or self.notify_pref('notify_active', key):
                return False
            return self.reading_message(key, peer, message)

        if not self.notify_pref('notifications', key) or reading_here():
            return
        if getattr(message, 'read', False):
            return
        title = message.sender or ''
        conversation = ''
        chat = None
        if key == self.account:
            chat = next((item for item in self.chats if item.id == peer), None)
            if chat is not None:
                if chat.muted:
                    return
                conversation = self.text(chat.name) if peer < 0 else ''
                title = title or self.text(chat.name)
        if len(self.accounts.entries if self.accounts else ()) > 1:
            label = next((item.get('alias') or item.get('label') for item in self.account_list() if item['key'] == key), '')
            if label:
                conversation = f'{conversation} · {label}' if conversation else label
        service = self.accounts.services.get(key) if self.accounts else None
        backend = getattr(service, 'backend', None)
        if backend is None:
            return
        try:
            platform = 'Android' if self.system == 'Wear OS' else self.system
            policy = await backend.notification_policy(peer, platform=platform)
        except Exception:
            policy = {'enabled': True, 'preview': False, 'sound': False}
        sender_id = getattr(message, 'sender_id', None) or (peer if peer > 0 else None)
        def allowed():
            return (policy['enabled'] and self.notify_pref('notifications', key)
                    and not reading_here() and key not in self._push_logging_out and self.accounts
                    and self.accounts.services.get(key) is service and service.backend is backend)

        def banner_visible():
            # The standalone Toga watch has no message_notice banner. Sending one
            # would consume the receipt even for a channel with no Reply action.
            return (self.system != 'Wear OS' and not self.in_background and not self.locked and
                    any(getattr(q, 'window_account', None) is None for q in self.subscribers))

        if not allowed() or (not banner_visible() and self.native_notify is None):
            return
        receipt = (key, peer, getattr(message, 'id', None))
        track = self.system in ('Android', 'Wear OS') and isinstance(receipt[2], int)
        if track and not self.claim_android_notification(receipt):
            return
        delivered = False
        try:
            picture = None
            sensitive = False
            if self.system == 'iOS':
                # The local alert can become a communication intent. Exclude
                # private content before preparing an avatar or donating text.
                from tg_ascii.peer_tools import is_secret_peer
                sensitive = (is_secret_peer(peer) or has_expiry(message)
                             or getattr(message, 'expires_at', None) or getattr(message, 'protected', False)
                             or getattr(chat, 'protected', False) or getattr(getattr(chat, 'entity', None), 'noforwards', False)
                             or getattr(getattr(message, 'media', None), 'spoiler', False)
                             or any(type(e).__name__ == 'MessageEntitySpoiler' for e in getattr(message, 'entities', None) or ()))
            if (self.in_background and not sensitive and sender_id and policy['preview'] and self.lock_record() is None
                    and self.notify_pref('notify_preview', key)):
                # An avatar must belong to the same Telegram account as the message.
                path = self.root / 'mobile-avatars' / key / f'{int(sender_id)}.jpg'
                try:
                    cache = getattr(self, 'ios_notice_cache', None)
                    if self.system == 'iOS' and cache:
                        picture = await cache.picture(self, key, int(sender_id), backend)
                    elif path.is_file() and time.time() - path.stat().st_mtime < 3 * 86400:
                        picture = await asyncio.to_thread(path.read_bytes)
                    elif self.system != 'iOS':
                        picture = await asyncio.wait_for(backend.client.download_profile_photo(
                            int(sender_id), file=bytes, download_big=False), 2)
                except Exception:
                    pass  # Missing photos and slow connections still deliver the message.
            tone_file = None
            if (self.system == 'iOS' and not banner_visible() and allowed() and policy['sound']
                    and self.notify_pref('notify_sound', key) and policy.get('tone')):
                from .notification_tones import prepare
                try:
                    tone_file = await asyncio.wait_for(prepare(backend, key, policy['tone']), 0.6)
                except TimeoutError:
                    pass
            audible = policy['sound'] and self.notify_pref('notify_sound', key)
            # Account, visibility and preview settings can change while the photo loads.
            banner = banner_visible()
            if not allowed() or (not banner and self.native_notify is None):
                self.notification_history.record('suppressed', 'live', f'{key}:{peer}:{receipt[2]}')
                return
            protected = self.lock_record() is not None
            if self.system == 'iOS' and not banner:
                protected = protected or self.locked or sensitive
            if protected:
                title = 'TeleGraph'
            private = protected or not self.notify_pref('notify_preview', key) or not policy['preview']
            body = tr('New message') if private else (self.text(preview_text(message)) or tr('New message'))
            count = self.notify_counts.get((key, peer), 0) + 1
            owner = (getattr(self.accounts, 'identities', None) or {}).get(key)
            eligible = (type(owner) is int and owner > 0 and type(receipt[2]) is int and receipt[2] > 0
                        and getattr(chat, 'kind', None) != 'channel' and getattr(chat, 'member', None) is not False
                        and getattr(message, 'comments_count', None) is None)
            if eligible:
                from tg_ascii.peer_tools import is_secret_peer
                eligible = not is_secret_peer(peer)
            reply_user = None
            if self.system in ('Android', 'Wear OS') and self.native_notify and eligible and not protected:
                can_post_reply = getattr(self, 'native_reply_available', None)
                if can_post_reply is None or can_post_reply():
                    reply_user = owner
            if banner and reply_user is None:
                if not private and self.system == 'iOS' and getattr(self, '_tv_reply_chats', None):
                    from .tv import notify_shared_chat
                    notify_shared_chat(self, key, backend, peer, message)
                notice = {'account': key, 'peer': peer, 'title': title or 'TeleGraph',
                          'body': body[:400], 'sender': None if private else sender_id,
                          'conversation': '' if private else conversation}
                if not private and getattr(message, 'custom_emojis', None):
                    notice['emojis'] = [[str(doc), alt] for doc, alt in message.custom_emojis[:200]]
                if not private and eligible:
                    from .notification_reply import offer_banner_reply
                    notice['reply'] = offer_banner_reply(self, key, owner, peer, receipt[2])
                self.emit('message_notice', notice)
                self.notification_history.record('in_app', 'live', f'{key}:{peer}:{receipt[2]}', f'{title}: {body[:120]}')
            else:
                details = {} if private or not sender_id else {'sender': str(sender_id), 'picture': picture,
                                                               'conversation': conversation}
                if self.system == 'iOS' and details and type(receipt[2]) is int:
                    details['message_id'] = receipt[2]
                    if not eligible or not send_rules.rules(getattr(chat, 'entity', None))['can_send']:
                        details['can_reply'] = False
                if reply_user is not None:
                    details.update(reply_user=reply_user, message_id=receipt[2])
                if audible and tone_file:
                    details['tone_file'] = tone_file
                result = self.native_notify(key, peer, title or 'TeleGraph', body[:400], count,
                                            audible,
                                            **details)
                if isawaitable(result):
                    result = await result
                    if self.system == 'iOS':
                        if result == 'suppressed':
                            self.notification_history.record('suppressed', 'live', f'{key}:{peer}:{receipt[2]}')
                            return
                        if result == 'redacted':
                            title, body = 'TeleGraph', tr('New message')
                self.notification_history.record('submitted', 'push' if self.in_background else 'live',
                                                 f'{key}:{peer}:{receipt[2]}', f'{title}: {body[:120]}')
            delivered = True
        finally:
            if track and not delivered:
                with self.android_receipts() as db:
                    db.execute('DELETE FROM receipts WHERE account=? AND peer=? AND msg=?', receipt)
        self.notify_counts[(key, peer)] = count
        return True

    @contextmanager
    def android_receipts(self):
        import sqlite3
        from contextlib import closing
        folder = self.root / 'mobile'
        folder.mkdir(exist_ok=True, parents=True)
        with closing(sqlite3.connect(folder / 'notification-receipts.sqlite3')) as db, db:
            yield db

    def claim_android_notification(self, receipt):
        with self.android_receipts() as db:
            db.execute('CREATE TABLE IF NOT EXISTS receipts (account TEXT, peer INTEGER, msg INTEGER, '
                       'created INTEGER NOT NULL, PRIMARY KEY (account, peer, msg))')
            now = int(time.time())
            if getattr(self, '_pruned_notification_day', None) != now // 86400:
                db.execute('DELETE FROM receipts WHERE created < ?', (now - 28 * 86400,))
                self._pruned_notification_day = now // 86400
            return db.execute('INSERT OR IGNORE INTO receipts VALUES (?, ?, ?, ?)',
                              (*receipt, now)).rowcount == 1

    def clear_notifications(self, peer, key=None):
        key = key or self.account
        count = self.notify_counts.pop((key, peer), None)
        if self.native_notify_clear is not None and (count or self.system in ('Android', 'Wear OS', 'iOS')):
            # A notification may outlive the process that posted it.
            self.native_notify_clear(key, peer)

    def keep_connected(self):
        """Settings › Notifications › Keep connected in the background."""
        from tg_ascii.i18n import tr
        if self.native_keep_alive is not None and self.prefs:
            on = bool(self.appearance().get('keep_connected')) and bool(self.prefs.values.get('notifications', True))
            if self.system == 'iOS':
                on = on and self.in_background
            self.native_keep_alive(on, 'TeleGraph', tr('Connected'))

    def local_message(self, account, peer, message):
        """A send confirmed by Telegram (outbox) - same routing as updates."""
        if message is not None:
            self.on_message(account, peer, message)

    def _remember_list_media(self, peer, message):
        # Dialogs already carry the document. Reuse it for thumbnails only,
        # briefly and in memory. An original still goes through normal validation.
        from .media_lifetime import transient
        from tg_ascii.secret_chats import is_secret_peer
        chat = next((row for row in self.chats if row.id == peer), None)
        if (self.locked or self.backend is None or is_secret_peer(peer) or transient(message, chat)
                or getattr(chat, 'protected', False) or self.restriction(message, getattr(chat, 'entity', None)) is not None
                or (hasattr(self, '_play_chat_hidden') and self._play_chat_hidden(peer))
                or (hasattr(self, '_play_local_visibility') and self._play_local_visibility(peer, [message.id]).get(message.id) is False)
                or getattr(message.media, 'spoiler', False) or message.media_kind not in VISUAL_KINDS):
            return
        cache = self.__dict__.setdefault('_list_media', {})
        key = (self.account, id(self.backend), peer, message.id)
        cache.pop(key, None)
        cache[key] = (time.monotonic(), message)
        while len(cache)>96:
            cache.pop(next(iter(cache)))

    def remember_preview(self, peer, message):
        self.previews[peer] = {**preview_details(message), 'out': message.outgoing, 'id': message.id,
                               'date': _timestamp(message.date) or time.time()}
        if self.previews[peer].get('preview_thumb'):
            self._remember_list_media(peer, message)

    def on_change(self, key, kind, payload):
        queries = self.__dict__.get('_media_queries')
        if queries and kind in ('edit', 'delete'):
            queries.invalidate(key, payload[0], [payload[1].id] if kind == 'edit' else payload[1])
        if kind == 'saved_changed':
            if key == self.account and not self.locked:
                self.emit('saved_changed', {})
            return
        if kind == 'connection':
            if payload == 'online':
                self.loop.create_task(self.sync_push_registration())
            if key == self.account:
                if payload != 'online':
                    self.forget_fresh_histories()
                self.connection = payload
                self.emit('connection', payload)
                if payload == 'online':
                    self.history_when_online()
                    self.schedule_draft_sync(pull=True)
                    self.loop.create_task(self.refresh_account_themes())
                    self.outbox.online(key)
                    self.loop.create_task(self.refresh_chats())
                    self.prefetch_news_soon(key)
            return
        if kind == 'delete':
            from .chat_translations import ChatTranslations
            store = self.translations() if key == self.account else ChatTranslations(self.root / 'mobile', key)
            store.discard(*payload)
            from .media_lifetime import purge_cached
            deleted_peer, deleted_ids = payload
            if deleted_ids and getattr(self, '_notice_replies', None):
                from .notification_reply import revoke_deleted_banners
                revoke_deleted_banners(self, key, deleted_peer, deleted_ids)
            clear_deleted = getattr(self, 'native_notify_deleted', None)
            if clear_deleted and deleted_ids:
                recipient = (getattr(self.accounts, 'identities', None) or {}).get(key)
                if recipient:
                    clear_deleted(recipient, deleted_peer, deleted_ids)
            temporary = self.__dict__.get('_transient_media')
            if temporary is not None:
                temporary.revoke(key, deleted_peer, deleted_ids)
            streams = getattr(getattr(self, 'server', None), 'video_ranges', None)
            if streams is not None:
                streams.revoke(key, deleted_peer, deleted_ids)
            if deleted_peer is not None:
                for ident in deleted_ids:
                    purge_cached(self, key, deleted_peer, ident)
        if key != self.account:
            if kind == 'emoji_status' and self.accounts and not self.locked:
                peer, status = payload
                service = getattr(self.accounts, 'services', {}).get(key)
                me = getattr(getattr(getattr(service, 'backend', None), 'account_profile', None), 'user', None)
                if me is not None and me.id == peer == self.accounts.entries.get(key, {}).get('user_id'):
                    me.emoji_status = status
                    self.emit('accounts', self.account_list())
            return
        if kind == 'forum_topics':
            self.emit('forum_topics', {'peer': payload[0], 'topic_id': payload[1]})
            return
        if kind == 'edit':
            peer, message = payload
            from .media_lifetime import transient, purge_cached
            from tg_ascii.media_cache import media_identity
            chat = next((chat for chat in self.chats if chat.id == peer), None)
            if transient(message, chat):
                purge_cached(self, key, peer, message.id)
                temporary = self.__dict__.get('_transient_media')
                if temporary is not None:
                    temporary.revoke(key, peer, [message.id])
                streams = getattr(getattr(self, 'server', None), 'video_ranges', None)
                if streams is not None:
                    streams.revoke(key, peer, [message.id])
            self.__dict__.get('_list_media', {}).pop((key, id(self.backend), peer, message.id), None)
            if (self.previews.get(peer) or {}).get('id') == message.id:
                purge_cached(self, key, peer, message.id)
                self.remember_preview(peer, message)
                self.patch_chat(peer)
            self.record_history_change(peer, 'edit', message)
            history = self.histories.get(peer) or []
            for index, item in enumerate(history):
                if item.id == message.id:
                    # 4.0.2: its photo or file was replaced: the copies kept of the old one go.
                    if media_identity(getattr(item, 'media', None)) != media_identity(getattr(message, 'media', None)):
                        purge_cached(self, key, peer, message.id)
                    history[index] = message
            for context, messages in self.active_discussions():
                if context and context[:2] == (key, peer) and message.id in messages:
                    messages[message.id] = message
            self.emit('edit', {'peer': peer, 'message': self.peer_styles.rows(self, peer, [message])[0]})
            self.schedule_save()
        elif kind == 'delete':
            peer, identifiers = payload
            removed = set(identifiers)
            targets = {peer}
            if peer is None:
                from telethon.tl.types import PeerChannel
                from telethon.utils import resolve_id

                candidates = set(self.histories) | {p for p,v in self.previews.items() if v.get('id') in removed} | self.floating_peers | self.window_peers | {self.open_peer}
                candidates.update(p for account, p, _ in self.history_requests.values() if account == key)
                candidates.update(context[1] for context, _ in self.active_discussions() if context)
                targets = {p for p in candidates if p is not None and resolve_id(p)[1] is not PeerChannel}
            for ident in list(self.__dict__.get('_list_media', {})):
                if ident[0] == key and ident[3] in removed and (peer is None or ident[2] == peer):
                    self._list_media.pop(ident, None)
            for target in targets:
                self.peer_styles.delete(target, removed)
                for ident in removed:
                    purge_cached(self, key, target, ident)
                self.record_history_change(target, 'delete', removed)
                history = self.histories.get(target)
                if history is not None:
                    history[:] = [item for item in history if item.id not in removed]
                if (self.previews.get(target) or {}).get('id') in removed:
                    self.previews.pop(target, None)
                    if history:
                        self.remember_preview(target, history[-1])
                    self.patch_chat(target)
                self.emit('delete', {'peer': target, 'ids': list(identifiers)})
            for context, messages in self.active_discussions():
                if context and context[1] in targets:
                    for ident in removed:
                        messages.pop(ident, None)
            self.schedule_save()
        elif kind == 'read':
            peer, maximum = payload
            self.record_history_change(peer, 'read', maximum)
            for item in self.histories.get(peer) or []:
                if item.outgoing and item.id <= maximum:
                    item.read = True
            self.emit('read', {'peer': peer, 'max_id': maximum})
            backend = self.backend
            if backend is not None and key == self.account:
                marks = backend.__dict__.setdefault('read_max', {})
                if maximum > marks.get(peer, 0):
                    marks[peer] = maximum
                    self.patch_chat(peer)
        elif kind == 'emoji_status':
            peer, status = payload
            me = getattr(getattr(self.backend, 'account_profile', None), 'user', None)
            if me is not None and me.id == peer:
                me.emoji_status = status
                self.emit('accounts', self.account_list())
            chat = next((item for item in self.chats if item.id == peer), None)
            if chat is not None and chat.entity is not None and hasattr(chat.entity, 'emoji_status'):
                chat.entity.emoji_status = status
            self.emit('emoji_status', {'peer': peer, 'status': emoji_status_id(types.SimpleNamespace(emoji_status=status)),
                                      'until': emoji_status_expiry(status)})
        elif kind == 'chat_theme':
            if payload == self.open_peer or str(payload) in self.saved_chat_themes(key):
                self.loop.create_task(self.refresh_chat_theme(key, payload))
        elif kind == 'reaction':
            peer, ident = payload
            self.loop.create_task(self.refresh_message(peer, ident))
        elif kind == 'activity':
            peer, status = payload
            if status is None:
                self._presence_changed(key, peer)
                if peer == self.open_peer:
                    self.loop.create_task(self.refresh_header(peer))
            else:
                from .chat_activity import action_of
                self.emit('typing', {'peer': peer, 'status': status,
                                     'action': action_of(getattr(self.backend, 'client', None), peer)})
        elif kind == 'topic_draft':
            peer, topic, record = payload
            self.receive_draft(peer, record, topic)
        elif kind == 'ringtones':
            self.emit('ringtones', {'account': key})
        elif kind == 'draft':
            peer, draft = payload
            self.receive_draft(peer, draft)
        elif kind == 'dialogs':
            if self.in_background:
                # The per-message updates and notifications still run. Fold list invalidations
                # into one refresh when the last hidden window comes back.
                self._hidden_dialogs = (key, id(self.backend))
                return
            self.loop.create_task(self.refresh_chats())
            # 4.2: folders created, changed, deleted or reordered in another Telegram app.
            self.sync_folders_soon()

    async def refresh_message(self, peer, ident):
        backend = self.backend
        if backend is None:
            return
        try:
            raw = await backend.client.get_messages(peer, ids=ident)
        except Exception:
            return
        if raw is not None and self.backend is backend:
            message = backend.message(raw)
            before = next((item for item in self.histories.get(peer, ()) if item.id == ident), None)
            if before is None and self.open_discussion and self.open_discussion[1] == peer:
                before = self.discussion_messages.get(ident)
            delta = int(bool(getattr(message, 'unseen_reaction', False))) - int(bool(getattr(before, 'unseen_reaction', False)))
            if delta:
                self._reaction_count(peer, max(0, self.dialog_badges().get(peer, (0, 0))[1] + delta))
            self.on_change(self.account, 'edit', (peer, message))

    # -- chats and history ------------------------------------------------------
    async def refresh_chats(self):
        backend = self.backend
        key = (self.account, id(backend))
        return await _share_read(self._refreshing, key, lambda: self._refresh_chats(backend))

    async def _refresh_chats(self, backend=None):
        backend = backend if backend is not None else self.backend
        if backend is None or getattr(backend, 'demo', False):
            return
        client = backend.client
        original = client.iter_dialogs
        overridden = 'iter_dialogs' in getattr(client, '__dict__', {})
        account, previews = self.account, self.previews
        previous = dict(previews)
        # The new dialogs supersede old presence (e.g. after reconnecting), but
        # never overwrite a status update that arrived while fetching the list.
        before = dict(getattr(backend, '_presence', None) or {})
        captured, thumbnails = {}, {}

        inbox, badges = {}, {}

        async def tap(*args, **kwargs):
            async for dialog in original(*args, **kwargs):
                # 5.1: where reading stopped, for the unread separator of the next opening.
                inbox[dialog.id] = getattr(getattr(dialog, 'dialog', None), 'read_inbox_max_id', None) or 0
                # 5.1: the «@» and reaction badges of the row.
                counts = (getattr(getattr(dialog, 'dialog', None), 'unread_mentions_count', 0) or 0,
                          getattr(getattr(dialog, 'dialog', None), 'unread_reactions_count', 0) or 0)
                if any(counts):
                    badges[dialog.id] = counts
                message = dialog.message
                if type(getattr(message, 'action', None)).__name__ == 'MessageActionHistoryClear':
                    # Telegram shows nothing for "history cleared".
                    captured[dialog.id] = {'text': '', 'out': False, 'date': _timestamp(getattr(message, 'date', None))}
                elif message is not None:
                    try:
                        converted = backend.message(message)
                        summary = preview_details(converted)
                        if (summary['preview_thumb'] and len(thumbnails) < 80
                                and self.restriction(message, getattr(dialog,'entity',None)) is None):
                            thumbnails[dialog.id] = converted
                    except Exception:
                        raw = getattr(message, 'message', '') or ''
                        concealed = any(type(e).__name__ == 'MessageEntitySpoiler' for e in getattr(message,'entities',()) or ())
                        summary = {'text': '••••' if concealed else ' '.join(raw.split())[:PREVIEW_LIMIT], 'emojis': []}
                    captured[dialog.id] = {**summary, 'out': bool(getattr(message,'out',False)),
                        'id': getattr(message,'id',0), 'date': _timestamp(getattr(message,'date',None))}
                yield dialog
        client.iter_dialogs = tap
        try:
            chats = await backend.chats()
        except Exception as exc:
            import errno
            import socket
            # Recovery already publishes the connectivity badge. Only this automatic
            # dialog refresh is silent for a transport failure; permission errors and
            # failures of explicit operations still reach their own error handlers.
            if backend is not self.backend or isinstance(exc, (ConnectionError, TimeoutError, socket.gaierror)):
                return
            if isinstance(exc, OSError) and exc.errno in (errno.ENETDOWN, errno.ENETUNREACH, errno.EHOSTUNREACH,
                                                         errno.EHOSTDOWN, errno.ENETRESET, errno.ENOTCONN, errno.ETIMEDOUT):
                return
            from tg_ascii.auth import error_message
            self.emit('toast', {'text': error_message(exc), 'kind': 'error'})
            return
        finally:
            if getattr(client, 'iter_dialogs', None) is tap:
                if overridden:
                    client.iter_dialogs = original
                else:
                    del client.iter_dialogs
        if backend is not self.backend or self.account != account or self.previews is not previews:
            return
        for ident, maximum in inbox.items():
            self.note_read_inbox(ident, maximum, backend)
        backend.__dict__['dialog_badges'] = badges
        self.peer_styles.prepare(self)
        self.chats = chats
        self._clear_online_timers()
        presence = getattr(backend, '_presence', None) or {}
        known_forums = self.__dict__.get('forum_peers', {})
        for chat in chats:
            if chat.id in before and presence.get(chat.id) is before[chat.id] and hasattr(chat.entity, 'status'):
                presence.pop(chat.id, None)
            self._watch_online(chat)
            forum = bool(getattr(chat, 'forum', False) or getattr(getattr(chat, 'entity', None), 'forum', False))
            if forum:
                self.floating_peers.discard(chat.id)
                self._pane_reads.pop(('floating', chat.id), None)
            if (self.account, chat.id) in known_forums:
                known_forums[(self.account, chat.id)] = forum
        if self.prefs and self.prefs.values.get('local_pins') and self.account not in self.local_pins.values:
            self.local_pins.save_order(self.account, [c.id for c in chats if c.pinned])
        from tg_ascii.secret_chats import is_secret_peer
        secret_mgr = getattr(backend, 'secret_chats', None)
        if secret_mgr is not None:
            for chat in chats:
                if is_secret_peer(chat.id) and chat.id not in captured:
                    hist = secret_mgr.history(chat.id)
                    if hist:
                        last = hist[-1]
                        text = preview_text(last)
                        captured[chat.id] = {
                            'text': ' '.join((text or '').split())[:PREVIEW_LIMIT],
                            'out': bool(last.outgoing),
                            'id': int(last.id),
                            'emojis': [[str(ident), alt] for ident, alt in (last.custom_emojis or ())][:30],
                            'date': _timestamp(last.date),
                        }
        # Do not undo a live edit, deletion or new arrival during the dialog fetch.
        for peer, summary in captured.items():
            if previews.get(peer) is previous.get(peer):
                previews[peer] = summary
                if peer in thumbnails:
                    self._remember_list_media(peer, thumbnails[peer])
        self._dialogs_loaded = (account, id(backend), time.monotonic())
        self.emit('chats', self.visible_chat_rows())
        self.schedule_save()
        if self.feature('preload_startup'):
            self.loop.create_task(self.preload())

    def local_order(self):
        if getattr(self, 'prefs', None) and self.prefs.values.get('local_pins'):
            return self.local_pins.values.get(self.account)
        return None

    def is_pinned(self, chat):
        order = self.local_order()
        return chat.pinned if order is None else chat.id in order

    def visible_chats(self, archived=False):
        chats = [chat for chat in self.chats if bool(chat.archived) == archived]
        order = self.local_order()
        if order is None:
            return sorted(chats, key=lambda chat: not chat.pinned)
        ranks = {peer: index for index, peer in enumerate(order)}
        return sorted(chats, key=lambda chat: ranks.get(chat.id, len(ranks)))

    def record_history_change(self, peer, kind, value):
        for account, target, updates in self.history_requests.values():
            if account == self.account and target == peer:
                updates.append((kind, value))

    async def history_page(self, peer, request, include_new=False):
        # Each network read can overlap a different set of live updates.
        token, updates = object(), []
        self.history_requests[token] = (self.account, peer, updates)
        try:
            messages = await request
        finally:
            del self.history_requests[token]
        if not updates:
            return messages
        page = {message.id: message for message in messages}
        read_max = None
        for kind, value in updates:
            if kind == 'delete':
                for ident in value:
                    page.pop(ident, None)
            elif kind == 'older':
                if include_new:
                    page = {**{m.id: m for m in value}, **page}
            elif kind == 'read':
                read_max = value if read_max is None else max(value, read_max)
            elif value.id in page or (kind == 'message' and include_new):
                page[value.id] = value
        if read_max is not None:
            for message in page.values():
                if message.outgoing and message.id <= read_max:
                    message.read = True
        return list(page.values())

    async def reload_history(self, peer):
        backend = self.backend
        if backend is None:
            return
        previous = self.histories.setdefault(peer, [])
        key = (self.account, id(backend), peer, id(previous))
        return await _share_read(self._history_refreshing, key, lambda: self._reload_history(peer, backend, previous))

    async def _reload_history(self, peer, backend, previous):
        """Returns the error when Telegram could not be read, so a watch can say why instead of
        showing an empty chat; screens waiting for the 'history' event receive 'history_error'."""
        try:
            # Bound the shared request itself. A timeout on a single viewer
            # would leave the shielded read in the registry for the next open.
            async with asyncio.timeout(self.HISTORY_PAGE_TIMEOUT):
                messages = await self.history_page(peer, backend.history(peer), include_new=True)
        except Exception as error:
            if backend is self.backend and self.histories.get(peer) is previous:
                from tg_ascii.auth import error_message
                self.emit('history_error', {'peer': peer, 'error': error_message(error)})
                self.retry_history_later(peer)
            return error
        if backend is not self.backend or self.histories.get(peer) is not previous:
            return
        self._clear_history_retry(peer)
        self.__dict__.setdefault('history_fresh', {})[peer] = time.monotonic()
        self.histories[peer] = messages
        self.trim_histories(peer)
        self.emit('history', {'peer': peer, 'messages': self.peer_styles.rows(self, peer, messages),
                              **self.translation_state(peer, messages), **self.unread_after_open(peer, messages)})
        self.schedule_save()

    async def api_system_window(self, peer, account):
        """Open a chat in its own system window (iPadOS scene, Android task) when
        the device supports it; otherwise the page uses its in-app window."""
        backend = self.backend
        self.check_backend_context(account, backend)
        if self.native_window is None:
            return {'opened': False}
        chat = next((item for item in self.chats if item.id == int(peer)), None)
        name = self.text(chat.name) if chat else str(peer)
        loop = asyncio.get_running_loop()
        future = loop.create_future()

        def complete(ok):
            if not future.done():
                future.set_result(bool(ok))

        try:
            self.native_window(int(peer), name, account, lambda ok: loop.call_soon_threadsafe(complete, ok))
            opened = await asyncio.wait_for(future, 10)
        except (TimeoutError, RuntimeError, OSError):
            opened = False
        self.check_backend_context(account, backend)
        return {'opened': opened}

    async def floating_forum(self, peer, account):
        """Resolve a restored window before reading or sending to a group without a topic."""
        from telethon import types, utils
        from tg_ascii.secret_chats import is_secret_peer
        if account != self.account:
            raise ValueError('The active account changed.')
        if self.locked:
            raise PermissionError('locked')
        chat = next((item for item in self.chats if item.id == peer), None)
        if not self.is_forum_chat(peer):
            if (is_secret_peer(peer) or utils.resolve_id(peer)[1] is not types.PeerChannel
                    or (chat is not None and chat.kind == 'channel')):
                return None
            backend = self.backend
            if backend is None:
                raise ConnectionError('offline')
            entity = await asyncio.wait_for(backend.client.get_entity(peer), 15)
            if account != self.account or backend is not self.backend or self.locked:
                raise ValueError('The active account changed.')
            if not isinstance(entity, types.Channel) or utils.get_peer_id(entity) != peer:
                raise ValueError('The group is unavailable.')
            if not (entity.megagroup and entity.forum):
                return None
            self.__dict__.setdefault('forum_peers', {})[(account, peer)] = True
            if chat is None:
                from tg_ascii.backend import Chat
                chat = Chat(peer, entity.title, kind='group', entity=entity, forum=True)
            else:
                chat.forum, chat.entity = True, entity
        self.floating_peers.discard(peer)
        self._pane_reads.pop(('floating', peer), None)
        descriptor = self.chat_json(chat) if chat else {'id': peer, 'name': str(peer), 'kind': 'group'}
        return {'forum': True, 'chat': {**descriptor, 'forum': True}}

    async def api_window_open(self, peer, account, read=True):
        """Open a floating chat without changing the main window's reading position."""
        peer = int(peer)
        forum = await self.floating_forum(peer, account)
        if forum:
            return forum
        self.floating_peers.add(peer)
        self.trim_histories(peer)
        cached = self.histories.get(peer) or []
        if self.backend is not None:
            self.peer_styles.prepare(self)
            if read:
                revision = self._pane_reads['floating', peer] = object()
                self.loop.create_task(self.reload_and_read(peer, source='floating', revision=revision))
            else:
                self.loop.create_task(self.refresh_history(peer))
        elif self.stage == 'ready':
            self.__dict__.setdefault('_history_waiting', set()).add(peer)
        chat = next((item for item in self.chats if item.id == peer), None)
        return {'messages': self.peer_styles.rows(self, peer, cached), 'chat': self.chat_json(chat) if chat else None,
                'draft': self.draft_record(peer), **self.open_send_rules(peer, chat),
                **self.translation_state(peer, cached)}

    async def api_window_send(self, peer, account, text='', keys=(), reply_to=None, spans=(), custom=(), photo_quality=None, caption_above=False):
        peer = int(peer)
        forum = await self.floating_forum(peer, account)
        if forum:
            return forum
        chat = next((item for item in self.chats if item.id == peer), None)
        rules = self.open_send_rules(peer, chat)
        if rules.get('can_send') is False:
            from tg_ascii.i18n import tr
            raise PermissionError(tr(rules.get('send_restriction') or send_rules.UNAVAILABLE))
        params = dict(reply_to=reply_to, spans=spans, custom=custom, account=account)
        if keys:
            return await self.api_send_files(peer, keys, caption=text, photo_quality=photo_quality, caption_above=caption_above, **params)
        return await self.api_send(peer, text, **params)

    async def api_window_close(self, peer, account):
        if account != self.account:
            raise ValueError('The active account changed.')
        self.floating_peers.discard(int(peer))
        self._pane_reads.pop(('floating', int(peer)), None)
        self.trim_histories()
        return True

    # -- Apple Watch companion (app.install_watch_bridge) --------------------------------
    async def watch_older(self, peer, before, owner):
        """Up to 25 messages older than `before`, read from Telegram for a watch scrolling up.
        The phone's own copy of the chat is left as it is."""
        from tg_ascii.secret_chats import is_secret_peer
        backend = self.backend
        if backend is None:
            raise ConnectionError('offline')
        if is_secret_peer(peer):
            return []
        def check():
            if self.locked or self.account != owner or backend is not self.backend:
                raise PermissionError('The active account changed.')

        wear = self.system == 'Wear OS'

        async def fetch():
            cursor = before
            while True:
                raw = await backend.client.get_messages(peer, offset_id=cursor, limit=25)
                check()
                # Apple omits service rows. A full invisible batch still advances the raw cursor.
                if wear or len(raw) < 25 or any(getattr(row, 'action', None) is None and
                                                not getattr(row, 'service', False) for row in raw):
                    await backend.resolve_missing_senders(raw)
                    check()
                    return [backend.message(item) for item in reversed(raw)]
                next_cursor = min(item.id for item in raw)
                if next_cursor <= 0 or next_cursor >= cursor:
                    raise ConnectionError('Invalid history cursor')
                cursor = next_cursor

        # Include edits and deletions delivered while resolving senders. One timeout for the whole read.
        messages = await self.history_page(peer, asyncio.wait_for(fetch(), 20))
        check()
        maximum = getattr(backend, 'read_max', {}).get(peer, 0)
        rows = []
        for message in messages:
            message.read = message.outgoing and (message.id <= maximum or message.read)
            data = self.message_json(message)
            if data and (wear or not data.get('service')):
                row = self.watch_message(data)
                # A page of 25 service messages is not the end of the history. Wear already
                # displays service messages on its first page. Keep protected rows redacted.
                if wear and data.get('service'):
                    row['service'] = True
                rows.append(row)
        return rows

    def watch_message(self, message):
        text = (message.get('caption') if message.get('visual') else message.get('text')) or ''
        if message.get('visual'):
            from tg_ascii.i18n import tr
            kind = {'photo': tr('Foto'), 'image': tr('Foto'), 'video': tr('Vídeo')}.get(message.get('kind'), message.get('kind') or '')
            text = f'[{kind}] {text}'.strip()
        from tg_ascii.i18n import tr
        if message.get('protected') or message.get('expires_at'):
            return {'id': int(message['id']), 'sender': '', 'time': '', 'text': '🔒', 'protected': True,
                    'out': bool(message.get('out')), 'expires_at': message.get('expires_at')}
        return {**{k: message[k] for k in ('member_tag','reply_quote','gif','effect_id','effect_emoji','protected','expires_at')
                  if k in message}, 'id': int(message['id']), 'sender': tr('Tu') if message.get('out') else (message.get('sender') or ''),
                'text': text, 'time': message.get('time') or '', 'out': bool(message.get('out')),
                'translatable': bool(message.get('translatable')), 'sender_id': message.get('sender_id'),
                'date': message.get('date'), 'edited_at': message.get('edited_at'), 'read': message.get('read'),
                'color': message.get('color'),
                'editable': bool(message.get('out') and message.get('edit_text') is not None and not message.get('protected')),
                'edit_caption': message.get('edit_text') if message.get('kind') and not message.get('protected') else None,
                'ordinary_text': bool(message.get('kind') or message.get('formats')),
                'preview_kind': message.get('kind') if message.get('visual') and not message.get('protected') else None}

    def client_for(self, key=None):
        service = self.accounts.services.get(key or self.account) if self.accounts else None
        backend = getattr(service, 'backend', None)
        if backend is None:
            raise ConnectionError('offline')
        return backend.client

    async def api_approve_login(self, url, key=None):
        """Sign another device (a watch, a computer) in with one of this phone's
        accounts: accept the login token its QR shows (tg://login?token=...), as
        Telegram does when a QR code is scanned. That device gets its own session;
        this phone's session is never copied."""
        from telethon import errors
        from tg_ascii.devices import accept_login
        try:
            item = await asyncio.wait_for(accept_login(self.client_for(key), url), 30)
        except errors.AuthTokenAlreadyAcceptedError:
            return {'ok': True, 'device': ''}  # A second scan of the same code.
        return {'ok': True, 'device': item.get('device', '')}

    # Settings › Accounts › Devices: the sessions of the account open here.
    async def api_devices(self):
        from tg_ascii.devices import list_sessions
        return await asyncio.wait_for(list_sessions(self.client_for()), 30)

    async def api_device_end(self, hash):
        from tg_ascii.devices import end_session
        return await end_session(self.client_for(), hash)

    async def api_devices_end_others(self):
        from tg_ascii.devices import end_other_sessions
        return await end_other_sessions(self.client_for())

    async def api_devices_ttl(self, days):
        from tg_ascii.devices import set_session_ttl
        return await set_session_ttl(self.client_for(), days)

    async def api_device_flags(self, hash, calls=None, secret_chats=None):
        from tg_ascii.devices import set_session_flags
        return await set_session_flags(self.client_for(), hash, calls, secret_chats)

    async def api_scan_qr(self, window_peer=None, window_account=None):
        """Read a QR code with the device camera (native scanner). Returns its text,
        and whether it is a Telegram login code."""
        from tg_ascii.devices import login_token
        if self.native_scan is None:
            raise RuntimeError('unavailable')
        future = self.loop.create_future()
        self.expect_external(180)
        def received(text):
            self.loop.call_soon_threadsafe(lambda: future.done() or future.set_result(text))
        cancel = (self.native_scan(received, window_peer, window_account) if window_peer is not None and self.system == 'iOS'
                  else self.native_scan(received))
        try:
            text = await asyncio.wait_for(future, timeout=180)
        finally:
            if future.cancelled() and callable(cancel):
                cancel()
        from .qr_native import CAMERA_DENIED
        if text == CAMERA_DENIED:
            from tg_ascii.i18n import tr
            raise RuntimeError(tr('Camera permission denied.'))
        return {'text': text or '', 'login': bool(text and login_token(text) is not None)}

    async def api_scan_qr_photo(self, key):
        """Read a QR code from a picture chosen in the gallery (staged file)."""
        from tg_ascii.devices import login_token
        path = self.staged(key)
        if self.native_qr_image is None:
            raise RuntimeError('unavailable')
        text = await asyncio.to_thread(self.native_qr_image, str(path))
        path.unlink(missing_ok=True)
        return {'text': text or '', 'login': bool(text and login_token(text) is not None)}

    def watch_appearance(self):
        """The phone's look for the watch: theme colours, text size and effects."""
        dark = {'bg': '#08100c', 'panel': '#0e1b13', 'text': '#8cf5a6', 'muted': '#80a98c', 'strong': '#bdffcd'}
        light = {'bg': '#f4f8f3', 'panel': '#ffffff', 'text': '#14532d', 'muted': '#4a6854', 'strong': '#0b4521'}
        values = self.prefs.values if self.prefs else {}
        theme = values.get('theme', 'dark')
        if theme == 'system':
            theme = getattr(self, 'system_theme', 'dark')
        result = dict(light if theme == 'light' else dark)
        text, background = values.get('text_color') or '', values.get('background_color') or ''
        if text:
            result['text'] = result['strong'] = text
        if background:
            result['bg'] = background
        if text or background:
            def blend(a, b, weight):
                a, b = [int(a[i:i + 2], 16) for i in (1, 3, 5)], [int(b[i:i + 2], 16) for i in (1, 3, 5)]
                return '#%02x%02x%02x' % tuple(round(x + (y - x) * weight) for x, y in zip(a, b))
            result['panel'] = blend(result['bg'], result['text'], .05)
            result['muted'] = blend(result['bg'], result['text'], .70)
        appearance = self.appearance()
        if paints := gradients(values, theme == 'light'):
            result['gradients'] = color_stops.with_stops(paints, appearance.get('color_stops', {}))
        if values.get('accent_color'):
            result['strong'] = values['accent_color']
        effects = appearance['effects']
        result.update(name=values.get('app_display_name') or 'TeleGraph',
                      photo_previews=values.get('photo_previews', True),
                      large_emoji=appearance.get('presentation', {}).get('large_emoji') is not False,
                      brand_logo=appearance['brand_logo'], icon=appearance['icon'], scale=max(0.8, min(1.6, int(values.get('font_size') or 10) / 12)),
                      bold=bool(effects.get('text_bold')), italic=bool(effects.get('text_italic')),
                      font=appearance['font'], bubbles=bool(values.get('bubbles')), show_seconds=bool(values.get('show_seconds')),
                      reduce_animations=bool(values.get('reduce_animations')))
        from tg_ascii.i18n import get_language
        result['language'] = get_language()  # 3.5.1: the watch shows its texts in the app's language
        from tg_ascii.message_translation import watch_language
        p = appearance.get('presentation') or {}
        mode = p.get('translation_mode', 'ask')
        result['translation_mode'] = mode
        result['translation_language'] = (watch_language(result['language']) if mode == 'auto'
                                          else p.get('translation_language', '') if mode == 'fixed' else '')
        return result

    def publish_wear_appearance(self):
        if self.native_wear_appearance is not None and self.prefs is not None:
            try:
                self.native_wear_appearance(self.watch_appearance())
            except Exception as error:
                print('wear appearance:', type(error).__name__)

    async def api_watch(self, request):
        return await self.watch_request(request)

    async def watch_forum(self, peer):
        from tg_ascii.secret_chats import is_secret_peer
        if self.is_forum_chat(peer):
            return True
        if peer > -1_000_000_000_000 or is_secret_peer(peer):
            return False
        # An existing watch may still hold the chat from before topics were enabled.
        entity = await self.client_for().get_entity(peer)
        return bool(getattr(entity, 'forum', False))

    async def watch_request(self, request):
        """Bind a companion request and its response to the originating account."""
        if request.get('op') in ('config', 'appearance') or self.locked or self.stage != 'ready':
            return await self._watch_request(request)
        self.check_active_account(request.get('account'))
        owner, backend = self.account, self.backend
        if getattr(self, 'native_invalidate_watch_news', None):
            self._watch_owner = owner
        result = await self._watch_request(request)
        self.check_backend_context(owner, backend)
        return result

    async def _watch_request(self, request):
        """One request from the watch: chats, a chat's latest messages, or a reply."""
        from tg_ascii.i18n import tr
        if request.get('op') == 'config':
            return {'own': bool(self.appearance().get('watch_own'))}
        if request.get('op') == 'appearance':
            return self.watch_appearance()
        if self.locked:
            return {'error': tr('Unlock your messages')}
        if self.stage != 'ready':
            return {'error': tr('Conectando...')}
        op = request.get('op')
        if op in ('news', 'news_source', 'news_ad', 'news_close'):
            from .watch_news import watch_news_request
            return await watch_news_request(self, self.client_for(), self.account, request)
        if op in ('stories', 'story_preview', 'story_seen', 'story_react', 'story_reply'):
            # 3.5 (11): stories on the watch through the phone, for the account that asked.
            from .watch_stories import watch_stories_request
            owner = self.account
            return await self.story_call(owner, lambda client: watch_stories_request(client, request, self.text, owner))
        if op == 'avatar':
            import base64
            owner = self.account
            path = await self.avatar_file(int(request['peer']))
            if self.locked or self.account != owner or not path or not path.is_file() or path.stat().st_size > 40000:
                return {}
            return {'image': base64.b64encode(path.read_bytes()).decode('ascii')}
        if op == 'contact_facts':
            return await self.api_contact_facts(self.account, request['peer'])
        if op == 'news_options':
            from .watch_news import news_options
            backend, owner = self.backend, self.account
            return await news_options(backend.client, owner, request,
                                      lambda: self.check_backend_context(owner, backend), mobile=self)
        if op in ('message_thumbnail', 'message_edit', 'greeting', 'send_greeting', 'bot_link'):
            from .watch_messages import perform, greeting, bot_link
            from .store_restrictions import restriction, ignored_reasons
            backend, owner = self.backend, self.account
            if not request.get('account') or request.get('account') != owner:
                raise ValueError('The active account changed.')
            def valid():
                self.check_backend_context(owner, backend)
                if self.locked:
                    raise PermissionError(tr('Unlock your messages'))
            ignored = ignored_reasons(getattr(backend, '_capability_config', None) or {})
            def restricted(item):
                return restriction(item, getattr(item, 'chat', None), ignored=ignored) is not None
            if op == 'bot_link':
                return await bot_link(backend.client, request.get('peer'), valid, restricted)
            if op in ('greeting', 'send_greeting'):
                async def send(peer, document):
                    valid()
                    self.remember_documents([document])
                    await self.api_send_sticker(peer, document.id, account=owner)
                prefs = getattr(self, 'prefs', None)
                preview = request.get('thumbnail', True) is True and (not prefs or prefs.values.get('photo_previews', True))
                return await greeting(backend.client, request, valid, restricted, send=send, preview=preview)
            result = await perform(backend.client, request, valid, restricted)
            if op == 'message_edit' and result.get('ok'):
                await self.watch_reload(int(request['peer']))
            return result
        if op == 'message_dates':
            return await self.api_message_read_details(self.account, int(request['peer']), int(request['id']),
                                                       bool(request.get('group')))
        if op == 'move_pin':
            await self.api_move_pin(int(request['peer']), int(request['direction']), self.account)
            return {'ok': True}
        if op == 'chats':
            owner, backend = self.account, self.backend
            chats = await self.api_chats()
            # api_chats starts a background refresh. The watch does not subscribe
            # to the resulting UI event, so an uninitialised [] would stick.
            if (not chats and backend is not None and not getattr(backend, 'demo', False)
                    and (getattr(self, '_dialogs_loaded', None) or ())[:2] != (owner, id(backend))):
                await asyncio.wait_for(self.refresh_chats(), 20)
                self.check_backend_context(owner, backend)
                chats = self.visible_chat_rows()
                if not chats and (getattr(self, '_dialogs_loaded', None) or ())[:2] != (owner, id(backend)):
                    raise ConnectionError(tr('Conectando...'))
            return [{'pinned': chat.get('pinned', False), 'id': chat['id'], 'name': chat['name'], 'unread': int(chat.get('unread') or 0),
                     'unread_mark': bool(chat.get('unread_mark')), 'mentions': int(chat.get('mentions') or 0),
                     'is_self': bool(chat.get('self')), 'sender_name': chat.get('sender_name') or '', 'can_send_as': bool(chat.get('can_send_as')),
                     'reactions': int(chat.get('reactions') or 0), 'poll_votes': int(chat.get('poll_votes') or 0),
                     'protected': bool(chat.get('protected')), 'forum_as_messages': bool(chat.get('forum_as_messages')),
                     'preview': '' if chat.get('protected') else chat.get('preview') or '', 'kind': chat.get('kind') or 'user',
                     'bot_active_users': chat.get('bot_active_users') if chat.get('kind') == 'bot' else None,
                     'bot_has_main_app': bool(chat.get('bot_has_main_app')),
                     'forum': bool(chat.get('forum')), 'has_link': bool(chat.get('has_link')), 'account': self.account} for chat in chats[:60]]
        if op == 'linked_discussion':
            self.check_active_account(request.get('account'))
            owner = self.account
            link = await self.forum_call('linked_discussion', int(request['peer']), account=owner)
            return {'chat': None if not link else {'id': link['peer'], 'name': link['title'], 'kind': link['kind'],
                                                   'forum': link['forum'], 'unread': 0, 'preview': '', 'account': owner}}
        if op in ('topic_draft', 'poll_votes', 'mentions', 'telegram_panel'):
            from .watch_cloud import handle
            return await handle(self, request)
        if op in ('topics', 'messages', 'send'):
            owner, origin = self.account, self.backend
            if op == 'send':
                text = str(request.get('text', ''))
                if not text.strip() or len(text) > 4096:
                    raise ValueError(tr('Mensaje no válido.'))
            before = request.get('before')
            if before is not None and (op != 'messages' or type(before) is not int or before <= 0):
                raise ValueError(tr('Mensaje no válido.'))
            self.check_active_account(request.get('account'))
            peer = int(request['peer'])
            topic = request.get('topic_id')
            if op == 'topics':
                return await self.api_forum_topics(peer, cursor=request.get('cursor'), account=owner)
            if topic is not None:
                if type(topic) is not int or not 0 < topic <= 0x7fffffff:
                    raise ValueError(tr('Mensaje no válido.'))
                if op == 'send':
                    await self.forum_call('forum_send', peer, topic, text, account=owner)
                    return {'ok': True}
                page = await self.forum_call('forum_history', peer, topic, limit=25, before=before or 0, account=owner)
                self.check_backend_context(owner, origin)
                if page and before is None:
                    await self.forum_call('forum_mark_read', peer, topic, page[-1].id, account=owner)
                cursor = before or 0
                while len(page) == 25 and all(m.service for m in page):
                    oldest = min(m.id for m in page)
                    if oldest <= 0 or cursor and oldest >= cursor:
                        raise ConnectionError('Invalid history cursor')
                    cursor = oldest
                    page = await self.forum_call('forum_history', peer, topic, limit=25, before=cursor, account=owner)
                    self.check_backend_context(owner, origin)
                return [self.watch_message(self.message_json(m)) for m in page if not m.service]
            if await self.watch_forum(peer):
                raise ValueError(tr('Selecciona un tema.'))
            self.check_backend_context(owner, origin)
        if op == 'messages':
            if before is not None:
                return await self.watch_older(peer, before, owner)
            backend = self.backend
            if backend is None:
                raise ConnectionError(tr('Conectando...'))
            self.companion_peers.add(peer)
            try:
                failure = await asyncio.wait_for(self.watch_reload(peer), 25)
                if self.locked or self.account != owner or backend is not self.backend:
                    raise PermissionError(tr('Unlock your messages'))
                history = self.histories.get(peer)
                if isinstance(failure, BaseException) and not history:
                    raise failure
                if history is None:
                    # Superseded while reading (account switch, eviction): read the latest page directly.
                    history = await asyncio.wait_for(self.history_page(peer, backend.history(peer), include_new=True), 20)
                    if self.locked or self.account != owner:
                        raise PermissionError(tr('Unlock your messages'))
                visible = [m for m in history if not m.service][-25:]
                if not visible and len(history) >= 25:
                    return await self.watch_older(peer, history[0].id, owner)
                items = [self.message_json(m) for m in visible]
            finally:
                self.companion_peers.discard(peer)
            return [self.watch_message(item) for item in items if item and not item.get('service')]
        if op == 'translate':
            from tg_ascii.i18n import get_language
            from tg_ascii.message_translation import watch_language
            from tg_ascii.secret_chats import is_secret_peer
            language = watch_language(request.get('language') or get_language())
            peer = int(request['peer'])
            if is_secret_peer(peer):
                raise ValueError('Secret chat messages cannot be translated by Telegram.')
            ids = request.get('ids')
            if not isinstance(ids, list) or not 1 <= len(ids) <= 25 or any(type(item) is not int or item <= 0 for item in ids):
                raise ValueError('Invalid message selection.')
            # This is a one-off translation of the visible watch page, not
            # activation of the phone's automatic per-conversation translator.
            # The backend checks Premium. watch_request rechecks the owner.
            if request.get('chat') is True or len(ids) > 1:
                result = await asyncio.wait_for(self.backend.translate_messages(peer, ids, language, premium=True), 120)
                return {str(key): value.text for key, value in result.items() if value.text}
            values = await self.api_translate(peer, ids, language, chat=False)
            return {key: value['text'] for key, value in values.items() if value.get('text')}
        if op == 'accounts':
            return [{'key': item['key'], 'name': item.get('alias') or item.get('label') or ''} for item in self.account_list()]
        if op == 'approve_login':
            return await self.api_approve_login(request['url'], request.get('key'))
        if op == 'send':
            await self.api_send(peer, text, account=owner, preserve_draft=True)
            return {'ok': True}
        if op == 'voice_check':
            # 3.6: before the watch sends the recording (a file transfer, which cannot answer).
            from tg_ascii.secret_chats import is_secret_peer
            if is_secret_peer(int(request['peer'])):
                raise ValueError('Secret chats cannot receive voice messages from the watch yet.')
            return {'ok': True}
        if op == 'secret_info':
            return await self.api_secret_info(int(request['peer']))
        if op == 'secret_ttl':
            return await self.api_secret_ttl(int(request['peer']), int(request.get('seconds', 0)))
        if op == 'secret_start':
            return await self.api_secret_start(int(request['peer']))
        return {'error': 'op'}

    # -- media (phase 2) --------------------------------------------------------
    def media_folder(self):
        return self.root / MEDIA_FOLDER / self.account

    def purge_secret_previews(self):
        import shutil
        from tg_ascii.secret_chats import is_secret_peer

        shutil.rmtree(self.root / 'secret-previews', ignore_errors=True)
        shutil.rmtree(self.root / 'secret-exports', ignore_errors=True)
        shutil.rmtree(self.root / 'mobile-downloads', ignore_errors=True)
        # A process killed while serving a temporary attachment has no reader
        # left; never resurrect that response's private files on the next boot.
        shutil.rmtree(self.root / 'temporary-media', ignore_errors=True)
        # Remove copies left by versions that cached secret media like cloud media.
        # Avoid creating a Path for every cached photo at startup. Never follow a symlink to another folder.
        for folder in (self.root / MEDIA_FOLDER).glob('*'):
            if folder.is_symlink():
                continue
            with suppress(OSError), os.scandir(folder) as entries:
                for entry in entries:
                    if not entry.name.startswith('-'):
                        continue
                    prefix, separator, _ = entry.name[1:].partition('-')
                    if separator and prefix.isascii() and prefix.isdecimal() and is_secret_peer(-int(prefix)):
                        with suppress(OSError):
                            os.unlink(entry.path)

    async def secret_preview_file(self, peer, ident, thumbnail, folder, *, original_name=False):
        import mimetypes
        import re
        from tg_ascii.secret_chats import SecretMedia

        account, backend = self.account, self.backend
        manager = getattr(backend, 'secret_chats', None)
        if manager is None:
            return None

        def attachment():
            try:
                messages = manager.message_context(peer, ident)
            except (LookupError, ValueError):
                return None
            return next((message.media for message in messages if message.id == ident), None)

        media = attachment()
        if not isinstance(media, SecretMedia):
            return None
        suffix = Path(media.file_name).suffix.lower()
        if thumbnail and media.thumb:
            suffix = '.jpg'
        elif not re.fullmatch(r'\.[a-z0-9]{1,12}', suffix):
            suffix = mimetypes.guess_extension(media.mime_type) or ''
        name = Path(media.file_name or '').name if original_name else ''
        if name in ('', '.', '..') or '\x00' in name:
            name = 'preview' + suffix
        path = await backend.download_media(media, folder / name, thumbnail=thumbnail)
        if self.locked or self.account != account or self.backend is not backend or attachment() is None:
            return None
        return Path(path) if path else None

    async def _media_index(self, folder):
        """Cached media of this account by name stem, read from disk once (not one
        directory scan per picture: the folder holds thousands of files)."""
        index = self.__dict__.setdefault('media_indexes', {})
        known = index.get(folder)
        if known is not None:
            return known

        def scan():
            found = {}
            try:
                with os.scandir(folder) as entries:
                    for entry in entries:
                        name = entry.name
                        if name.startswith('.') or name.endswith(('-play.caf', '-play-v2.caf')):
                            continue
                        found.setdefault(name.split('.', 1)[0], name)
            except OSError:
                pass
            return found
        # A cold chat can ask for dozens of thumbnails in one turn. Share
        # only within this index generation, even if a reader disconnects.
        scans = self.__dict__.setdefault('_media_scans', {})
        task = scans.get(folder)
        if task is None:
            async def populate():
                try:
                    found = await asyncio.to_thread(scan)
                    return index.setdefault(folder, found)
                finally:
                    scans.pop(folder, None)
            task = scans[folder] = asyncio.create_task(populate())
        return await asyncio.shield(task)

    def forget_media_index(self):
        self.__dict__.pop('media_indexes', None)
        self.__dict__.pop('_media_scans', None)

    async def close_media_requests(self):
        queries = self.__dict__.pop('_media_queries', None)
        if queries:
            await queries.close()
        streams = getattr(getattr(self, 'server', None), 'video_ranges', None)
        if streams is not None:
            streams.close()
        temporary = self.__dict__.get('_transient_media')
        if temporary is not None:
            await temporary.close()
        jobs = list(self.__dict__.get('media_jobs', {}).values())
        for job in jobs:
            job.cancel()
        if jobs:
            await asyncio.gather(*jobs, return_exceptions=True)

    async def media_message(self, peer, ident, account, backend, *, fresh=False, article=False, thumbnail=False):
        """Classify before reading any disk cache, including legacy entries."""
        from .media_lifetime import transient, expiry_date, purge_cached, current_response
        response = current_response(self)
        cache_key = (account, id(backend), peer, ident)
        cached = response.messages.get(cache_key) if response is not None else None
        message = next((m for m in self.histories.get(peer) or [] if m.id == ident), None)
        if message is None and not fresh:
            message = self.news_media(account, peer, ident)
        if message is None and thumbnail and not fresh:
            entry = self.__dict__.get('_list_media', {}).get(cache_key)
            if entry is not None and time.monotonic()-entry[0] < 60:
                message = entry[1]
        chat = next((c for c in self.chats if c.id == peer), None)
        was_restricted = transient(message, chat)
        fetched = backend is not None and (fresh or message is None or was_restricted
                or getattr(message, 'media', None) is None
                or isinstance(getattr(message, 'media', None), (dict, list, str)))
        if cached is not None:
            message, was_restricted = cached
            fetched = False
        elif fetched:
            message = await self._fetch_message(backend, peer, ident)
        if self.account != account or self.backend is not backend or self.locked:
            raise PermissionError('The active account changed.')
        # An unclassified old cache file is not proof that a deleted or
        # self-destructed attachment is still available. Offline snapshots of
        # ordinary messages remain valid and do not need a network request.
        if message is None or (fetched and getattr(message, 'media', None) is None
                and not (article and getattr(message, 'rich_message', None) is not None)):
            if backend is not None:
                purge_cached(self, account, peer, ident)
                raise LookupError('no media')
            raise ConnectionError('offline')
        deadline = expiry_date(message)
        restricted = was_restricted or transient(message, chat)
        if restricted or (deadline is not None and time.time() >= deadline):
            purge_cached(self, account, peer, ident)
        if deadline is not None and time.time() >= deadline:
            raise PermissionError('The media expired.')
        if response is not None:
            response.messages[cache_key] = (message, restricted)
        return message, restricted

    def transient_media(self):
        from .media_lifetime import TransientMedia
        manager = self.__dict__.get('_transient_media')
        if manager is None:
            manager = self._transient_media = TransientMedia(self)
        return manager

    async def media_file(self, peer, ident, thumbnail=True, *, quality='original'):
        """Local path of a message's media (preview or full), downloading it once.
        Requests for the same file while it downloads share that download."""
        if quality not in ('original', 'display'):
            raise ValueError('quality')
        account, backend = self.account, self.backend
        message, restricted = await self.media_message(peer, ident, account, backend, thumbnail=thumbnail)
        if restricted:
            if backend is None or getattr(message, 'media', None) is None:
                raise PermissionError('The media is no longer available.')
            return await self.transient_media().file(account, backend, peer, ident, message, thumbnail, quality)
        folder = self.media_folder()
        stem = f'{int(peer)}-{int(ident)}' + ('-t' if thumbnail else '-d' if quality == 'display' else '')
        index = await self._media_index(folder)
        if self.account != account or self.backend is not backend or self.locked:
            raise PermissionError('The active account changed.')
        name = index.get(stem)
        if name is None and not thumbnail and quality == 'display':
            name = index.get(f'{int(peer)}-{int(ident)}')
        if name is not None:
            path = folder / name
            try:
                if path.stat().st_size:
                    return path
            except OSError:
                pass
            index.pop(stem, None)
        jobs = self.__dict__.setdefault('media_jobs', {})
        job = jobs.get((folder, stem))
        if job is None:
            job = jobs[(folder, stem)] = self.loop.create_task(
                self._download_media_file(folder, stem, peer, ident, thumbnail, quality, account, backend, message))
            if not thumbnail and quality == 'original':
                from tg_ascii.media_cache import media_identity
                job.original_source = (id(backend), media_identity(getattr(message, 'media', None)))
            def finished(done):
                if jobs.get((folder, stem)) is done:
                    jobs.pop((folder, stem), None)
                if not done.cancelled():
                    done.exception()  # the last HTTP reader may have gone away
            job.add_done_callback(finished)
        # A page that stops waiting (scrolled away) must not cancel the shared download.
        result = await asyncio.shield(job)
        if self.account != account or self.backend is not backend or self.locked:
            raise PermissionError('The active account changed.')
        return result

    async def _download_media_file(self, folder, stem, peer, ident, thumbnail, quality, account, backend, message):
        original = folder / stem
        if original.is_file() and original.stat().st_size:
            return original
        if backend is None:
            raise ConnectionError('offline')
        if self.account != account or self.backend is not backend or self.locked:
            raise PermissionError('The active account changed.')
        media = getattr(message, 'media', None)
        if media is None:
            raise LookupError('no media')
        folder.mkdir(parents=True, exist_ok=True, mode=0o700)
        path = await backend.download_media(media, folder / stem, thumbnail=thumbnail, quality=quality)
        if not path:
            return None
        path = Path(path)
        if self.account != account or self.backend is not backend or self.locked:
            path.unlink(missing_ok=True)
            raise PermissionError('The active account changed.')
        known = self.__dict__.get('media_indexes', {}).get(folder)
        if known is not None:
            known[stem] = path.name
        return path

    async def _fetch_message(self, backend, peer, ident):
        from .media_queries import MediaQueries
        queries = self.__dict__.get('_media_queries')
        if queries is None:
            queries = self._media_queries = MediaQueries()
        return await queries.get(self.account, backend, int(peer), int(ident))

    async def poll_attachment(self, peer, ident, part, thumbnail=True):
        from telethon.tl import types

        if part not in ('attached', 'solution'):
            raise ValueError('Unknown poll attachment')
        account, backend = self.account, self.backend
        if backend is None:
            raise ConnectionError('offline')
        raw, restricted = await self.media_message(peer, ident, account, backend, fresh=True)
        poll = getattr(raw, 'media', None)
        if not isinstance(poll, types.MessageMediaPoll):
            raise LookupError('no poll')
        media = poll.attached_media if part == 'attached' else poll.results.solution_media
        if not isinstance(media, (types.MessageMediaPhoto, types.MessageMediaDocument)):
            raise LookupError('no poll attachment')
        asset = media.photo if isinstance(media, types.MessageMediaPhoto) else media.document
        from .media_lifetime import transient, purge_cached
        if restricted or transient(media):
            purge_cached(self, account, peer, ident)
            return await self.transient_media().file(account, backend, peer, ident, raw, thumbnail, 'original',
                                                     media=media, variant=('poll', part, asset.id))
        folder = self.media_folder()
        if self.account != account or self.backend is not backend or self.locked:
            return None
        stem = f'{peer}-{ident}-poll-{part}-{asset.id}' + ('-t' if thumbnail else '')
        existing = next((p for p in folder.glob(stem + '.*') if p.is_file() and p.stat().st_size), None)
        if existing:
            return existing
        folder.mkdir(parents=True, exist_ok=True, mode=0o700)
        path = await backend.download_media(media, folder / stem, thumbnail=thumbnail)
        if path and (self.account != account or self.backend is not backend or self.locked):
            Path(path).unlink(missing_ok=True)
            raise PermissionError('The active account changed.')
        return Path(path) if path else None

    # -- stickers and custom emoji (desktop: sticker_picker, telegram_extras) ----
    def remember_documents(self, documents):
        """Keep the documents the page can refer to by id (send, show, view pack)."""
        from tg_ascii.telegram_extras import sticker_alt
        store = self.__dict__.setdefault('sticker_store', {})
        items = []
        for document in documents or ():
            if document is None or not hasattr(document, 'id'):
                continue
            store.pop(document.id, None)
            store[document.id] = document
            mime = getattr(document, 'mime_type', '') or ''
            items.append({'id': str(document.id), 'emoji': sticker_alt(document),
                          'animated': mime == 'application/x-tgsticker', 'video': mime.startswith('video/')})
        while len(store) > 3000:
            store.pop(next(iter(store)))
        return items

    def pack_json(self, packs):
        store = self.__dict__.setdefault('pack_store', {})
        result = []
        for pack in packs or ():
            store[pack.id] = pack
            result.append({'id': str(pack.id), 'title': self.text(pack.title), 'count': int(getattr(pack, 'count', 0) or 0),
                           'emoji': bool(getattr(pack, 'emojis', False)),
                           'hash': str(getattr(pack, 'hash', 0)),
                           'cover': f"pack_{pack.id}_{getattr(pack, 'hash', 0)}",
                           'short_name': str(getattr(pack, 'short_name', '') or ''),
                           'installed': bool(getattr(pack, 'installed_date', None) and not getattr(pack, 'archived', False))})
        return result

    async def api_sticker_packs(self, custom=False):
        account, backend = self.account, self.backend
        packs = await asyncio.wait_for(backend.sticker_packs(bool(custom)), 30)
        self.check_backend_context(account, backend)
        return self.pack_json(packs)

    async def api_sticker_documents(self, pack=None):
        """A pack's stickers / emoji, or the recent stickers (pack None)."""
        if pack == 'gifs':
            return await chat_media.gifs(self)
        account, backend = self.account, self.backend
        if pack == 'recent_emoji':
            # Like Telegram: its default emoji, reordered by use, with the custom ones used.
            from tg_ascii.emoji_usage import recent_items
            items = await asyncio.wait_for(recent_items(backend), 30)
            self.check_backend_context(account, backend)
            result = []
            for item in items:
                if isinstance(item, str):
                    result.append({'id': None, 'emoji': item, 'standard': True})
                else:
                    result.extend(self.remember_documents([item]))
            return result
        target = pack if pack == 'favourites' else self.__dict__.get('pack_store', {}).get(int(pack)) if pack else None
        if pack and target is None:
            raise LookupError('pack')
        documents = await asyncio.wait_for(backend.sticker_documents(target), 30)
        self.check_backend_context(account, backend)
        return self.remember_documents(documents)

    async def api_message_packs(self, ids):
        """Sticker sets used in this message, in first appearance order."""
        return await asyncio.wait_for(chat_media.packs(self, ids), 40)

    async def api_message_effect(self, emoji='', sticker=None):
        """Effect document for a single emoji or a Premium sticker."""
        return await chat_media.effect(self, emoji, sticker)

    async def api_sticker_search(self, query, custom=False, offset=0):
        if custom == 'gifs':
            return await chat_media.gifs(self, query, offset)
        from tg_ascii.i18n import get_language
        from tg_ascii.sticker_search import search
        account, backend = self.account, self.backend
        result = await asyncio.wait_for(search(backend, str(query), bool(custom), get_language(), int(offset or 0)), 30)
        self.check_backend_context(account, backend)
        return {'documents': self.remember_documents(result['documents']), 'packs': self.pack_json(result['packs']),
                'next': result['next']}

    async def api_send_sticker(self, peer, id, reply_to=None, thread_root=None, account=None, topic_id=None):
        reply_to = self.send_reply(peer, reply_to, thread_root, account)
        if topic_id is not None:
            reply_to = await self.forum_call('forum_reply', int(peer), int(topic_id),
                                           reply_to if reply_to != thread_root else None, account=account)
        account = self.account
        document = self.__dict__.get('sticker_store', {}).get(int(id))
        if document is None:
            raise LookupError('sticker')
        options = {}
        # Reading the complete look here also scans every background and theme.
        presentation = self.stored_appearance().get('presentation') if self.prefs is not None else None
        if isinstance(presentation, dict) and presentation.get('dynamic_pack_order') is True:
            options['update_order'] = True
        message = await asyncio.wait_for(self.backend.send_sticker(int(peer), document, reply_to=reply_to, **options), 60)
        self.local_message(account, int(peer), message)
        return True

    async def api_sticker_pack_of(self, id):
        """The pack a sticker / custom emoji belongs to (View pack)."""
        document = self.__dict__.get('sticker_store', {}).get(int(id))
        result = await asyncio.wait_for(self.backend.document_pack(document if document is not None else int(id)), 30)
        pack = result.set
        installed = bool(getattr(pack, 'installed_date', None))
        return {'pack': self.pack_json([pack])[0], 'installed': installed,
                'documents': self.remember_documents(result.documents)}

    async def api_install_pack(self, id):
        pack = self.__dict__.get('pack_store', {}).get(int(id))
        if pack is None:
            raise LookupError('pack')
        result = await asyncio.wait_for(self.backend.install_pack(pack), 30)
        return {'archived': type(result).__name__ == 'StickerSetInstallResultArchive'}

    async def sticker_file(self, ident):
        """Return the original WebP or the still thumbnail of a moving sticker."""
        return await self._sticker_asset(int(ident), animated=False)

    async def sticker_animation(self, ident):
        """Return Lottie JSON or WebM for moving stickers and custom emoji."""
        return await self._sticker_asset(int(ident), animated=True)

    async def standard_animation(self, emoji):
        """Resolve a Unicode reaction or single emoji without rewriting the message or its entities."""
        from tg_ascii.sticker_search import cached, emoji_query
        from telethon import functions, types
        account, backend = self.account, self.backend
        value = emoji.replace('\ufe0f', '')
        if not backend or len(value) > 16 or not emoji_query(value):
            return None

        async def catalogue():
            result = await backend.client(functions.messages.GetStickerSetRequest(
                types.InputStickerSetAnimatedEmoji(), hash=0))
            documents = {doc.id: doc for doc in result.documents}
            return {pack.emoticon.replace('\ufe0f', ''): documents[pack.documents[0]]
                    for pack in result.packs if pack.documents and pack.documents[0] in documents}

        standard = await cached(backend, ('mobile-animated-emoji',), catalogue, ttl=3600)
        document = standard.get(value)
        if document is None:
            available = await cached(backend, ('available-reactions', getattr(backend, '_config_epoch', 0)),
                                     lambda: backend.client(functions.messages.GetAvailableReactionsRequest(hash=0)),
                                     ttl=3600)
            document = next((r.select_animation for r in available.reactions
                             if r.reaction.replace('\ufe0f', '') == value and not r.inactive), None)
        self.check_backend_context(account, backend)
        if document is None:
            return None
        self.remember_documents([document])
        return await self.sticker_animation(document.id)

    async def _sticker_asset(self, ident, animated):
        import gzip
        folder = self.root / 'mobile-stickers'
        still = folder / f'{ident}.webp'
        lottie = folder / f'{ident}-anim.json'
        video = folder / f'{ident}-anim.webm'
        mp4 = folder / f'{ident}-anim.mp4'
        marker = folder / f'{ident}-anim.none'
        def cached():
            for candidate in ((lottie, video, mp4) if animated else (still,)):
                try:
                    if candidate.stat().st_size:
                        return candidate
                except FileNotFoundError:
                    pass
            return marker if animated and marker.exists() else None

        # Independent windows can request the same document at once. A cached
        # thumbnail should still be available while its animation downloads.
        path = cached()
        if path is not None:
            return None if path == marker else path
        lock = self._sticker_locks.get(ident)
        if lock is None:
            lock = self._sticker_locks[ident] = asyncio.Lock()
        async with lock:
            path = cached()
            if path is not None:
                return None if path == marker else path
            async with self._sticker_downloads:
                backend = self.backend
                if backend is None:
                    raise ConnectionError('offline')
                store = self.__dict__.setdefault('sticker_store', {})
                premium = animated and ident < 0
                document = store.get(-ident if premium else ident)
                if premium:
                    thumb = chat_media.premium_thumb(document)
                    if thumb is None:
                        return None
                if document is None:
                    self.remember_documents(await backend.custom_emoji_documents([ident]))
                    document = store.get(ident)
                if document is None:
                    raise LookupError('sticker')
                folder.mkdir(parents=True, exist_ok=True, mode=0o700)
                mime = getattr(document, 'mime_type', '') or ''
                if animated:
                    if premium:
                        mime = 'application/x-tgsticker'
                    if mime not in ('video/webm', 'video/mp4', 'application/x-tgsticker') or getattr(document, 'size', 0) > 4 * 1024 * 1024:
                        marker.touch()
                        return None
                    path = video if mime == 'video/webm' else mp4 if mime == 'video/mp4' else lottie
                else:
                    if mime != 'image/webp' and not _picture_thumbs(document):
                        # 4.3: an animated emoji with no still picture: its outline, so patterns and pickers show it.
                        outline = _outline_thumb(document)
                        if outline is None:
                            return None
                        from .sticker_outline import png
                        data = await asyncio.to_thread(png, outline.bytes)
                        if not data:
                            return None
                        temporary = still.with_name(f'.{still.name}.tmp')
                        try:
                            await asyncio.to_thread(temporary.write_bytes, data)
                            temporary.replace(still)
                        finally:
                            temporary.unlink(missing_ok=True)
                        return still
                    path = still
                with tempfile.NamedTemporaryFile(dir=folder, prefix='.sticker-', delete=False) as stream:
                    temp = Path(stream.name)
                    try:
                        if path == lottie:
                            if premium:
                                from telethon import types
                                location = types.InputDocumentFileLocation(
                                    document.id, document.access_hash, document.file_reference, 'f')
                                data = await backend.client.download_file(location, file=bytes,
                                                                          file_size=thumb.size, dc_id=document.dc_id)
                            else:
                                data = await backend.client.download_media(document, file=bytes)
                            if data:
                                def unpack():
                                    import io
                                    limit = 4 * 1024 * 1024
                                    if len(data) > limit:
                                        raise ValueError('animation too large')
                                    with gzip.GzipFile(fileobj=io.BytesIO(data)) as compressed:
                                        expanded = compressed.read(limit + 1)
                                    if len(expanded) > limit:
                                        raise ValueError('animation too large')
                                    return expanded
                                stream.write(await asyncio.to_thread(unpack))
                        else:
                            thumb = -1 if path == still and mime != 'image/webp' else None
                            await backend.client.download_media(document, file=stream, thumb=thumb)
                        if not stream.tell():
                            return None
                        stream.flush()
                        temp.replace(path)
                        return path
                    finally:
                        temp.unlink(missing_ok=True)

    # -- attachments (phase 2) -------------------------------------------------
    def staging_path(self, name):
        """A new private file for an attachment; the name keeps its extension."""
        import re
        import uuid
        folder = self.root / STAGING_FOLDER
        folder.mkdir(parents=True, exist_ok=True, mode=0o700)
        clean = re.sub(r'[^\w.\- ]+', '_', Path(str(name)).name).strip(' .')[:120] or 'file'
        return folder / f'{uuid.uuid4().hex[:12]}-{clean}'

    def staged(self, key):
        folder = (self.root / STAGING_FOLDER).resolve()
        path = (folder / str(key)).resolve()
        if path.parent != folder or not path.is_file():
            raise ValueError('unknown attachment')
        return path

    def prune_staging(self, age=STAGING_DAYS * 86400):
        """Attachments no longer waiting in the outbox, older than ``age`` s."""
        folder = (self.root / STAGING_FOLDER).resolve()
        if not folder.is_dir():
            return
        waiting = {str(path) for item in (self.outbox.items if self.outbox else ()) for path in item.paths}
        waiting.update(path for chats in self.draft_store.records.values()
                       for draft in chats.values() for path in draft['files'])
        waiting.update(path for draft in self.__dict__.get('_secret_drafts', {}).values()
                       for path in draft.get('files', ()))
        limit = time.time() - age
        for path in folder.iterdir():
            try:
                if str(path) not in waiting and path.stat().st_mtime < limit:
                    path.unlink()
            except OSError:
                pass

    def schedule_prune_sent(self, *args):
        if self._prune_handle is None:
            self._prune_handle = self.loop.call_later(5, self._prune_sent)

    def _prune_sent(self):
        self._prune_handle = None
        try:
            self.prune_staging(age=3600)
        except OSError:
            pass

    ALBUM_SIZE = 10  # Telegram's limit per album; more files go out as consecutive albums
    MAX_ATTACHMENTS = 100  # what one message from the composer may carry (as several albums)

    @functools.cached_property
    def album_captions(self):
        from .album_captions import AlbumCaptions
        return AlbumCaptions(self.root / 'mobile')

    async def api_send_files(self, peer, keys, caption='', reply_to=None, silent=False, schedule=None,
                             account=None, thread_root=None, spans=(), custom=(), topic_id=None, photo_quality=None,
                             captions=None, caption_above=False):
        """Send the staged files: up to 10 in one album, more as consecutive albums of up to 10 (4.3).
        `caption` (with its formatting) goes on the first file; `captions`, aligned with `keys`, is each other
        file's own text from the photo editor."""
        from tg_ascii.outbox import Pending
        from tg_ascii.media_quality import validate_photo_quality
        photo_quality = validate_photo_quality(photo_quality)
        reply_to = self.send_reply(peer, reply_to, thread_root, account)
        if topic_id is not None:
            if int(topic_id) != thread_root:
                raise ValueError('The topic changed.')
            reply_to = None if reply_to == thread_root else reply_to
        caption = str(caption or '')
        formats, custom = self.outgoing_format(caption, spans, custom)
        paths = [str(self.staged(key)) for key in keys]
        if not paths:
            raise ValueError('empty')
        from tg_ascii.media_quality import is_photo_path, is_video_path
        from .presentation import validated
        # Freeze settings at enqueue, including retries, delayed albums and separate windows.
        look = self.stored_appearance() if getattr(self, 'prefs', None) is not None else {}
        quality = validated(look.get('presentation'))
        # Legacy callers omit quality for file uploads. Only override with an
        # explicit device preference and leave the file flag authoritative.
        explicit = look.get('presentation') or {}
        if photo_quality is None and isinstance(explicit, dict) and 'default_photo_quality' in explicit and any(map(is_photo_path, paths)):
            photo_quality = quality['default_photo_quality']
        video_quality = quality['default_video_quality']
        if photo_quality is None and video_quality != 'original' and all(map(is_video_path, paths)):
            photo_quality = 'sd'  # inline video, no photo conversion
        from .album_captions import CAPTION_LIMIT
        own = [str(value or '')[:CAPTION_LIMIT] for value in list(captions or ())[:len(paths)]]
        own += [''] * (len(paths) - len(own))
        # Each photo after an album's first keeps its own caption until the album is sent (album_captions).
        later = {path: text for index, (path, text) in enumerate(zip(paths, own)) if index % self.ALBUM_SIZE and text}
        if later:
            self.album_captions.remember(later)
        items = []
        for start in range(0, len(paths), self.ALBUM_SIZE):
            first = start == 0
            chunk = paths[start:start + self.ALBUM_SIZE]
            # The next album's text is its own first photo's caption; what was written is not repeated.
            item = Pending(account=self.account, peer=peer, text=caption if first else own[start], paths=chunk,
                           reply_to=reply_to if first else None, silent=bool(silent), schedule=scheduled_at(schedule),
                           thread_root=thread_root, topic_id=topic_id,
                           format_spans=formats if first else [], custom_spans=custom if first else [],
                           photo_quality=photo_quality, caption_above=caption_above is True,
                           video_quality=(video_quality if photo_quality != 'original' and
                                          any(map(is_video_path, chunk)) else None))
            items.append(item)
        if len(items) == 1:
            self.outbox.add(items[0], require_persistence=True)
        else:
            self.outbox.add_batch(items, require_persistence=True)
        self.set_draft(int(peer), '', thread_root)
        return {'key': items[0].key, 'keys': [item.key for item in items]}

    async def api_discard_files(self, keys):
        # The local reply to an accepted send may be lost. Never delete its queued media.
        pending = {str(path) for item in (self.outbox.items if self.outbox else ()) for path in item.paths}
        for key in keys:
            try:
                path = self.staged(key)
                if str(path) not in pending:
                    path.unlink()
            except (ValueError, OSError):
                pass
        return True

    # -- voice messages (desktop: desktop_tools.record_audio) -----------------------
    async def api_voice_start(self, capture=None, account=None):
        from tg_ascii.i18n import tr
        if self.native_voice is None:
            raise ValueError(tr('Voice messages cannot be recorded on this device.'))
        async with self.voice_gate:
            self.check_active_account(account)
            if self.locked:
                raise PermissionError('locked')
            if self.voice_recording is not None:
                raise ValueError(tr('Could not start recording.'))
            base = str(self.staging_path('voice'))
            future = self.loop.create_future()
            recording = self.voice_recording = {'capture': capture, 'future': future}
            self.expect_external(90)  # the microphone permission dialog

            def done(result):
                self.loop.call_soon_threadsafe(lambda: future.done() or future.set_result(result))
            try:
                self.native_voice['start'](base, done)
            except Exception:
                self.voice_recording = None
                raise
        try:
            result = await asyncio.wait_for(future, 90)
            if self.voice_recording is not recording or self.locked:
                raise ValueError(tr('Could not start recording.'))
        except (Exception, asyncio.CancelledError):
            if self.voice_recording is recording:
                await self.api_voice_cancel(capture=capture)
            raise
        finally:
            if self.voice_recording is recording:
                self.external_until = time.monotonic() + 3
        if result.get('error') or not result.get('path'):
            await self.api_voice_cancel(capture=capture)
            if result.get('error') == 'permission':
                message = tr('TG-ASCII needs access to the microphone to record voice messages.')
                raise ValueError(message.replace('TG-ASCII', 'TeleGraph'))
            raise ValueError(tr('Could not start recording.'))
        recording.update(path=result['path'], started=time.monotonic())
        return {'recording': True}

    async def api_voice_level(self, capture=None):
        recording = self.voice_recording
        if not recording or 'started' not in recording or recording['capture'] != capture:
            return {'recording': False, 'level': 0, 'seconds': 0}
        level = await asyncio.to_thread(self.native_voice['level'])
        return {'recording': True, 'level': round(float(level), 3), 'seconds': round(time.monotonic() - recording['started'], 1)}

    async def api_voice_stop(self, capture=None, previous=None):
        """Stop recording: the voice message waits (staged) to be listened to and sent."""
        from tg_ascii.i18n import tr
        from . import opus_mux
        async with self.voice_gate:
            recording = self.voice_recording
            if not recording or recording['capture'] != capture or 'started' not in recording:
                raise ValueError(tr('Nothing was recorded.'))
            self.voice_recording = None
            elapsed = time.monotonic() - recording['started']
            path = await asyncio.to_thread(self.native_voice['stop'])
        if not path or not Path(path).is_file() or Path(path).stat().st_size == 0:
            raise ValueError(tr('Nothing was recorded.'))
        path = Path(path)
        os.chmod(path, 0o600)
        preview = path
        if path.suffix == '.caf':
            target = path.with_suffix('.ogg')
            try:
                seconds = await asyncio.to_thread(opus_mux.caf_to_ogg, path, target)
                os.chmod(target, 0o600)
            except Exception:
                target.unlink(missing_ok=True)
                path.unlink(missing_ok=True)
                raise ValueError(tr('Could not save the recording.'))
            path = target
        elif path.suffix == '.ogg':
            seconds = await asyncio.to_thread(opus_mux.duration, path) or elapsed
        else:
            seconds = elapsed
        if previous:
            # Only replace the paused take after both the preview and the sendable file exist.
            # The caller still owns the previous keys and can retry if the new take failed.
            try:
                prior = self.staged(previous)
                if (prior == path or prior.suffix != path.suffix or not prior.stem.endswith('-voice')
                        or seconds <= 0):
                    raise ValueError('incompatible recording')
                if path.suffix == '.ogg':
                    seconds = await asyncio.to_thread(opus_mux.append_recording, prior, path, preview)
                elif path.suffix == '.m4a':
                    from .voice_native import append_aac
                    seconds = await asyncio.to_thread(append_aac, prior, path)
                else:
                    raise ValueError('incompatible recording')
            except Exception:
                for item in {path, preview}:
                    item.unlink(missing_ok=True)
                raise ValueError(tr('Could not save the recording.'))
        if seconds < 0.5:
            for item in {path, preview}:
                item.unlink(missing_ok=True)
            raise ValueError(tr('The recording is too short.'))
        return {'key': path.name, 'preview': preview.name, 'duration': round(seconds, 1),
                'voice': path.suffix == '.ogg'}

    async def cancel_current_voice(self):
        recording = self.voice_recording
        if recording is not None:
            await self.api_voice_cancel(capture=recording['capture'])

    async def api_voice_cancel(self, keys=(), capture=None):
        async with self.voice_gate:
            recording = self.voice_recording
            if recording and recording['capture'] == capture:
                self.voice_recording = None
                future = recording['future']
                if not future.done():
                    future.set_result({'error': 'cancelled'})
                self.external_until = time.monotonic()
                path = await asyncio.to_thread(self.native_voice['cancel'])
                for item in {path, recording.get('path')}:
                    if item:
                        Path(item).unlink(missing_ok=True)
        await self.api_discard_files([key for key in keys or () if key])
        return True

    async def watch_voice(self, path, request):
        """3.6: a voice message recorded on the Apple Watch, received as a WatchConnectivity file
        (already copied into the staging folder). Same checks as a watch reply; the recording
        is Opus in CAF (Ogg without re-encoding) or, from a watch without Opus, AAC."""
        from tg_ascii.secret_chats import is_secret_peer
        from . import opus_mux
        path = Path(path)
        target = path.with_suffix('.ogg')
        try:
            if self.locked or self.stage != 'ready':
                raise PermissionError('locked')
            owner, backend = self.account, self.backend
            if not request.get('account'):
                raise ValueError('The active account changed.')
            self.check_active_account(request['account'])
            peer = int(request['peer'])
            topic = request.get('topic_id')
            if topic is not None and (type(topic) is not int or not 0 < topic <= 0x7fffffff):
                raise ValueError('Invalid topic.')
            if is_secret_peer(peer):
                raise ValueError('Secret chats cannot receive voice messages from the watch yet.')
            if path.suffix == '.caf':
                seconds = await asyncio.to_thread(opus_mux.caf_to_ogg, path, target)
                os.chmod(target, 0o600)
                path.unlink(missing_ok=True)
                path = target
            else:
                seconds = float(request.get('duration') or 0)
            if seconds < 0.5:
                raise ValueError('The recording is too short.')
            self.check_backend_context(owner, backend)
            if self.stage != 'ready':
                raise PermissionError('locked')
            return await self.api_send_voice(peer, path.name, round(seconds, 1), thread_root=topic,
                                             topic_id=topic, account=request.get('account'))
        except BaseException:
            for item in (path, target):
                item.unlink(missing_ok=True)
            raise

    async def api_send_voice(self, peer, key, duration, preview=None, reply_to=None, silent=False,
                             thread_root=None, account=None, topic_id=None):
        from tg_ascii.outbox import Pending
        reply_to = self.send_reply(peer, reply_to, thread_root, account)
        if topic_id is not None:
            if int(topic_id) != thread_root:
                raise ValueError('The topic changed.')
            reply_to = None if reply_to == thread_root else reply_to
        path = self.staged(key)
        voice = float(duration or 0) if path.suffix == '.ogg' else 0.0
        item = Pending(account=self.account, peer=peer, paths=[str(path)], reply_to=reply_to,
                       thread_root=thread_root, topic_id=topic_id, silent=bool(silent), voice=max(1.0, voice) if voice else 0.0)
        self.outbox.add(item, require_persistence=True)
        if preview and preview != key:
            await self.api_discard_files([preview])
        return {'key': item.key}

    async def api_send_video_note(self, peer, key, duration, reply_to=None, silent=False,
                                  thread_root=None, account=None, topic_id=None):
        """Queue a square H.264 recording as a round Telegram video message."""
        from .video_notes import queue_video_note
        return await queue_video_note(self, peer, key, duration, reply_to, silent, thread_root, account, topic_id)

    async def api_pick_files(self, kind='any'):
        """Android: the system picker (the WebView cannot open one)."""
        if self.native_picker is None:
            raise LookupError('pick_files')
        future = self.loop.create_future()
        self.expect_external(300)

        def finished(result):
            self.external_until = time.monotonic() + 3
            self.loop.call_soon_threadsafe(lambda: future.done() or future.set_result(result))
        self.native_picker(kind, finished)
        return await future

    # -- API (called by the server on the worker loop) ----------------------------
    async def call(self, method, params):
        if self.locked and method not in UNLOCKED_METHODS:
            raise PermissionError('locked')
        if self.stage != 'ready':
            if method == 'chats' and not self._can_show_saved_chats():
                return []  # Wear OS can request the list before the saved session is checked.
            if method in ('archived', 'open', 'read', 'older', 'mark_read_chat'):
                raise PermissionError('Account unavailable')
            if (getattr(self, '_cached_session', None) is not None
                    and method not in UNLOCKED_METHODS and method not in STARTUP_METHODS):
                raise PermissionError('Account unavailable')
        handler = getattr(self, 'api_' + method.replace('.', '_'), None)
        if handler is None or not callable(handler):
            raise LookupError(method)
        if method in ('business_hours', 'business_location') or (method not in (
                'profile', 'contacts', 'profile_tab', 'contact_facts') and any(word in method for word in CHANGES_DETAILS)):
            self.forget_details()
        return await handler(**params)

    def forget_notification_chats(self, account=None, peer=None):
        forget = getattr(self, 'native_forget_notification_chats', None)
        if forget:
            try:
                forget(account, peer)
            except Exception as error:
                print('remove conversation shortcut:', type(error).__name__)

    async def api_take_notification_chat(self):
        icons = getattr(self, 'home_icons', None)
        if icons:
            home = icons.take()
            if home:
                return home
        take = getattr(self, 'native_take_notification_chat', None)
        if not take or self.locked or self.stage not in ('choose_account', 'ready'):
            return None
        route = take()
        if route and self.lock_record() is None and self.prefs.values.get('notify_preview', True):
            account, _, peer = str(route).rpartition(':')
            if account in self.accounts.identities and peer.removeprefix('-').isdigit():
                return {'account': account, 'peer': int(peer)}
        return None

    async def api_state(self, locale='', window_account=None):
        if locale and not self.locale:
            self.locale = locale
        return self.state_snapshot(window_account)

    async def api_launch_ready(self):
        ready = getattr(self, 'native_page_ready', None)
        if ready:
            self.native_page_ready = None
            ready()

    async def api_strings(self, keys=(), include_web=False):
        from tg_ascii.i18n import tr
        if include_web:
            from .strings import web_keys
            keys = dict.fromkeys((*web_keys(), *(key for key in keys if isinstance(key, str))))
        return {key: tr(key) for key in keys if isinstance(key, str)}

    async def api_languages(self):
        from .languages import choices
        return choices()

    # sign-in
    async def api_login_phone(self, phone):
        state = await self.accounts.request_code(phone)
        self.set_stage(state)
        return state

    async def api_login_code(self, code):
        state = await self.accounts.verify_code(code)
        self.after_login(state)
        return state

    async def api_login_signup_help(self):
        if self.stage != 'phone':
            return False
        self.set_stage('signup')
        return True

    async def api_login_back(self):
        if self.stage != 'signup':
            return False
        self.set_stage('phone')
        return True

    async def api_login_password(self, password):
        state = await self.accounts.verify_password(password)
        self.after_login(state)
        return state

    async def api_login_qr(self):
        if self.qr_task is not None and not self.qr_task.done():
            return 'qr'

        async def run():
            from tg_ascii.auth import error_message
            task = asyncio.current_task()

            def publish(url):
                if self.qr_task is not task:
                    return
                if self.system == 'Wear OS':
                    # The watch creates a PNG from the URL and has no web client.
                    self.emit('qr', {'url': url})
                else:
                    self.emit('qr', {'url': url, 'svg': qr_svg(url), 'matrix': qr_matrix(url)})

            try:
                state = await self.accounts.login_qr(publish)
            except asyncio.CancelledError:
                return
            except Exception as exc:
                if self.qr_task is task:
                    if self.system == 'Wear OS':
                        self.emit('qr', {'error': error_message(exc)})
                    else:
                        self.emit('toast', {'text': error_message(exc), 'kind': 'error'})
                return
            if self.qr_task is task:
                self.after_login(state)
        self.qr_task = self.loop.create_task(run())
        return 'qr'

    async def api_login_qr_cancel(self):
        if self.qr_task is not None:
            self.qr_task.cancel()
            self.qr_task = None
        return True

    async def api_retry(self):
        await self.connect()
        return self.stage

    # chats and messages
    async def api_tv_share(self, peer, account, topic_id=None, allow_replies=False, include_contact_card=False):
        from .tv import share_chat
        return await share_chat(self, peer, account, topic_id, allow_replies=allow_replies, include_contact_card=include_contact_card)

    async def api_tv_share_news(self, account, peer, id):
        from .tv import share_news
        return await share_news(self, account, peer, id)

    async def api_tv_disconnect(self):
        self.disconnect_tv()
        return True

    def disconnect_tv(self):
        self._tv_export_context = None
        self._tv_export_grants = {}
        self._tv_reply_chats = set()
        self._tv_notices = {}
        if getattr(self, 'tv_link', None):
            self.tv_link.disconnect()

    async def api_chats(self):
        if self.stage == 'ready' and self.backend is not None:
            # Newly mounted views ask for the same list. Explicit refreshes and
            # reconnection bypass this small window after a successful fetch.
            stamp = getattr(self, '_dialogs_loaded', None)
            if not stamp or stamp[:2] != (self.account, id(self.backend)) or time.monotonic() - stamp[2] >= 2:
                self.loop.create_task(self.refresh_chats())
        return self.visible_chat_rows()

    async def api_archived(self):
        return self.visible_chat_rows(archived=True)

    async def api_history_cached(self, account, peer):
        """Recover an already loaded main chat page after a dropped event without opening or reading it."""
        if (not account or account != self.account or self.locked or self.in_background
                or self.stage != 'ready' or type(peer) is not int or peer != self.open_peer
                or self.open_discussion is not None):
            return None
        messages = self.histories.get(peer)
        if messages is None or not messages and peer not in getattr(self, 'history_fresh', {}):
            return None
        return {'peer': peer, 'messages': self.peer_styles.rows(self, peer, messages),
                **self.translation_state(peer, messages)}

    async def api_open(self, peer, read=True, window=False, account=None):
        """Open a chat. read=False is the preview: nothing is marked as read.
        window=True: in its own system window, leaving the main window's chat."""
        self.check_active_account(account)
        if account is not None and (self.locked or self.in_background):
            raise PermissionError('The conversation is not visible.')
        if window:
            # A restored scene can precede the chat list. Resolve its group before reading mixed history.
            revision = self.window_revisions[peer] = object()
            try:
                forum = await self.floating_forum(peer, account) if account is not None else None
            finally:
                current = self.window_revisions.get(peer) is revision
                if current:
                    self.window_revisions.pop(peer)
            if not current:
                raise ValueError('The conversation changed.')
            self.window_peers.add(peer)
            self.window_discussions.pop(peer, None)
            if forum:
                return {'peer': peer, **forum}
        else:
            self.open_revision += 1
            self.open_peer = peer
            self.open_discussion = None
            self.discussion_messages.clear()
            self.preview = not read
        chat = next((item for item in self.chats if item.id == peer), None)
        if chat is not None and self.chat_json(chat)['forum']:
            if not window:
                self.open_peer = None
            return {'peer': peer, 'forum': True, 'chat': self.chat_json(chat)}
        if read:
            self.clear_notifications(peer)
        self.trim_histories(peer)
        cached = self.histories.get(peer)
        chat = next((item for item in self.chats if item.id == peer), None)
        # 5.1: where reading stopped, taken before this opening marks the chat as read.
        unread = self.open_unread(peer, chat, cached or ())
        if read and chat is not None and (chat.unread or chat.unread_mark):
            chat.unread, chat.unread_mark = 0, False
            # 5.1: in place. As «chat» (news), the apps moved a chat just read to the top of their lists, and it
            # jumped back to its real place with the next full list.
            self.emit('chat_patch', self.chat_json(chat, listed=True))
        if self.backend is not None:
            self.peer_styles.prepare(self)
            AIWriter._prepare_chat_style(self, peer)
            revision = self.open_revision
            if window and read:
                revision = self._pane_reads['window', peer] = object()
            load = self.reload_and_read(peer, source='window' if window else 'main',
                                        revision=revision) if read else self.refresh_history(peer)
            self.loop.create_task(load)
            self.loop.create_task(self.refresh_header(peer))
        elif self.stage == 'ready':
            # 5.0.1.1: opened before the account connected: read it once it is online.
            self.__dict__.setdefault('_history_waiting', set()).add(peer)
            # 5.1: meanwhile the header shows what is known (history_when_online asks for the real one).
            self.loop.create_task(self.refresh_header(peer))
        return {'peer': peer, 'messages': self.peer_styles.rows(self, peer, cached or []),
                'draft': self.draft_record(peer),
                'outbox': self.outbox_items(self.account, peer),
                **self.translation_state(peer, cached or ()),
                **unread, **self.open_send_rules(peer, chat),
                'chat': self.chat_json(chat) if chat is not None else None}

    def open_unread(self, peer, chat, messages):
        """5.1: ``unread`` (Telegram's count), ``read_inbox_max_id`` (the newest incoming message read; None when
        unknown) and ``first_unread`` (the first unread message's id when this page shows it, else None). The
        boundary is kept until the history read for this opening arrives, whose event repeats it with the
        newest page (unread_after_open)."""
        count = int(getattr(chat, 'unread', 0) or 0)
        inbox = getattr(self.backend, '__dict__', {}).get('read_inbox', {}).get(peer)
        pending = self.__dict__.setdefault('_open_unread', {})
        pending.pop(peer, None)
        openings = self.__dict__.setdefault('_unread_openings', {})
        openings.pop((self.account, peer), None)
        if count > 0:
            pending[peer] = (self.account, count, inbox)
            # 5.1: kept for api_unread after this opening marks the chat as read (which moves the mark).
            openings[self.account, peer] = (count, inbox)
            while len(openings) > 64:
                openings.pop(next(iter(openings)))
        return unread_json(messages, count, inbox)

    def unread_after_open(self, peer, messages):
        """5.1: the first history event after an opening with unread messages repeats where reading stopped,
        found in the page just read (the opening's answer may come from an older copy)."""
        pending = self.__dict__.get('_open_unread', {})
        entry = pending.get(peer)
        if entry is None or entry[0] != self.account:
            return {}
        pending.pop(peer, None)
        _, count, inbox = entry
        return unread_json(messages, count, inbox)

    async def learn_read_inbox(self, peer, backend):
        """5.1: an opening with unread messages whose read mark is not known (the chat was not in the list's last
        read) asks Telegram for it before this opening marks the chat as read, so api_unread can open there."""
        from tg_ascii.secret_chats import is_secret_peer
        pending = self.__dict__.get('_open_unread', {})
        entry = pending.get(peer)
        if entry is None or entry[0] != self.account or entry[2] is not None or is_secret_peer(peer):
            return
        account = self.account
        try:
            inbox = await shared_inbox(self, backend, peer, 10)
        except Exception:
            return
        if inbox is None or self.account != account or self.backend is not backend:
            return
        self.note_read_inbox(peer, inbox, backend)
        if pending.get(peer) is entry:
            pending[peer] = (account, entry[1], inbox)
        openings = self.__dict__.get('_unread_openings', {})
        if (account, peer) in openings and openings[account, peer][1] is None:
            openings[account, peer] = (openings[account, peer][0], inbox)

    async def api_unread(self, peer, account=None, limit=40):
        """5.1: the page where reading stopped, for an opening whose ``first_unread`` is null although
        ``unread`` > 0 (the unread messages begin before the newest page): up to 20 messages already read, then
        up to ``limit`` (40 by default, 100 at most) after them, oldest first. Answers ``{'messages', 'more'
        (newer ones follow: read on with ``newer``), 'unread', 'read_inbox_max_id', 'first_unread'}``. The chat's
        copy becomes this page, as with ``context``. Without a known mark the page is empty."""
        self.check_active_account(account)
        peer = int(peer)
        limit = max(1, min(int(limit), 100))
        owner, backend = self.account, self.backend
        if backend is None:
            raise ValueError('The active account changed.')
        chat = next((item for item in self.chats if item.id == peer), None)
        count, inbox = self.__dict__.get('_unread_openings', {}).get(
            (owner, peer), (int(getattr(chat, 'unread', 0) or 0), None))
        if inbox is None:
            inbox = getattr(backend, '__dict__', {}).get('read_inbox', {}).get(peer)
        from tg_ascii.secret_chats import is_secret_peer
        if inbox is None and not is_secret_peer(peer):
            inbox = await shared_inbox(self, backend, peer, 15)
            self.check_backend_context(owner, backend)
        if inbox is None:
            return {'messages': [], 'more': False, 'unread': count, 'read_inbox_max_id': None,
                    'first_unread': None, 'unread_above': False}

        async def page():
            before = await backend.older_messages(peer, inbox + 1) if inbox > 0 else []
            after = await newer_messages(backend, peer, inbox, limit + 1)
            return [*before[-20:], *after]
        messages = await self.history_page(peer, asyncio.wait_for(page(), 30))
        self.check_backend_context(owner, backend)
        messages = sorted({message.id: message for message in messages}.values(), key=lambda message: message.id)
        newer = [message for message in messages if message.id > inbox]
        more = len(newer) > limit
        if more:
            messages = [message for message in messages if message.id <= newer[limit - 1].id]
        self.histories[peer] = list(messages)
        first = first_unread(messages, max(1, count), inbox)
        if first is None and inbox == 0:  # nothing read yet: the page starts at the chat's beginning
            first = next((message.id for message in messages if not message.outgoing), None)
        return {'messages': self.peer_styles.rows(self, peer, messages), 'more': more,
                'unread': count, 'read_inbox_max_id': inbox, 'first_unread': first, 'unread_above': False,
                **self.translation_state(peer, messages)}

    def note_read_inbox(self, peer, maximum, backend=None):
        """5.1: this app read the chat up to ``maximum``: the next opening starts there."""
        backend = backend if backend is not None else self.backend
        if backend is None:
            return
        marks = backend.__dict__.setdefault('read_inbox', {})
        if maximum > (marks.get(peer) or 0):
            marks[peer] = maximum

    async def watch_reload(self, peer):
        """3.6: reload_and_read for the watch. Its answer does not wait for Telegram to mark the
        chat as read, and a chat with nothing new is not marked again on every refresh (the
        watch asks every 15 s while a chat is open)."""
        backend = self.backend
        failure = await self.refresh_history(peer)
        if backend is None or backend is not self.backend or self.locked or self.is_forum_chat(peer):
            return failure
        incoming = [m.id for m in self.histories.get(peer) or [] if not m.outgoing]
        if not incoming:
            return failure
        newest, key = max(incoming), (self.account, peer)
        marked = self.__dict__.setdefault('_watch_marked', {})
        if marked.get(key) == newest:
            return failure
        marked[key] = newest

        async def mark():
            try:
                await backend.mark_read(peer, newest)
            except Exception:
                if marked.get(key) == newest:
                    marked.pop(key)  # try again on the next refresh
        tasks = self.__dict__.setdefault('_watch_read_tasks', set())
        task = asyncio.get_running_loop().create_task(mark())
        tasks.add(task)
        task.add_done_callback(tasks.discard)
        return failure

    async def reload_and_read(self, peer, *, source='main', revision=None):
        """Loading can outlive a tab, including a close and reopen of the same peer."""
        backend, account = self.backend, self.account

        def visible():
            if self.locked or backend is None or backend is not self.backend or account != self.account:
                return False
            # Closing and restoring the same peer without read permission must
            # not revive a request that belonged to the previous pane.
            if source in ('floating', 'window') and revision is not None and self._pane_reads.get((source, peer)) is not revision:
                return False
            if source == 'floating':
                return peer in self.floating_peers
            if source == 'window':
                return peer in self.window_peers
            return revision is None or (revision == self.open_revision and peer == self.open_peer and not self.preview)

        if not visible():
            return
        # A dialog lookup for the unread boundary can take ten seconds. Let history
        # reach the views immediately, but never mark it read ahead of that lookup.
        _, failure = await asyncio.gather(self.learn_read_inbox(peer, backend), self.refresh_history(peer))
        if not visible() or self.in_background or self.is_forum_chat(peer):
            return failure
        history = self.histories.get(peer) or []
        incoming = [m.id for m in history if not m.outgoing]
        if incoming:
            try:
                await backend.mark_read(peer, max(incoming))
                self.note_read_inbox(peer, max(incoming), backend)
            except Exception:
                pass
        return failure

    async def api_close(self, peer=None, window=False, account=None):
        self.check_active_account(account)
        if window:
            self.window_peers.discard(peer)
            self._pane_reads.pop(('window', peer), None)
            self.window_revisions.pop(peer, None)
            self.window_discussions.pop(peer, None)
            self.trim_histories()
            return True
        if self.locked:
            raise PermissionError('locked')
        # Until the HTTP answer reaches the view it closes comments by
        # channel id. Afterwards it closes them by discussion group id.
        closing_thread = self.open_discussion is not None and peer in (None, self.open_discussion[1], self._discussion_source)
        pending = self._opening_thread
        if pending is not None and pending[0] == self.open_revision:
            # A late close of the previous chat can still clear that chat,
            # but must not invalidate a different destination loading now.
            invalidate = peer is None or peer == pending[1]
        else:
            invalidate = closing_thread or peer is None or peer == self.open_peer
        if invalidate:
            self.open_revision += 1
        if closing_thread:
            self._discussion_source = None
            self.open_discussion = None
            self.discussion_messages.clear()
        if self.open_peer == peer or peer is None:
            self.open_peer = None
            self.preview = False
        self.trim_histories()
        return True

    async def api_read(self, peer):
        """End a preview only while its conversation is still open."""
        if self.locked or (peer != self.open_peer and peer not in self.window_peers):
            return False
        if peer == self.open_peer:
            self.preview = False
        chat = next((item for item in self.chats if item.id == peer), None)
        if chat is not None and (chat.unread or chat.unread_mark):
            chat.unread, chat.unread_mark = 0, False
            self.emit('chat_patch', self.chat_json(chat, listed=True))
        history = self.histories.get(peer) or []
        incoming = [m.id for m in history if not m.outgoing]
        if incoming and self.backend is not None:
            from tg_ascii.pending_actions import Queued
            backend = self.backend
            result = await asyncio.wait_for(backend.mark_read(peer, max(incoming)), ACTION_TIMEOUT)
            self.note_read_inbox(peer, max(incoming), backend)
            return {'queued': isinstance(result, Queued)}
        return True

    def _reaction_count(self, peer, count):
        badges = self.dialog_badges()
        mentions, previous = badges.get(peer, (0, 0))
        if previous == count:
            return
        if count or mentions:
            badges[peer] = (mentions, count)
        else:
            badges.pop(peer, None)
        chat = next((item for item in self.chats if item.id == peer), None)
        if chat is not None:
            chat.unread_reactions = count
            self.emit('chat_patch', self.chat_json(chat, listed=True))

    async def api_unread_reactions(self, peer, action='next', ids=(), topic_id=None, account=None, window_peer=None):
        """A tap locates a message. Only a separate visibility acknowledgement reads it."""
        from tg_ascii.unread_reactions import action as apply
        self.check_active_account(account)
        owner, backend, peer = self.account, self.backend, int(peer)
        if backend is None or self.locked or getattr(self, 'in_background', False):
            raise PermissionError('Inactive')
        scope = (peer, topic_id)
        def messages():
            self.check_backend_context(owner, backend)
            if getattr(self, 'in_background', False):
                raise PermissionError('Inactive')
            if window_peer is not None:
                if window_peer != peer or peer not in self.window_peers:
                    raise ValueError('Window closed')
            if topic_id is not None:
                context, cache = self.discussion_view(window_peer)
                if context != (owner, peer, topic_id):
                    raise ValueError('Topic changed')
                return cache.values()
            if self.is_forum_chat(peer) or window_peer is None and (self.open_peer != peer or self.preview):
                raise ValueError('Chat changed')
            return self.histories.get(peer) or ()
        gate = backend.__dict__.setdefault('_reaction_gate', asyncio.Lock())
        async with gate:
            # A previous request may have kept this one waiting while the app locked.
            if self.locked or getattr(self, 'in_background', False):
                raise PermissionError('Inactive')
            cached = {m.id: m for m in messages()}
            counts = backend.__dict__.setdefault('_topic_reactions', {})
            total = self.dialog_badges().get(peer, (0, 0))[1]
            count = total if topic_id is None else counts.get(scope, 0)
            selected = backend.__dict__.setdefault('_reaction_targets', {})
            if action == 'seen':
                # Never turn arbitrary client IDs into a content acknowledgement.
                ids = list(dict.fromkeys(int(n) for n in ids))
                ids = [n for n in ids if n in cached and
                       (getattr(cached[n], 'unseen_reaction', False) or selected.get(scope) == n)]
            result = await apply(backend, peer, action, ids, topic_id, count, validate=messages)
            messages()  # The last acknowledgement can also outlive the chat.
            if result['id'] is not None:
                if len(selected) >= 64:
                    selected.pop(next(iter(selected)))
                selected[scope] = result['id']
            if action == 'all' or action == 'seen' and selected.get(scope) in ids or not result['count']:
                selected.pop(scope, None)
            if action in ('seen', 'all'):
                for msg in cached.values():
                    if action == 'all' or msg.id in ids:
                        msg.unseen_reaction = False
            now = self.dialog_badges().get(peer, (0, 0))[1]
            remaining = max(0, result['count'] + max(0, now - total))
            if topic_id is not None:
                counts[scope] = result['count']
                remember_topic_count(backend, scope, 'reactions', result['count'])
                self._reaction_count(peer, max(0, now + result['count'] - count))
            else:
                result['count'] = remaining
                self._reaction_count(peer, remaining)
            return result

    async def api_poll_votes(self, peer, action='next', ids=(), topic_id=None, account=None, window_peer=None,
                             include_message=False):
        from tg_ascii.unread_poll_votes import action as apply
        backend = self._tools_context(account)
        peer = int(peer)
        def active():
            self.check_backend_context(account, backend)
            if getattr(self, 'in_background', False):
                raise PermissionError('Inactive')
            if window_peer is not None and (window_peer != peer or peer not in self.window_peers):
                raise ValueError('Window closed')
            if topic_id is not None:
                if self.discussion_view(window_peer)[0] != (account, peer, topic_id) or not self.is_forum_chat(peer):
                    raise ValueError('Topic changed')
            elif self.is_forum_chat(peer) or window_peer is None and (self.open_peer != peer or self.preview):
                raise ValueError('Chat changed')
        async with backend.__dict__.setdefault('_poll_gate', asyncio.Lock()):
            active()
            chat = next((c for c in self.chats if c.id == peer), None)
            old = getattr(chat, 'unread_poll_votes', 0)
            counts = backend.__dict__.setdefault('_topic_votes', {})
            count = old if topic_id is None else counts.get((peer, topic_id), 0)
            result = await apply(backend, peer, action, ids, topic_id, count,
                                 include_message=include_message is True, validate=active)
            active()
            if 'message' in result:
                result['message'] = self._cloud_message(peer, result['message'], self._restricted_results((peer,)))
            if topic_id is not None:
                counts[(peer, topic_id)] = result['count']
                remember_topic_count(backend, (peer, topic_id), 'poll_votes', result['count'])
            if chat is not None:
                chat.unread_poll_votes = max(0, getattr(chat, 'unread_poll_votes', 0) + result['count'] - count)
                self.emit('chat_patch', self.chat_json(chat, listed=True))
            if not result['count']:
                messages = (self.discussion_view(window_peer)[1].values() if topic_id is not None
                            else self.histories.get(peer, ()))
                for message in messages:
                    if getattr(message, 'unread_poll_votes', False):
                        message.unread_poll_votes = False
            return result

    async def api_played(self, peer, id, account=None):
        """5.1: a voice or round message just started playing: its dot goes (an ``edit`` event with the message)
        and Telegram learns it was played, as its apps tell it. Only someone else's message has the dot."""
        self.check_active_account(account)
        peer, ident = int(peer), int(id)
        backend = self.backend
        found = [message for message in (self.histories.get(peer) or ()) if message.id == ident]
        discussion = self.open_discussion
        if discussion is not None and discussion[1] == peer and self.discussion_messages.get(ident) is not None:
            found.append(self.discussion_messages[ident])
        changed = [message for message in found if not message.outgoing and message_extras.mark_played(message)]
        for message in changed[:1]:
            self.emit('edit', {'peer': peer, 'message': self.peer_styles.rows(self, peer, [message])[0]})
        if not changed or backend is None:
            return {'played': bool(changed)}
        from tg_ascii.secret_chats import is_secret_peer
        if not is_secret_peer(peer):
            try:
                await mark_contents_read(backend, peer, ident)
                if backend is self.backend and any(getattr(m, 'unseen_mention', False) for m in changed):
                    for msg in found:
                        msg.unseen_mention = False
                    topic, _ = self.message_scope(peer, changed[0])
                    backend.__dict__.get('_mention_targets', {}).pop((peer, topic), None)
                    if topic:
                        counts = backend.__dict__.setdefault('_topic_mentions', {})
                        counts[peer, topic] = max(0, counts.get((peer, topic), 0) - 1)
                        remember_topic_count(backend, (peer, topic), 'mentions', counts[peer, topic])
                    self._mention_count(peer, max(0, self.dialog_badges().get(peer, (0, 0))[0] - 1))
                    return {'played': True, 'mention_count': counts[peer, topic] if topic else self.dialog_badges().get(peer, (0, 0))[0]}
            except Exception:
                pass  # the dot stays gone here; Telegram clears it with the next play elsewhere
        return {'played': True}

    async def api_older(self, peer, before, account=None):
        self.check_active_account(account)
        account, backend = self.account, self.backend
        messages = await self.history_page(peer, backend.older_messages(peer, before))
        if self.account != account or self.backend is not backend:
            raise ValueError('The active account changed.')
        history = self.histories.setdefault(peer, [])
        known = {item.id for item in history}
        additions = [m for m in messages if m.id not in known]
        history[:0] = additions
        if additions:
            self.record_history_change(peer, 'older', additions)
        return {'messages': self.peer_styles.rows(self, peer, messages), **self.translation_state(peer, messages)}

    async def api_newer(self, peer, after, account=None, limit=60):
        """5.1: the messages after ``after``, oldest first (at most ``limit``, 60 by default; 100 at most), to
        read forward from a message reached by a jump (``context``) or from the first unread one. Answers
        ``{'messages': [...], 'more': bool, ...}``; ``more`` is False once the page reaches the newest
        message. The chat's copy grows with them when it holds ``after``, so live messages follow on."""
        self.check_active_account(account)
        account, backend = self.account, self.backend
        peer, after = int(peer), int(after)
        limit = max(1, min(int(limit), 100))
        page = await self.history_page(peer, asyncio.wait_for(newer_messages(backend, peer, after, limit + 1), 30))
        if self.locked or self.account != account or self.backend is not backend:
            raise ValueError('The active account changed.')
        page = sorted((message for message in page if message.id > after), key=lambda message: message.id)
        more = len(page) > limit
        messages = page[:limit]
        history = self.histories.get(peer)
        if history is not None and any(item.id == after for item in history):
            known = {item.id for item in history}
            additions = [message for message in messages if message.id not in known]
            if additions:
                history.extend(additions)
                history.sort(key=lambda message: message.id)
        return {'messages': self.peer_styles.rows(self, peer, messages), 'more': more,
                **self.translation_state(peer, messages)}

    def check_active_account(self, account):
        if account is not None and account != self.account:
            raise ValueError('The active account changed.')

    def check_backend_context(self, account, backend):
        if self.locked or self.account != account or self.backend is not backend:
            raise ValueError('The active account changed.')

    def send_reply(self, peer, reply_to, thread_root, account):
        self.check_active_account(account)
        self.validate_thread_root(thread_root)
        return reply_to or thread_root

    @staticmethod
    def outgoing_format(text, spans, custom, emojis=(), keep_pre=False):
        """5.1: ``pre`` (a code block, its language as argument) is accepted too. It stays ``pre`` where this core
        builds the entities itself (``keep_pre``: edits); elsewhere it goes as ``code`` while the shared core cannot
        send code blocks."""
        from tg_ascii.message_tools import STYLES

        formats = []
        for span in spans or ():
            start, end, style = int(span[0]), int(span[1]), str(span[2])
            argument = str(span[3]) if len(span) > 3 and span[3] else ''
            if style == 'pre' and 0 <= start < end <= len(text):
                language = code_language(argument)
                formats.append([start, end, 'pre', language] if keep_pre or 'pre' in STYLES else [start, end, 'code', ''])
            elif style in STYLES and 0 <= start < end <= len(text):
                formats.append([start, end, style, argument])
        custom = [[int(start), int(end), int(ident), str(alt)] for start, end, ident, alt in custom]
        position = 0
        for ident, alt in emojis or ():
            at = text.find(str(alt), position)
            if at >= 0:
                custom.append([at, at + len(alt), int(ident), str(alt)])
                position = at + len(alt)
        if formats or custom:
            outgoing_entities(text, formats, custom)  # rejects overlaps now
        return formats, custom

    async def api_send(self, peer, text, reply_to=None, silent=False, schedule=None, spans=(), emojis=(), custom=(), account=None, thread_root=None, topic_id=None, preserve_draft=False):
        """spans: text formatting [[start, end, style, argument]] (bold, italic, underline,
        strike, spoiler, code, pre, link, quote, collapsed_quote); emojis: custom emoji [[id, alt]]."""
        from tg_ascii.outbox import Pending
        reply_to = self.send_reply(peer, reply_to, thread_root, account)
        if topic_id is not None:
            if int(topic_id) != thread_root:
                raise ValueError('The topic changed.')
            reply_to = None if reply_to == thread_root else reply_to
        text = str(text)
        if not text.strip():
            raise ValueError('empty')
        formats, custom = self.outgoing_format(text, spans, custom, emojis)
        item = Pending(account=self.account, peer=peer, text=text, reply_to=reply_to, silent=bool(silent),
                       thread_root=thread_root, topic_id=topic_id, schedule=scheduled_at(schedule), format_spans=formats, custom_spans=custom)
        AIWriter._enqueue_text(self, item)
        if preserve_draft is not True:
            self.set_draft(int(peer), '', thread_root)
        return {'key': item.key}

    # -- conversation extras -------------------------------------------------------
    def header_fallback(self, peer):
        """5.1: the header Telegram's answer would have replaced: what the chat list already knows of the chat
        (a person's last seen, «Bot», «Group», «Channel»), its «Join» bar and its last known sending rules,
        marked ``fallback``. Sent when the header cannot be read, so the header is never left empty."""
        from tg_ascii.i18n import tr
        chat = next((item for item in self.chats if item.id == peer), None)
        entity = getattr(chat, 'entity', None)
        seconds = bool(self.prefs and self.prefs.values.get('show_seconds'))
        status = ''
        try:
            from tg_ascii.telegram_actions import peer_activity
            status = peer_activity(entity, seconds) if entity is not None else ''
        except Exception:
            status = ''
        if not status and chat is not None:
            status = {'group': tr('Group'), 'channel': tr('Channel')}.get(chat.kind, '')
        can_join = False
        try:
            from tg_ascii.chat_capabilities import capabilities_for
            can_join = bool(entity is not None and capabilities_for(entity=entity).can_join)
        except Exception:
            pass
        rules = self.__dict__.get('_send_rules', {}).get((self.account, peer))
        if rules is None:
            try:
                rules = send_rules.rules(entity)
            except Exception:
                rules = {}
        rules = {**{'can_send': True, 'send_restriction': '', 'slow_mode': 0, 'slow_mode_until': 0}, **rules}
        return {'peer': peer, 'status': self.text(status or ''), 'can_join': can_join, **rules, 'fallback': True}

    async def refresh_header(self, peer):
        """Only the newest header query for this account and chat can publish. When the query fails, or there
        is no connection to ask, the header from what is known is sent instead (header_fallback)."""
        account, backend = self.account, self.backend
        if backend is None:
            if not self.locked and self.stage == 'ready':
                self.emit('header', self.header_fallback(peer))
            return
        requests = self.__dict__.setdefault('_header_requests', {})
        key, token = (account, peer), object()
        requests[key] = token
        try:
            header = await backend.chat_header(peer)
            if (self.account != account or self.backend is not backend or self.locked
                    or requests.get(key) is not token):
                return
            seconds = bool(self.prefs and self.prefs.values.get('show_seconds'))
            status = header.get('status', '')
            try:
                from tg_ascii.telegram_actions import peer_activity
                status = peer_activity(header.get('activity_entity'), seconds) or status
            except Exception:
                pass
            # 5.0.1: a group or channel the account is not in offers «Join» in place of the composer.
            can_join = False
            entity = header.get('activity_entity')
            try:
                from tg_ascii.chat_capabilities import capabilities_for
                can_join = bool(capabilities_for(entity=entity).can_join)
            except Exception:
                pass
            rules = await self.send_rules(peer, entity, backend)
            if (self.account != account or self.backend is not backend or self.locked
                    or requests.get(key) is not token):
                return
            # A slow-mode lookup may finish after another visit or account
            # has taken over. Commit permissions only after both checks.
            if rules:
                remembered = self.__dict__.setdefault('_send_rules', {})
                remembered[key] = {field: rules[field] for field in ('can_send', 'send_restriction', 'slow_mode')}
                while len(remembered) > 256:
                    remembered.pop(next(iter(remembered)))
            self.emit('header', {'peer': peer, 'status': self.text(status or ''), 'can_join': can_join, **rules})
        except Exception:
            if (self.account == account and self.backend is backend and not self.locked
                    and requests.get(key) is token):
                try:
                    self.emit('header', self.header_fallback(peer))
                except Exception:
                    pass
            return
        finally:
            if requests.get(key) is token:
                requests.pop(key, None)

    async def send_rules(self, peer, entity, backend):
        """5.1: can_send, send_restriction, slow_mode and slow_mode_until for the chat header (send_rules.py).
        A group in slow mode reads its full record for the seconds, once per opening; without it the
        composer stays as it is. Remembered for the next opening's answer, so the composer does not flicker."""
        full = None
        if entity is not None and send_rules.needs_full(entity):
            try:
                from telethon import functions, utils
                request = functions.channels.GetFullChannelRequest(utils.get_input_channel(entity))
                full = (await asyncio.wait_for(backend.client(request), 15)).full_chat
            except Exception:
                full = None
        try:
            rules = send_rules.rules(entity, full)
        except Exception:
            return {}
        return rules

    def open_send_rules(self, peer, chat):
        """5.1: the opening's answer: what the last header said, else what the chat's entity already tells."""
        remembered = self.__dict__.get('_send_rules', {}).get((self.account, peer))
        if remembered is not None:
            return dict(remembered)
        try:
            rules = send_rules.rules(getattr(chat, 'entity', None))
        except Exception:
            return {}
        return {key: rules[key] for key in ('can_send', 'send_restriction', 'slow_mode')}

    async def api_draft(self, peer, account, text, formats=(), custom=(), reply=None, files=(), thread_root=None,
                        window_peer=None, photo_quality=None):
        from tg_ascii.message_tools import STYLES, formatted_entities
        from tg_ascii.media_quality import validate_photo_quality
        photo_quality = validate_photo_quality(photo_quality)
        if account != self.account or self.stage != 'ready':
            raise ValueError('The active account changed.')
        peer = int(peer)
        if self.locked:
            # The native background callback may lock before the WebView's
            # final write arrives. Only its already-open composer may save.
            active = (self.discussion_view(window_peer)[0] == (account, peer, thread_root) if thread_root is not None
                      else peer == self.open_peer or peer in self.window_peers or peer in self.floating_peers)
            if not active:
                raise PermissionError('locked')
        text = str(text or '')
        if len(text) > 4096:
            raise ValueError('Draft exceeds 4096 characters.')
        # 5.1: a code block stays in the draft as inline code while the shared core cannot keep code blocks.
        formats = [(span[0], span[1], 'code', '') if len(span) > 2 and span[2] == 'pre' and 'pre' not in STYLES
                   else tuple(span) for span in formats]
        custom = [(start, end, int(ident), alt) for start, end, ident, alt in custom]
        formatted_entities(text, formats, custom)
        paths = [str(self.staged(key)) for key in files[:self.MAX_ATTACHMENTS]]
        record = {'text': text, 'formats': formats, 'custom': custom, 'reply': reply, 'files': paths}
        if photo_quality is not None:
            record['photo_quality'] = photo_quality
        self.set_draft(peer, record, thread_root)
        return True

    def load_drafts(self):
        account = self.account
        if account in self.loaded_draft_accounts:
            return
        # Import the earlier mobile text-only format once, retaining its
        # original file so an interrupted migration can be retried.
        source = self.root / 'mobile' / f'drafts-{account}.json'
        if account not in self.draft_store.records:
            try:
                records = json.loads(source.read_text('utf-8'))
            except (OSError, ValueError):
                records = {}
            if isinstance(records, dict):
                for peer, record in records.items():
                    try:
                        peer = int(peer)
                    except (TypeError, ValueError):
                        continue
                    if isinstance(record, dict) and isinstance(record.get('text'), str):
                        self.draft_store.put(account, peer, {'text': record['text']}, pending=True)
                self.draft_store.flush()
                if source.is_file():
                    source.replace(source.with_suffix('.migrated.json'))
        self.loaded_draft_accounts.add(account)

    @staticmethod
    def validate_thread_root(thread_root):
        if thread_root is not None and (type(thread_root) is not int or not 0 < thread_root < 2**31):
            raise ValueError('Invalid discussion thread.')

    def draft_location(self, peer, thread_root):
        if thread_root is None:
            return self.account, peer
        self.validate_thread_root(thread_root)
        forum = f'forum:{self.account}:{peer}'
        if self.is_forum_chat(peer) or self.draft_store.get(forum, thread_root) is not None:
            return forum, thread_root
        return f'discussion:{self.account}:{peer}', thread_root

    def _thread_record(self, peer, thread_root):
        owner, key = self.draft_location(peer, thread_root)
        result = self.draft_store.get(owner, key)
        if result is None and thread_root is not None and owner.startswith('forum:'):
            # 5.3 stored these locally. Keep a private draft until its first real edit.
            result = self.draft_store.get(f'discussion:{self.account}:{peer}', key)
        return result or {}

    def draft_record(self, peer, thread_root=None):
        from tg_ascii.secret_chats import is_secret_peer
        if is_secret_peer(peer):
            record = self.secret_draft(peer)
        else:
            record = self._thread_record(peer, thread_root)
        files = []
        for value in record.get('files', ()):
            try:
                path = self.staged(Path(value).name)
                files.append({'key': path.name, 'name': path.name.partition('-')[2] or path.name,
                              'size': path.stat().st_size})
            except (OSError, ValueError):
                continue
        return {'text': record.get('text', ''), 'formats': record.get('formats', []),
                'custom': [[start, end, str(ident), alt] for start, end, ident, alt in record.get('custom', ())],
                'reply': record.get('reply'), 'files': files,
                **({'unsupported': True} if thread_root is not None and
                   (peer, thread_root) in getattr(self.backend, '_protected_drafts', ()) else {}),
                **({'photo_quality': record['photo_quality']} if record.get('photo_quality') else {})}

    def secret_draft(self, peer):
        from tg_ascii.secret_chats import secret_chat_id

        current = self.__dict__.get('_secret_drafts', {}).get((self.account, int(peer)), {})
        manager = getattr(self.backend, 'secret_chats', None)
        if manager is None:
            return current
        session = manager.sessions.get(secret_chat_id(peer))
        if session is None or session.state == 'discarded':
            return {}
        return current or manager.local_draft(peer)

    def emit_draft(self, peer, thread_root=None):
        if thread_root is not None:
            self.emit('draft', {'account': self.account, 'peer': peer, 'thread_root': thread_root,
                                'record': self.draft_record(peer, thread_root)})
            return
        self.emit('draft', {'account': self.account, 'peer': peer, 'record': self.draft_record(peer)})
        chat = next((item for item in self.chats if item.id == peer), None)
        if chat is not None:
            # 5.1: a draft changes the row, not its place (the list here does not move it either).
            self.emit('chat_patch', self.chat_json(chat, listed=True))

    def set_draft(self, peer, record, thread_root=None):
        from tg_ascii.secret_chats import is_secret_peer
        if isinstance(record, str):
            record = {'text': record}
        if is_secret_peer(peer):
            store = self.__dict__.setdefault('_secret_drafts', {})
            key_pair = (self.account, int(peer))
            previous = self.secret_draft(peer)
            record = record or {}
            manager = getattr(self.backend, 'secret_chats', None)
            if manager is not None and record != previous:
                manager.save_local_draft(peer, record)
            if not (record.get('text') or record.get('files') or record.get('reply')):
                store.pop(key_pair, None)
            else:
                store[key_pair] = dict(record)
            if record != previous:
                self.emit_draft(peer)
            return
        owner, key = self.draft_location(peer, thread_root)
        previous = self.draft_store.get(owner, key)
        topic = thread_root is not None and owner.startswith('forum:')
        if topic and previous is None:
            legacy = f'discussion:{self.account}:{peer}'
            old = self.draft_store.get(legacy, key)
            if old:
                from tg_ascii.drafts import draft_content, valid_record
                if draft_content(old) == draft_content(valid_record(record)) and old['files'] == record.get('files', []):
                    return
                self.draft_store.put(owner, key, old, pending=False)
                self.draft_store.remove(legacy, key)
        self.draft_store.put(owner, key, record, pending=None if topic or thread_root is None else False)
        # A failed disk write leaves the new record in memory. An identical
        # retry must finish persisting it before the composer can close.
        self.draft_store.flush()
        current = self.draft_store.get(owner, key)
        if current != previous or (current and current['pending']):
            self.emit_draft(peer, thread_root)
            if thread_root is None or topic:
                self.schedule_draft_sync()

    def receive_draft(self, peer, remote, thread_root=None, *, defer_flush=False):
        account, key = self.account, peer
        protection_changed = False
        if thread_root is not None:
            account, key = f'forum:{self.account}:{peer}', thread_root
            # A protected document may have no editable text. Notify open
            # composers on both transitions without discarding local input.
            known = self.backend.__dict__.setdefault('_notified_protected_topics', set())
            scope = (peer, thread_root)
            protected = bool(remote.get('unsupported'))
            protection_changed = protected != (scope in known)
            if protected:
                known.add(scope)
            else:
                known.discard(scope)
        current = self.draft_store.get(account, key)
        if ((thread_root is not None and not current and self.draft_store.get(f'discussion:{self.account}:{peer}', key))
                or (current and current['pending']) or remote.get('unsupported')):
            if protection_changed:
                self.emit_draft(peer, thread_root)
            return
        record = {**remote, 'files': current['files'] if current else []}
        if current and current.get('photo_quality'):
            record['photo_quality'] = current['photo_quality']
        if not current and not remote.get('text') and not remote.get('reply'):
            if protection_changed:
                self.emit_draft(peer, thread_root)
            return
        self.draft_store.put(account, key, record, pending=False)
        changed = self.draft_store.get(account, key) != current
        if changed and not defer_flush:
            self.draft_store.flush()
        if changed or protection_changed:
            self.emit_draft(peer, thread_root)
        return changed

    def draft_scopes(self, account, pending=False):
        prefix = f'forum:{account}:'
        records = self.draft_store.pending_records() if pending else self.draft_store.records
        for owner, rows in records.items():
            if owner == account:
                for key in rows:
                    yield int(key), owner, int(key)
            elif owner.startswith(prefix) and owner[len(prefix):].lstrip('-').isdigit():
                peer = int(owner[len(prefix):])
                for key in rows:
                    yield (peer, int(key)), owner, int(key)

    def schedule_draft_sync(self, *, pull=False):
        account, backend = self.account, self.backend
        if backend is None:
            return
        if pull:
            key = (account, id(backend))
            task = self.draft_pull_jobs.get(key)
            if task is None or task.done():
                task = self.loop.create_task(self.sync_drafts(account, backend, pull=True))
                self.draft_pull_jobs[key] = task

                def finished(result):
                    if self.draft_pull_jobs.get(key) is result:
                        self.draft_pull_jobs.pop(key, None)
                    if not result.cancelled():
                        result.exception()
                task.add_done_callback(finished)
        elif account not in self.draft_jobs:
            async def delayed():
                await asyncio.sleep(0.6)
                self.draft_jobs.pop(account, None)
                await self.sync_drafts(account, backend)
            self.draft_jobs[account] = self.loop.create_task(delayed())

    async def sync_drafts(self, account, backend, *, pull=False):
        from tg_ascii.drafts import PERMANENT_DRAFT_ERRORS
        lock = self.draft_sync_locks.setdefault(account, asyncio.Lock())
        async with lock:
            def connected():
                return backend is not None and getattr(self.accounts.services.get(account), 'backend', None) is backend

            if not connected():
                return
            if pull:
                versions = dict(getattr(backend, '_draft_versions', {}))
                try:
                    cloud = await backend.fetch_drafts()
                except Exception:
                    return
                if account == self.account and backend is self.backend:
                    peers = set(cloud) | {scope for scope, _, _ in self.draft_scopes(account)}
                    peers.update(getattr(backend, '_notified_protected_topics', ()))
                    dirty = False
                    for scope in peers:
                        if versions.get(scope, 0) != getattr(backend, '_draft_versions', {}).get(scope, 0):
                            continue
                        peer, topic = scope if isinstance(scope, tuple) else (scope, None)
                        if self.receive_draft(peer, cloud.get(scope, {}), topic, defer_flush=True):
                            dirty = True
                    if dirty:
                        await asyncio.to_thread(self.draft_store.flush)
            dirty = False
            try:
                for scope, owner, key in self.draft_scopes(account, pending=True):
                    if not connected():
                        break
                    if scope in getattr(backend, '_protected_drafts', ()):
                        continue
                    record = self.draft_store.get(owner, key)
                    if not record or not record['pending'] or record['unsupported']:
                        continue
                    peer, options = (scope[0], {'topic_id': scope[1]}) if isinstance(scope, tuple) else (scope, {})
                    try:
                        await backend.save_draft(peer, record['text'], record['formats'], record['custom'], record['reply'], **options)
                    except PERMANENT_DRAFT_ERRORS:
                        continue
                    except Exception:
                        break
                    if not connected():
                        break
                    self.draft_store.mark_synced(owner, key, record)
                    dirty = True
            finally:
                # A single durable snapshot, even after a later network failure.
                if dirty:
                    await asyncio.to_thread(self.draft_store.flush)

    async def api_typing(self, peer):
        if self.locked or self.in_background:
            return False
        if not ((self.open_peer == peer and not self.preview) or peer in self.window_peers
                or peer in self.floating_peers or any(context and context[:2] == (self.account, peer)
                                                     for context, _ in self.active_discussions())):
            return False
        backend = self.backend
        if backend is not None:
            try:
                await asyncio.wait_for(backend.typing(peer, True), 10)
            except Exception:
                pass
        return True

    # -- folders, search, contacts, profile -------------------------------------------
    async def api_folders(self, refresh=True, account=None):
        """Telegram chat folders and which chats each one shows (refresh asks
        Telegram again; otherwise the last folders are matched to the list)."""
        from telethon import utils
        from tg_ascii.telegram_features import compile_folder, in_chat_list
        self.check_active_account(account)
        owner, backend = self.account, self.backend
        if refresh and backend is not None and hasattr(backend, 'folders'):
            # A cache miss is still a local result. Only explicit refreshes go to Telegram.
            # Coalesce simultaneous refreshes from the list and any additional windows.
            flights = self.__dict__.setdefault('_folder_reads', {})
            key = owner, id(backend)
            request = flights.get(key)
            if request is None or request.done():
                async def fetch():
                    try:
                        return await asyncio.wait_for(backend.folders(), 30)
                    except Exception:
                        return None
                    finally:
                        if flights.get(key) is asyncio.current_task():
                            flights.pop(key, None)
                request = flights[key] = asyncio.create_task(fetch())
            records = await asyncio.shield(request)
            if self.account != owner or self.backend is not backend:
                raise ValueError('The active account changed.')
            if records is not None and records != self.folder_records:
                self.folder_records = records
                if getattr(self, 'stage', None) == 'ready' and hasattr(self, 'loop'):
                    self.schedule_save()
        from .folder_editor import RULES
        result = []
        order = getattr(backend, 'folder_order', None) or []
        known = {item.id for item in self.folder_records}
        all_index = sum(i in known for i in order[:order.index(0)]) if 0 in order else 0
        for folder in self.folder_records:
            compiled = compile_folder(folder)
            raw = getattr(folder, 'title', '')
            title = getattr(raw, 'text', raw) or ''
            members = [chat for chat in self.chats if in_chat_list(chat, folder, compiled)]
            ids = [chat.id for chat in members]
            shareable = (bool(folder.include_peers or folder.pinned_peers)
                         and not getattr(folder, 'exclude_peers', None)
                         and not any(getattr(folder, flag, False) for flag in RULES))
            result.append({'id': folder.id, 'title': self.text(str(title)), 'chats': ids,
                           'all_chats': all_index, 'can_share': shareable,
                           'exclude_read': bool(getattr(folder, 'exclude_read', False)),
                           'muted_all': bool(members) and all(getattr(chat, 'muted', False) for chat in members),
                           'unread_count': sum(bool(getattr(chat, 'unread', 0) or getattr(chat, 'unread_mark', False))
                                               for chat in members),
                           'pins': [utils.get_peer_id(p) for p in getattr(folder, 'pinned_peers', ())],
                           # Custom emoji in the folder name (Telegram's TextWithEntities).
                           'emojis': custom_emoji_spans(str(title), getattr(raw, 'entities', None)),
                           'still': bool(getattr(folder, 'title_noanimate', False)),
                           # 4.0.1: the folder's tag colour (0-6, Telegram's peer colours), or None.
                           'color': getattr(folder, 'color', None),
                           # 4.2: its icon and whether it is a shared folder (a chat folder link).
                           'icon': getattr(folder, 'emoticon', None) or '',
                           'shared': type(folder).__name__ == 'DialogFilterChatlist'})
        return result

    async def api_recent_searches(self, account, scope, query=None, clear=False):
        from tg_ascii.recent_searches import RecentSearches
        from tg_ascii.secret_chats import is_secret_peer
        self.check_active_account(account)
        scope = str(scope)
        if not scope or len(scope) > 100:
            raise ValueError('Invalid search scope')
        if scope.startswith('messages:') and is_secret_peer(int(scope.split(':')[1])):
            return []
        history = RecentSearches(self.root)
        if clear:
            return history.clear(account, scope)
        return history.list(account, scope) if query is None else history.remember(account, scope, query)

    async def api_frequent_peers(self, account):
        from tg_ascii.recent_searches import frequent_peers
        self.check_active_account(account)
        stamp, peers = self.__dict__.get('_frequent_peers', {}).get(account, (0, []))
        if stamp and time.monotonic() - stamp < 300:
            return peers
        backend = self.backend
        if self.connection != 'online' or backend is None:
            return peers
        peers = await asyncio.wait_for(frequent_peers(backend), 6)
        self.check_active_account(account)
        self.__dict__.setdefault('_frequent_peers', {})[account] = (time.monotonic(), peers)
        return peers

    async def api_search_global(self, query):
        """Public chats and people (contacts.search) and messages from every chat."""
        backend = self.backend
        query = str(query or '').strip()
        if backend is None or len(query) < 2:
            return {'chats': [], 'messages': []}
        chats = await self._global_chats(backend, query)
        messages = []
        try:
            found, _more = await asyncio.wait_for(backend.global_messages(query), 30)
            for peer, name, message in found[:40]:
                messages.append({'peer': peer, 'name': self.text(name), 'message': self.message_json(message)})
        except Exception:
            pass
        return {'chats': chats, 'messages': messages}

    async def _global_chats(self, backend, query):
        chats = []
        try:
            for chat in (await asyncio.wait_for(backend.search_public(query), 30))[:30]:
                chats.append({'id': chat.id, 'name': self.text(chat.name), 'kind': chat.kind,
                              **name_art(chat.name, getattr(chat, 'entity', None)),
                              **self.peer_styles.entity(getattr(chat, 'entity', None)),
                              'emoji_status': emoji_status_id(getattr(chat, 'entity', None)),
                              'emoji_status_until': emoji_status_expiry(getattr(getattr(chat, 'entity', None), 'emoji_status', None)),
                              'unread': 0, 'pinned': False, 'muted': False, 'archived': False,
                              'unread_mark': False, 'preview': '', 'out': False, 'date': None})
        except Exception:
            pass
        return chats

    async def api_contacts(self):
        cached = self.cached_detail('contacts')
        if cached is not None:
            return cached
        return await self._load_detail('contacts', self._contacts)

    async def _contacts(self):
        from telethon import utils
        users = await asyncio.wait_for(self.backend.contacts(), 30)
        seconds = bool(self.prefs and self.prefs.values.get('show_seconds'))
        from tg_ascii.telegram_actions import peer_activity
        result = []
        for user in users:
            if getattr(user, 'deleted', False):
                continue
            try:
                status = peer_activity(user, seconds)
            except Exception:
                status = ''
            result.append({'id': user.id, 'name': self.text(utils.get_display_name(user) or str(user.id)),
                           'first': getattr(user, 'first_name', '') or '', 'last': getattr(user, 'last_name', '') or '',
                           'phone': getattr(user, 'phone', '') or '',
                           'username': getattr(user, 'username', '') or '', 'status': self.text(status or ''),
                           'emoji_status': emoji_status_id(user),
                           'emoji_status_until': emoji_status_expiry(getattr(user, 'emoji_status', None)),
                           **name_art(utils.get_display_name(user), user), **self.peer_styles.entity(user),
                           'kind': 'bot' if getattr(user, 'bot', False) else 'user'})
        result.sort(key=lambda item: item['name'].casefold())
        return result

    async def api_saved_messages(self):
        me = await asyncio.wait_for(self.backend.client.get_me(), 20)
        return {'id': me.id}

    async def api_resolve(self, value):
        chat = await asyncio.wait_for(self.backend.resolve_chat(str(value)), 30)
        return self.chat_json(chat)

    async def api_contact_facts(self, account, peer):
        """Read optional contact-card facts for the account that opened the card."""
        from tg_ascii.contact_facts import contact_facts
        backend = self.backend
        self.check_backend_context(account, backend)
        if not backend or not getattr(backend, 'client', None):
            return {}
        facts = await contact_facts(backend.client, int(peer), getattr(backend, 'secret_chats', None))
        self.check_backend_context(account, backend)
        return facts

    async def api_profile(self, peer):
        cached = self.cached_detail(('profile', peer))
        if cached is not None:
            return {**cached, 'card': self.local_card()} if 'card' in cached else cached
        return await self._load_detail(('profile', peer), lambda: self._profile(peer))

    def local_card(self):
        from tg_ascii.contact_appearance import validated_contact
        values = self.prefs.values if self.prefs else {}
        card = validated_contact(values)
        look = self.stored_appearance()
        stops = color_stops.validated(look.get('color_stops'), color_stops.CONTACT)
        if stops:
            card['color_stops'] = stops
            ui = look.get('presentation')
            if not isinstance(ui, dict):
                ui = {}
            card['animate_color_stops'] = ui.get('animate_color_stops') is True
            card['color_motion_exceptions'] = color_stops.motion_exceptions(ui.get('color_motion_exceptions'))
        return card

    async def _profile(self, peer):
        account, backend = self.account, self.backend
        self.peer_styles.prepare(self)
        from tg_ascii.capability_cache import cached_stats
        previous_stats = cached_stats(backend, peer)
        data = await asyncio.wait_for(backend.profile(peer), 30)
        if self.account != account or self.backend is not backend:
            raise ValueError('The active account changed.')
        seconds = bool(self.prefs and self.prefs.values.get('show_seconds'))
        status = ''
        try:
            from tg_ascii.telegram_actions import peer_activity
            status = peer_activity(data.get('entity'), seconds)
        except Exception:
            status = ''
        chat = next((item for item in self.chats if item.id == peer), None)
        if chat is not None and previous_stats != cached_stats(backend, peer):
            self.patch_chat(peer)
        members = data.get('members_count')
        can_join = can_leave = False
        try:
            from tg_ascii.chat_capabilities import capabilities_for
            caps = capabilities_for(entity=data.get('entity'))
            can_join, can_leave = bool(caps.can_join), bool(caps.can_leave)
        except Exception:
            pass
        usernames = [name for name in data.get('usernames') or [] if name]
        banner = await self.profile_banner(data.get('profile_color', getattr(data.get('entity'), 'profile_color', None)))
        if self.account != account or self.backend is not backend:
            raise ValueError('The active account changed.')
        about = data.get('about') or ''
        about_text = getattr(about, 'text', about)
        return {'id': peer, 'name': self.text(data.get('name', '')), 'usernames': usernames,
                **name_art(data.get('name'), data.get('entity')), **self.peer_styles.entity(data.get('entity'), data),
                'emoji_status_until': emoji_status_expiry(getattr(data.get('entity'), 'emoji_status', None)),
                'about_emojis': custom_emoji_spans(about_text, getattr(about, 'entities', None)
                                                  or data.get('about_entities'), limit=200),
                'card': self.local_card(),
                'bot_verification_icon': verification_icon(data.get('entity')),
                'emoji_status': emoji_status_id(data.get('entity')),
                'phone': data.get('phone', '') or '', 'about': self.text(about_text),
                'status': self.text(status or ''), 'members': members if isinstance(members, int) else None,
                'common': data.get('common_chats_count') or 0, 'link': data.get('invite_link') or '',
                'muted': bool(chat.muted) if chat else False, 'kind': data.get('kind') or (chat.kind if chat else ''),
                'is_self': bool(data.get('is_self')), 'contact': bool(data.get('contact')),
                'forum': bool(data.get('forum')), 'creator': bool(data.get('creator')),
                'member': data.get('member', True) is not False, 'blocked': bool(data.get('blocked')),
                'first': data.get('first_name', '') or '', 'last': data.get('last_name', '') or '',
                # Desktop contact card: Telegram ID, birthday, badges, note, admins/online.
                'telegram_id': data.get('id') if data.get('is_user') else None,
                'birthday': birthday_text(data.get('birthday')), 'bot': bool(data.get('bot')),
                'bot_username': public_bot_username(data.get('entity')) if getattr(data.get('entity'), 'bot_has_main_app', False) else None,
                'bot_has_main_app': bool(getattr(data.get('entity'), 'bot_has_main_app', False)),
                'bot_active_users': getattr(data.get('entity'), 'bot_active_users', None),
                # 4.0: when they joined Telegram, the month Telegram sent or an estimate from the ID.
                'joined': joined_telegram(data),
                'mutual_contact': data.get('mutual_contact'),
                'premium': bool(data.get('premium')), 'verified': bool(data.get('verified')),
                'scam': bool(data.get('scam')), 'fake': bool(data.get('fake')), 'deleted': bool(data.get('deleted')),
                'note': self.text(data.get('note') or ''), 'online': data.get('online_count') or 0,
                'admins': data.get('admins_count') or 0, 'can_leave': can_leave, 'can_join': can_join,
                'personal_photo': bool(data.get('personal_photo')), 'has_photo': data.get('photo_id') is not None,
                'photo_id': str(data['photo_id']) if data.get('photo_id') else None,
                # Group / channel management: what this account may change (desktop: profile settings).
                'rights': {key: bool(data.get(key)) for key in ('can_edit_info', 'can_change_username', 'can_set_ttl', 'can_ban',
                                                                 'can_manage_reactions', 'can_invite', 'can_view_members', 'can_view_stats')},
                'add_admins': bool(getattr(data.get('entity'), 'creator', False) or getattr(getattr(data.get('entity'), 'admin_rights', None), 'add_admins', False)),
                'creator': bool(getattr(data.get('entity'), 'creator', False)),
                'can_add_members': bool(data.get('can_invite') or (
                    data.get('kind') == 'group' and data.get('member')
                    and not getattr(data.get('default_banned_rights'), 'invite_users', False))),
                'can_link_discussion': data.get('kind') == 'channel' and bool(data.get('can_edit_info')),
                'is_channel': bool(data.get('is_channel')), 'ttl': int(data.get('ttl_period') or 0),
                'slowmode': int(data.get('slowmode_seconds') or 0), 'linked_chat': data.get('linked_chat_id') or None,
                'permissions': default_permissions(data.get('default_banned_rights')),
                'reactions': {'ChatReactionsNone': 'none', 'ChatReactionsSome': 'some'}.get(
                    type(data.get('available_reactions')).__name__, 'all'),
                'share_link': share_link(data, usernames),
                # Header band (desktop contact card): Telegram profile colour and its emoji pattern.
                'banner': banner, **self.profile_public_details(data),
                'contact_kind': 'contact' if data.get('contact') else 'user' if data.get('is_user') else data.get('kind'),
                'is_secret': bool(data.get('is_secret')),
                'secret': data.get('secret'),
                'user_id': data.get('user_id')}

    def profile_public_details(self, data):
        from telethon import types, utils

        def channel_peer(ident):
            return utils.get_peer_id(types.PeerChannel(ident)) if type(ident) is int and ident > 0 else None

        hours = data.get('work_hours')
        schedule = [[span.start_minute, span.end_minute] for span in getattr(hours, 'weekly_open', ()) or ()]
        intro = data.get('business_intro')
        sticker = getattr(intro, 'sticker', None)
        if isinstance(sticker, types.Document):
            self.remember_documents([sticker])
        verification = data.get('bot_verification')
        music = data.get('saved_music')
        songs = self.remember_music(self.account, self.backend, [music]) if music else []
        return {
            'saved_music': songs[0] if songs else None,
            'address': self.text(getattr(data.get('location'), 'address', '') or ''),
            'work_hours': {'timezone': hours.timezone_id, 'periods': schedule} if hours and schedule else None,
            'linked_peer': channel_peer(data.get('linked_chat_id')),
            'personal_channel': channel_peer(data.get('personal_channel_id')),
            'personal_channel_message': data.get('personal_channel_message'),
            'business_intro': {'title': self.text(intro.title), 'description': self.text(intro.description),
                               'sticker': str(sticker.id) if isinstance(sticker, types.Document) else None} if intro else None,
            'bot_verification': {'icon': str(verification.icon), 'description': self.text(verification.description)} if verification else None,
            'phone_calls_available': data.get('phone_calls_private') is not True and data.get('phone_calls_available') is not False,
            'video_calls_available': data.get('phone_calls_private') is not True and data.get('video_calls_available') is not False,
        }

    async def api_personal_channel_preview(self, peer, id):
        from telethon import errors, types, utils

        peer, ident = int(peer), int(id)
        if utils.resolve_id(peer)[1] is not types.PeerChannel or ident <= 0:
            raise ValueError('Invalid channel message.')
        account, backend = self.account, self.backend
        try:
            raw = await asyncio.wait_for(backend.checked_message(peer, ident), 12)
        except (errors.RPCError, ValueError, TimeoutError):
            return None
        if self.account != account or self.backend is not backend:
            return None
        message = backend.message(raw)
        summary = ' '.join(preview_text(message).split())[:180]
        return {'text': self.text(summary), 'emojis': [[str(value), alt] for value, alt in (message.custom_emojis or ())][:24]}

    async def api_contact_card_appearance(self, account, changes=None):
        from tg_ascii.contact_appearance import CONTACT_DEFAULTS, validated_contact
        if self.account != account or not self.prefs:
            raise ValueError('The active account changed.')
        current = validated_contact(self.prefs.values)
        look = self.appearance()
        if changes is not None:
            if not isinstance(changes, dict) or changes.keys() - CONTACT_DEFAULTS.keys() - {'color_stops', 'color_motion_exceptions'}:
                raise ValueError('Invalid contact card settings.')
            updated = {**current, **changes}
            patch = updated.pop('color_stops', {})
            if 'color_motion_exceptions' in updated:
                ui = look['presentation']
                previous = color_stops.motion_exceptions(ui.get('color_motion_exceptions'), color_stops.FIELDS)
                card = color_stops.motion_exceptions(updated.pop('color_motion_exceptions'), color_stops.CONTACT)
                ui['color_motion_exceptions'] = color_stops.motion_exceptions(previous + ',' + card)
            updated.update(color_stops.edit(look, patch, contacts=True))
            if validated_contact(updated) != updated:
                raise ValueError('Invalid contact card settings.')
            self.prefs.save(updated)
            color_stops.reconcile(look, self.prefs.values)
            if patch or 'color_motion_exceptions' in changes or look['color_stops'] != self.stored_appearance().get('color_stops', {}):
                self.save_appearance(look)
            current = updated
        return {'values': current, 'defaults': CONTACT_DEFAULTS,
                'color_motion_exceptions': look['presentation'].get('color_motion_exceptions', ''),
                'animate_color_stops': look['presentation'].get('animate_color_stops', False),
                'color_stops': color_stops.validated(look['color_stops'], color_stops.CONTACT)}

    async def profile_banner(self, color):
        """Colours (#rrggbb) and pattern emoji of a profile colour, for this theme."""
        ident = getattr(color, 'color', None)
        pattern = getattr(color, 'background_emoji_id', None)
        if ident is None and not pattern:
            return None
        colors = []
        if ident is not None:
            theme = self.prefs.values.get('theme') if self.prefs else 'dark'
            dark = theme != 'light'
            if self.native_interface_enabled():
                # No per-profile round trip. A late peer_palettes event fills the native card.
                if theme == 'system':
                    dark = getattr(self, 'system_theme', 'dark') != 'light'
                entry = self.peer_styles.profiles.get(ident, {})
                return {'colors': entry.get('profile_dark' if dark else 'profile_light', []),
                        'pattern': str(pattern) if pattern else None}
            cache = self.__dict__.setdefault('_banner_palettes', {})
            if (ident, dark) not in cache:
                try:
                    cache[(ident, dark)] = await asyncio.wait_for(self.backend.profile_palette(int(ident), dark), 15)
                except Exception:
                    cache[(ident, dark)] = []
            colors = ['#%06x' % (int(value) & 0xFFFFFF) for value in cache[(ident, dark)]][:3]
        return {'colors': colors, 'pattern': str(pattern) if pattern else None}

    async def api_profile_tab(self, peer, kind, offset=0):
        """Profile tabs (desktop: profile_tabs): pinned stories, gifts, profile
        music and similar channels, a page at a time."""
        from telethon import utils
        backend, peer = self.backend, int(peer)
        if kind == 'similar':
            chats = await asyncio.wait_for(backend.similar_channels(peer), 30)
            return {'items': [{'id': chat.id, 'name': self.text(chat.name), 'member': chat.member,
                               **self.peer_styles.entity(chat.entity),
                               'emoji_status': emoji_status_id(chat.entity)} for chat in chats], 'next': None}
        if kind == 'posts':
            page = await asyncio.wait_for(backend.profile_posts(peer, int(offset or 0)), 30)
            items = [{'id': story.id, 'date': _timestamp(getattr(story, 'date', None)),
                      'caption': self.text(getattr(story, 'caption', '') or ''),
                      'kind': 'video' if type(getattr(getattr(story, 'media', None), 'document', None)).__name__ == 'Document' else 'photo'}
                     for story in page['items'] if hasattr(story, 'id')]
            return {'items': items, 'next': page['next'] if page['more'] else None}
        if kind == 'profile_music':
            account = self.account
            page = await asyncio.wait_for(backend.profile_music(peer, int(offset or 0)), 30)
            items = self.remember_music(account, backend, page['items'])
            return {'items': items, 'next': page['next'] if page['more'] else None}
        if kind == 'gifts':
            result = await asyncio.wait_for(backend.profile_gifts(peer, str(offset or '')), 30)
            people = {utils.get_peer_id(entity): utils.get_display_name(entity)
                      for entity in [*getattr(result, 'users', ()), *getattr(result, 'chats', ())]}
            items = []
            for saved in getattr(result, 'gifts', ()):
                gift = getattr(saved, 'gift', None)
                sticker = getattr(gift, 'sticker', None)
                if sticker is not None:
                    self.remember_documents([sticker])
                sender = getattr(saved, 'from_id', None)
                items.append({'title': self.text(getattr(gift, 'title', '') or ''),
                              'sticker': str(sticker.id) if sticker is not None and hasattr(sticker, 'id') else None,
                              'stars': getattr(gift, 'stars', None), 'from': self.text(people.get(utils.get_peer_id(sender), '')) if sender else '',
                              'date': _timestamp(getattr(saved, 'date', None)), 'message': self.text(getattr(getattr(saved, 'message', None), 'text', '') or '')})
            return {'items': items, 'next': getattr(result, 'next_offset', None) or None}
        raise ValueError('profile tab')

    async def api_join(self, peer):
        result = await asyncio.wait_for(self.backend.join_chat(peer), 30)
        from tg_ascii.pending_actions import Queued
        if isinstance(result, Queued):
            return {'queued': True}
        self.loop.create_task(self.refresh_chats())
        # 5.0.1: an open chat drops its «Join» bar (or keeps it while a request waits for an admin).
        self.loop.create_task(self.refresh_header(int(peer)))
        return result


    # -- more conversation tools (desktop parity) -------------------------------------
    async def api_pinned(self, peer, thread_root=None):
        if thread_root is not None and self.is_forum_chat(peer):
            messages = await self.forum_call('forum_search', int(peer), int(thread_root), pinned=True)
            return [self.message_json(m) for m in messages]
        request = (self.backend.pinned_messages(peer) if thread_root is None
                   else self.backend.search_discussion(peer, thread_root, pinned=True))
        messages = await asyncio.wait_for(request, 30)
        return [self.message_json(m) for m in messages]

    async def api_context(self, peer, id, account=None, topic_id=None, thread_root=None, window_peer=None):
        """Messages around an exact ID in its chat, forum topic, or discussion."""
        self.check_active_account(account)
        peer, ident = int(peer), int(id)
        owner, backend = self.account, self.backend
        if topic_id is not None or thread_root is not None:
            root = int(topic_id if topic_id is not None else thread_root)
            context, cached = self.discussion_view(window_peer)
            if context != (owner, peer, root):
                raise ValueError('The active conversation changed.')
            if topic_id is not None:
                request = backend.forum_history(peer, root, around=ident)
            else:
                request = backend.discussion_around(peer, root, ident)
            page = await asyncio.wait_for(request, 30)
            current, messages = self.discussion_view(window_peer)
            if self.locked or self.account != owner or self.backend is not backend or current != context or messages is not cached:
                raise ValueError('The active conversation changed.')
            cached.update((message.id, message) for message in page)
            return {'messages': self.peer_styles.rows(self, peer, page), 'next': page.next_offset,
                    'more': page.more, **self.translation_state(peer, page, root)}
        messages = await self.history_page(peer, asyncio.wait_for(backend.message_context(peer, ident), 30))
        if self.locked or self.account != owner or self.backend is not backend:
            raise ValueError('The active account changed.')
        self.histories[peer] = list(messages)
        return self.peer_styles.rows(self, peer, messages)

    async def api_delete_many(self, peer, ids, everyone=False, account=None):
        self.check_active_account(account)
        ids = list(dict.fromkeys(int(item) for item in ids))
        account = self.account
        result = await self._action(self.backend.delete_selected_messages(peer, ids, bool(everyone)))
        self.on_change(account, 'delete', (peer, tuple(ids)))
        return result

    async def api_forward_many(self, peer, ids, destination, account=None, topic_id=None):
        self.check_active_account(account)
        ids = sorted(int(item) for item in ids)[:100]
        if topic_id is not None:
            await self.forum_call('forum_forward', int(destination), int(topic_id), int(peer), ids, account=account)
            return True
        return await self._action(self.backend.forward_selected_messages(peer, ids, 'me' if destination == 'me' else int(destination)))

    async def api_vote(self, peer, id, options, account=None):
        import base64
        self.send_reply(peer, None, None, account)
        chosen = [base64.b64decode(item) for item in options]
        result = await self._action(self.backend.vote_poll(peer, int(id), chosen))
        return result

    async def api_bot_button(self, peer, id, row, column, signature):
        account, backend = self.account, self.backend
        result = await asyncio.wait_for(backend.activate_bot_button(
            peer, int(id), int(row), int(column), bytes.fromhex(signature)), 60)
        self.check_backend_context(account, backend)
        answer = {}
        for key in ('notice', 'alert', 'url', 'copy', 'profile'):
            if result.get(key) not in (None, ''):
                answer[key] = result[key]
        message = result.get('message')
        if message is not None:
            answer['message'] = self.message_json(message)
            self.on_message(self.account, peer, message)
        if result.get('request_phone') or result.get('compose'):
            answer['notice'] = answer.get('notice') or 'This button needs the desktop app.'
        return answer

    async def api_reactions(self, peer, id):
        from .reaction_usage import frequent, suggestions
        backend, account = self.backend, self.account
        (policy, standard, custom), (top, recent) = await asyncio.gather(
            asyncio.wait_for(backend.reaction_choices(peer, int(id)), 30), suggestions(backend))
        self.check_active_account(account)
        quick = frequent(backend, standard, top, recent, policy)
        return {'standard': [value for value in standard if isinstance(value, str)],
                'quick': quick, 'custom': list(dict.fromkeys(
                    [v for v in quick if v.isascii() and v.isdecimal()] +
                    [str(value) for value in custom or () if isinstance(value, int)]))}

    async def api_reaction_list(self, account, peer, id, value=None, offset=''):
        """4.3: who reacted to a message (with [value] or with anything), a page at a time."""
        from tg_ascii.secret_chats import is_secret_peer
        from .reaction_list import reaction_list
        self.check_active_account(account)
        if is_secret_peer(int(peer)) or int(id) <= 0:
            raise ValueError('Invalid message.')
        backend = self.backend
        result = await reaction_list(backend.client, peer, id, value, offset)
        self.check_active_account(account)
        return result

    async def api_report_message(self, account, peer, id, option='', comment=''):
        from telethon import functions, types
        from tg_ascii.secret_chats import is_secret_peer

        self.check_active_account(account)
        peer, ident = int(peer), int(id)
        if is_secret_peer(peer) or ident <= 0 or len(option) > 2048 or len(comment) > 1024:
            raise ValueError('Invalid report.')
        backend = self.backend
        target = await backend.client.get_input_entity(peer)
        self.check_active_account(account)
        answer = await asyncio.wait_for(backend.client(functions.messages.ReportRequest(
            target, [ident], bytes.fromhex(option), str(comment))), 20)
        self.check_active_account(account)
        if isinstance(answer, types.ReportResultChooseOption):
            return {'title': answer.title, 'options': [{'text': item.text, 'option': item.option.hex()}
                                                        for item in answer.options]}
        if isinstance(answer, types.ReportResultAddComment):
            return {'comment': True, 'optional': bool(answer.optional), 'option': answer.option.hex()}
        return {'reported': isinstance(answer, types.ReportResultReported)}

    async def api_message_read_details(self, account, peer, id, group=False):
        self.check_active_account(account)
        backend = self.backend
        if group:
            from telethon import functions
            entity = await backend.client.get_input_entity(peer)
            readers = await asyncio.wait_for(backend.client(
                functions.messages.GetMessageReadParticipantsRequest(entity, int(id))), 10)
            result = {'readers': sorted(({'id': r.user_id, 'date': r.date.timestamp()} for r in readers
                                         if getattr(r, 'date', None)), key=lambda r: r['date'])}
        else:
            read = await self.api_read_time(peer, id)
            result = {'read': read}
            # The shared backend returns a local dd/mm/yyyy HH:MM[:SS]. Keep the
            # original for old clients and preserve the user's seconds preference.
            if read and read.startswith(time.strftime('%d/%m/%Y ')):
                result['today'] = read.split(' ', 1)[1]
        self.check_active_account(account)
        return result

    async def api_read_time(self, peer, id):
        from telethon import errors
        from tg_ascii.i18n import tr
        seconds = bool(self.prefs and self.prefs.values.get('show_seconds'))
        try:
            return await asyncio.wait_for(self.backend.read_time(peer, int(id), seconds), 20)
        except errors.RPCError as error:
            name = getattr(error, 'message', '') or type(error).__name__
            if 'NOT_READ' in name:
                raise ValueError(tr('Not read yet.')) from None
            if 'PRIVACY' in name:
                raise ValueError(tr('Hidden by privacy settings.')) from None
            if 'TOO_OLD' in name:
                raise ValueError(tr('Telegram keeps read times for 7 days only.')) from None
            raise

    def _purge_peer_media(self, peer):
        self.forget_media_index()
        try:
            for item in self.media_folder().glob(f'{int(peer)}-*'):
                item.unlink(missing_ok=True)
        except OSError:
            pass

    async def api_clear_chat(self, peer, everyone=False):
        account, backend, store = self.account, self.backend, self.translations()
        result = await self._action(backend.clear_chat(peer, bool(everyone)))
        store.discard(peer)
        if self.account != account or self.backend is not backend:
            return result
        self.histories.pop(peer, None)
        self._purge_peer_media(peer)
        self.loop.create_task(self.refresh_chats())
        return result

    async def api_delete_chat(self, peer, everyone=False):
        account, backend, store = self.account, self.backend, self.translations()
        result = await self._action(backend.delete_chat(peer, bool(everyone)))
        self.forget_notification_chats(account, peer)
        store.discard(peer)
        if self.account != account or self.backend is not backend:
            return result
        self.chats = [chat for chat in self.chats if chat.id != peer]
        self.histories.pop(peer, None)
        self._purge_peer_media(peer)
        self.emit('chats', self.visible_chat_rows())
        self.loop.create_task(self.refresh_chats())
        return result

    async def api_leave_chat(self, peer):
        account, backend, store = self.account, self.backend, self.translations()
        result = await self._action(backend.leave_chat(peer))
        self.forget_notification_chats(account, peer)
        store.discard(peer)
        if self.account != account or self.backend is not backend:
            return result
        self.chats = [chat for chat in self.chats if chat.id != peer]
        self._purge_peer_media(peer)
        self.emit('chats', self.visible_chat_rows())
        self.loop.create_task(self.refresh_chats())
        return result

    # -- secret chats (E2E) -----------------------------------------------------------
    async def api_secret_start(self, peer):
        owner, backend = self.account, self.backend
        chat = await asyncio.wait_for(backend.start_secret_chat(int(peer)), 30)
        self.check_backend_context(owner, backend)
        await self.refresh_chats()
        self.check_backend_context(owner, backend)
        return self.chat_json(chat)

    async def api_secret_info(self, peer):
        from tg_ascii.secret_chats import TTL_CHOICES

        owner, backend = self.account, self.backend
        info = await backend.secret_chat_info(int(peer))
        self.check_backend_context(owner, backend)
        if not info:
            from tg_ascii.i18n import tr
            raise ValueError(tr('No hay sesión de chat secreto activa.'))
        return {**info, 'ttl_choices': [seconds for seconds, _ in TTL_CHOICES]}

    async def api_secret_ttl(self, peer, seconds):
        owner, backend = self.account, self.backend
        await asyncio.wait_for(backend.set_secret_ttl(int(peer), int(seconds or 0)), 30)
        self.check_backend_context(owner, backend)
        info = await backend.secret_chat_info(int(peer))
        self.check_backend_context(owner, backend)
        return info

    async def api_secret_rekey(self, peer):
        owner, backend = self.account, self.backend
        await asyncio.wait_for(backend.rekey_secret_chat(int(peer)), 30)
        self.check_backend_context(owner, backend)
        info = await backend.secret_chat_info(int(peer))
        self.check_backend_context(owner, backend)
        return info

    async def api_secret_screenshot(self, peer):
        await asyncio.wait_for(self.backend.notify_secret_screenshot(int(peer)), 30)
        return True

    async def api_secret_discard(self, peer, delete_history=True):
        peer = int(peer)
        account, backend = self.account, self.backend
        await asyncio.wait_for(backend.discard_secret_chat(peer, delete_history=bool(delete_history)), 30)
        self.__dict__.get('_secret_drafts', {}).pop((account, peer), None)
        if self.account != account or self.backend is not backend:
            return True
        if delete_history:
            self.chats = [chat for chat in self.chats if chat.id != peer]
            self.histories.pop(peer, None)
            self._purge_peer_media(peer)
            self.emit('chats', self.visible_chat_rows())
        await self.refresh_chats()
        return True

    # -- my profile -----------------------------------------------------------------
    async def api_my_profile(self):
        data = await asyncio.wait_for(self.backend.profile('me'), 30)
        return {'first': data.get('first_name', ''), 'last': data.get('last_name', ''),
                'about': data.get('about', '') or '', 'username': (data.get('usernames') or [''])[0] or '',
                'phone': data.get('phone', '') or ''}

    async def api_save_my_profile(self, first, last, about, username):
        account, backend = self.account, self.backend
        current = await self.api_my_profile()
        self.check_backend_context(account, backend)
        if (first, last, about) != (current['first'], current['last'], current['about']):
            await self._action(backend.update_profile(str(first), str(last), str(about)))
            self.check_backend_context(account, backend)
        if username.strip().lstrip('@') != current['username']:
            await self._action(backend.update_username(username.strip().lstrip('@')))
            self.check_backend_context(account, backend)
        self.loop.create_task(self.accounts.refresh_account())
        result = await self.api_my_profile()
        self.check_backend_context(account, backend)
        return result

    # -- app lock (PIN) ------------------------------------------------------------
    def lock_path(self):
        return self.root / 'mobile' / 'lock.json'

    def lock_record(self):
        try:
            data = json.loads(self.lock_path().read_text('utf-8'))
            return data if isinstance(data, dict) and data.get('hash') else None
        except (OSError, ValueError):
            return None

    @staticmethod
    def pin_hash(pin, salt, rounds=200000):
        import hashlib
        return hashlib.pbkdf2_hmac('sha256', str(pin).encode('utf-8'), salt, rounds).hex()

    LOCK_DELAYS = (0, 60, 300, 3600)

    def write_lock(self, record):
        path = self.lock_path()
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        temporary = path.with_suffix('.tmp')
        descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(descriptor, 'w', encoding='utf-8') as stream:
            json.dump(record, stream)
        os.replace(temporary, path)

    def lock_info(self):
        record = self.lock_record() or {}
        return {'enabled': bool(record), 'biometric': bool(record.get('biometric')),
                'delay': int(record.get('delay', 0)) if record.get('delay', 0) in self.LOCK_DELAYS else 0,
                'biometric_available': self.biometric_available()}

    def biometric_available(self):
        try:
            return bool(self.native_biometric_available and self.native_biometric_available())
        except Exception:
            return False

    async def api_lock_info(self):
        return self.lock_info()

    async def api_lock_set(self, pin, current=''):
        """Turn the lock on or change the PIN. Only a salted PBKDF2 hash is kept (0600)."""
        from tg_ascii.i18n import tr
        record = self.lock_record()
        if record is not None and not self.pin_ok(current):
            raise ValueError(tr('Incorrect app password.'))
        pin = str(pin)
        if len(pin) < 4:
            raise ValueError(tr('PIN o contraseña') + ': 4+')
        salt = secrets.token_bytes(16)
        new = {'salt': salt.hex(), 'hash': self.pin_hash(pin, salt), 'rounds': 200000,
               'biometric': bool(record and record.get('biometric')), 'delay': int((record or {}).get('delay', 0))}
        self.write_lock(new)
        self.forget_notification_chats()
        await self.sync_push_registration()
        return self.lock_info()

    async def api_lock_options(self, biometric=None, delay=None):
        """Device authentication and when to lock; the app is unlocked to get here."""
        record = self.lock_record()
        if record is None:
            raise ValueError('lock')
        if biometric is not None:
            if biometric and not self.biometric_available():
                from tg_ascii.i18n import tr
                raise ValueError(tr('Device authentication is unavailable. Use your app password.'))
            record['biometric'] = bool(biometric)
        if delay is not None and int(delay) in self.LOCK_DELAYS:
            record['delay'] = int(delay)
        self.write_lock(record)
        return self.lock_info()

    def pin_ok(self, pin):
        import hmac
        record = self.lock_record()
        if record is None:
            return True
        expected = record['hash']
        got = self.pin_hash(pin, bytes.fromhex(record['salt']), int(record.get('rounds', 200000)))
        return hmac.compare_digest(expected, got)

    async def api_lock_remove(self, pin):
        from tg_ascii.i18n import tr
        if not self.pin_ok(pin):
            raise ValueError(tr('Incorrect app password.'))
        self.lock_path().unlink(missing_ok=True)
        self.locked = False
        await self.sync_push_registration()
        return self.lock_info()

    def lock(self):
        if self.lock_record() is not None and not self.locked:
            self.disconnect_tv()
            self.locked = True
            from .story_live import on_lock
            on_lock(self)
            self.__dict__.pop('_list_media', None)
            self.invalidate_mini_apps()
            self.__dict__.pop('_notice_replies', None)
            self.invalidate_news()
            self.invalidate_exports()
            native_dialogs.cancel(self)
            self.loop.create_task(self.close_downloads())
            self.loop.create_task(self.close_media_requests())
            if getattr(self, 'call_pip', None):
                self.call_pip.close()
            if self.voice_recording is not None:
                self.loop.create_task(self.api_voice_cancel(capture=self.voice_recording['capture']))
            self.emit('lock', True)

    async def api_lock_now(self):
        self.lock()
        return self.locked

    def expect_external(self, seconds):
        self.external_until = max(self.external_until, time.monotonic() + seconds)

    async def api_expect_external(self, seconds=120):
        """The page opens a picker/viewer of the system: do not lock for that."""
        self.expect_external(min(300, max(0, float(seconds))))
        return True

    async def api_app_hidden(self, keep=False):
        """The app went to the background (keep: a picker of ours is open)."""
        hosts_visible = getattr(self, 'host_windows_visible', None)
        if hosts_visible is True or (hosts_visible is False and self.in_background):
            return self.locked
        keep = keep or time.monotonic() < self.external_until
        self.hidden_at = None if keep else time.monotonic()
        if not keep and not self.in_background:
            self._news_epoch = getattr(self, '_news_epoch', 0) + 1
            self._stop_news_prefetch()
        self.in_background = not keep
        if self.system == 'iOS':
            self.keep_connected()
        info = self.lock_info()
        if info['enabled'] and not keep and info['delay'] == 0:
            self.lock()
        self.sync_incoming_call_notification()
        return self.locked

    async def resume(self):
        """Back from the background (called by the shell, outside the page):
        make sure the page can reach us again and Telegram reconnects now.
        Returns the local server's port (it changes only if it had to)."""
        port = await self.server.ensure()
        self.port = port
        service = self.accounts.services.get(self.account) if self.accounts else None
        recovery = getattr(service, 'recovery', None)
        if self.stage == 'ready' and recovery is not None:
            account, backend = self.account, self.backend
            key = (account, id(backend))
            previous = self._resume_tasks.get(key)
            if previous is not None and not previous.done():
                return port

            async def reconnect():
                try:
                    try:
                        client = getattr(service, 'client', None)
                        live = (getattr(recovery, 'state', None) == 'online'
                                and getattr(client, '_updates_error', None) is None
                                and getattr(client, 'is_connected', lambda: False)())
                        # A healthy socket may be in the middle of a transfer. Recovery probes it
                        # and resets it only if necessary. A reset already includes catch_up().
                        last_reset = getattr(recovery, 'last_reconnect', None)
                        await asyncio.wait_for(recovery.ensure(force=not live), 60)
                        if (live and getattr(recovery, 'last_reconnect', None) == last_reset
                                and self.account == account and self.backend is backend
                                and service.client is client and self.stage == 'ready'):
                            await asyncio.wait_for(client.catch_up(), 10)
                        connection = getattr(recovery, 'state', 'online') or 'online'
                    except Exception:
                        connection = 'offline'
                    if self.account != account or self.backend is not backend or self.stage != 'ready':
                        return
                    self.connection = connection
                    self.emit('connection', self.connection)
                    if self.connection == 'online':
                        self.history_when_online()
                        downloads = self.__dict__.get('_downloads')
                        if downloads is not None and not self.locked:
                            downloads.reconnected(account, backend)
                        self.outbox.kick()
                        await self.refresh_chats()
                finally:
                    self._resume_tasks.pop(key, None)

            # UIKit's foreground notification may overlap Toga's on_show.
            self._resume_tasks[key] = self.loop.create_task(reconnect())
        return port

    async def api_app_visible(self):
        if getattr(self, 'host_windows_visible', None) is False:
            # A late WebView visibility event cannot resume the whole application once its last
            # system window has left the foreground.
            info = self.lock_info()
            return {'locked': self.locked, 'biometric': info['biometric'] and info['biometric_available']}
        hidden_at, self.hidden_at = getattr(self, 'hidden_at', None), None
        was_hidden, self.in_background = self.in_background, False
        if self.native_notify_refresh is not None:
            self.native_notify_refresh()
        if self.system == 'iOS':
            self.keep_connected()
        self.publish_wear_appearance()
        if next(self.draft_scopes(self.account, pending=True), None) is not None:
            self.schedule_draft_sync(pull=True)
        if self.open_peer is not None and not self.preview:
            self.clear_notifications(self.open_peer)
        info = self.lock_info()
        if info['enabled'] and hidden_at is not None and time.monotonic() - hidden_at >= info['delay']:
            self.lock()
        if was_hidden and self.stage == 'ready' and not self.locked:
            self._refresh_hidden_dialogs()
            if self.connection == 'online':
                self.prefetch_news_soon(self.account)
            if self.feature('preload_startup'):
                self.loop.create_task(self.preload())
        self.siri_vocabulary.sync(self, force=True)
        self.sync_incoming_call_notification()
        if was_hidden and not self.locked and getattr(self, 'home_icons', None):
            self.emit('notification_route', {})
        return {'locked': self.locked, 'biometric': info['biometric'] and info['biometric_available']}

    def _refresh_hidden_dialogs(self):
        if self.connection == 'online':
            self.history_when_online()
        pending = self.__dict__.pop('_hidden_dialogs', None)
        if pending == (self.account, id(self.backend)):
            self.loop.create_task(self.refresh_chats())
            self.sync_folders_soon()

    async def api_unlock(self, pin):
        from tg_ascii.i18n import tr
        if self.pin_verifying:
            raise ValueError(tr('Incorrect app password.'))
        self.pin_verifying = True
        try:
            await asyncio.sleep(0.4)
            if not await asyncio.to_thread(self.pin_ok, pin):
                raise ValueError(tr('Incorrect app password.'))
            self.unlocked()
            return True
        finally:
            self.pin_verifying = False

    def unlocked(self):
        self.locked = False
        self.hidden_at = None
        self.emit('lock', False)
        if getattr(self, 'home_icons', None):
            self.emit('notification_route', {})
        if not self.in_background and self.stage == 'ready':
            self._refresh_hidden_dialogs()
        if self.feature('preload_startup'):
            self.loop.create_task(self.preload())
        if self.stage == 'choose_account':
            self.emit('stage', self.state_snapshot())

    async def api_unlock_biometric(self):
        """Face ID / Touch ID / fingerprint or the device code, through the system."""
        from tg_ascii.i18n import tr
        info = self.lock_info()
        if not info['biometric'] or self.native_biometric is None:
            raise ValueError(tr('Device authentication is unavailable. Use your app password.'))
        future = self.loop.create_future()
        self.expect_external(120)  # The system's screen covers the app meanwhile.
        self.native_biometric(tr('Unlock your messages'),
                              lambda ok: self.loop.call_soon_threadsafe(lambda: future.done() or future.set_result(bool(ok))))
        try:
            ok = await asyncio.wait_for(future, 120)
        finally:
            self.external_until = time.monotonic() + 3
        if not ok:
            raise ValueError(tr('Authentication was canceled or unsuccessful.'))
        self.unlocked()
        return True


    # -- avatars ------------------------------------------------------------------------
    def forget_avatar(self, peer):
        folder = self.root / 'mobile-avatars' / self.account
        for name in (f'{int(peer)}.jpg', f'{int(peer)}.none', f'{int(peer)}-big.jpg', f'{int(peer)}-big.none'):
            (folder / name).unlink(missing_ok=True)
        pauses = self._avatar_pauses(self.account, self.backend)
        for key in (str(folder / f'{int(peer)}.jpg'), str(folder / f'{int(peer)}-big.jpg'), f'notice:{int(peer)}'):
            pauses.pop(key, None)
        self.__dict__.get('_avatar_notice_reservations', {}).pop(f'notice:{int(peer)}', None)
        # A download already running asked for the previous photo: its outcome
        # must neither restore a pause nor lift one of newer work. Not cancelled,
        # so a request waiting for it still ends normally.
        stale = self.__dict__.setdefault('_avatar_stale_jobs', set())
        for name in (f'{int(peer)}.jpg', f'{int(peer)}-big.jpg'):
            job = self.__dict__.get('avatar_jobs', {}).get(folder / name)
            if job is not None and not job.done() and job not in stale:
                stale.add(job)
                job.add_done_callback(stale.discard)
        self.__dict__.setdefault('fresh_avatars', set()).add(int(peer))
        cache = getattr(self, 'ios_notice_cache', None)
        if cache and self.accounts:
            cache.forget(self.accounts.identities.get(self.account), int(peer))

    async def avatar_file(self, peer, big=False):
        account, backend = self.account, self.backend
        result = await self._avatar_file(peer, big)
        cache = getattr(self, 'ios_notice_cache', None)
        if cache and not big and self.accounts and self.account == account and self.backend is backend:
            try:
                if self.photo_id(peer) == 0:
                    cache.forget(self.accounts.identities.get(account), peer)
                elif result is not None:
                    copied = cache.thumbnail(self.accounts.identities.get(account), peer, result)
                    notice = f'notice:{int(peer)}'
                    if not copied and self.connection == 'online' and not self._avatar_paused(notice):
                        # The viewer keeps its valid-by-id image (only local reads
                        # here); the extension's recent copy is prepared separately,
                        # once per pause. Reserved first: forget_avatar meanwhile
                        # lifts the reservation and nothing restores it.
                        reservations = self.__dict__.setdefault('_avatar_notice_reservations', {})
                        token = reservations[notice] = object()  # this call's reservation
                        self._avatar_failed(account, backend, notice)
                        try:
                            found = await cache.picture(self, account, int(peer), backend) is not None
                            if found and reservations.get(notice) is token:
                                self._avatar_pauses(account, backend, current=True).pop(notice, None)
                        finally:
                            if reservations.get(notice) is token:
                                del reservations[notice]
                elif cache.read_marker(self.root / 'mobile-avatars' / account / f'{int(peer)}.none'):
                    # Includes legacy negative markers: absence remains conservative.
                    cache.forget(self.accounts.identities.get(account), peer)
                # A failed fetch without confirmed absence must not erase a valid
                # shared thumbnail. _download_avatar does not mark errors as empty.
            except OSError:
                pass
        return result

    async def _avatar_file(self, peer, big=False):
        """Profile photo of a chat/person, small or full size (cached a few days; None if it has none)."""
        account = self.account  # The folder's owner, even if the account changes while waiting.
        folder = self.root / 'mobile-avatars' / account
        stem = f'{int(peer)}-big' if big else f'{int(peer)}'
        path, none = folder / f'{stem}.jpg', folder / f'{stem}.none'
        photo_id = self.photo_id(peer)
        if self.keep_loaded() and not big and photo_id is not None:
            # Keep more loaded: Telegram never changes the picture behind a photo
            # id, so the copy stays valid until the person sets another photo.
            if photo_id == 0:
                return None
            try:
                if path.is_file() and (folder / f'{stem}.id').read_text() == str(photo_id):
                    return path
            except OSError:
                pass
        week = 3 * 86400
        for candidate in (path, none):
            try:
                if time.time() - candidate.stat().st_mtime < week:
                    return path if candidate == path else None
            except OSError:
                pass
        backend = self.backend
        if backend is None or self.connection != 'online' or self._avatar_paused(path):
            # Offline, or a recent failure: what exists, as without connection.
            return path if path.exists() else None
        if self._avatar_slots is None:
            self._avatar_slots = asyncio.Semaphore(4)
        from tg_ascii.secret_chats import is_secret_peer, secret_chat_id
        chat = next((item for item in self.chats if item.id == peer), None)
        target_id = int(peer)
        if is_secret_peer(target_id):
            sess = getattr(backend, 'secret_chats', None) and backend.secret_chats.sessions.get(secret_chat_id(target_id))
            if sess and sess.user_id:
                target_id = int(sess.user_id)
        target = getattr(chat, 'entity', None) or target_id
        fresh = self.__dict__.setdefault('fresh_avatars', set())
        if big or int(peer) in fresh:
            # The list's copy may predate a new (or personal) photo: ask Telegram.
            try:
                target = await asyncio.wait_for(backend.client.get_entity(target_id), 20)
            except Exception:
                pass
            if not big:
                fresh.discard(int(peer))
        folder.mkdir(parents=True, exist_ok=True, mode=0o700)
        jobs = self.__dict__.setdefault('avatar_jobs', {})
        job = jobs.get(path)
        if job is None:
            job = jobs[path] = self.loop.create_task(self._download_avatar(backend, target, path, none, big, account))
            job.add_done_callback(lambda done: jobs.pop(path, None) if jobs.get(path) is done else None)
        return await asyncio.shield(job)

    async def _download_avatar(self, backend, target, path, none, big, pause_account=None):
        # Written next to its place and renamed: a request arriving meanwhile
        # never reads half a picture.
        temporary = path.with_name(f'.{path.name}.{secrets.token_hex(4)}.part')
        photo_id = None if big else getattr(getattr(target, 'photo', None), 'photo_id', None)
        failure = None
        async with self._avatar_slots:
            try:
                result = await asyncio.wait_for(backend.client.download_profile_photo(
                    target, file=str(temporary), download_big=bool(big)), 60 if big else 30)
            except Exception as error:
                failure, result = error, None
        if result:
            try:
                os.replace(result if isinstance(result, str) else temporary, path)
            except OSError as error:
                failure, result = error, None
        if pause_account is not None and asyncio.current_task() not in self.__dict__.get('_avatar_stale_jobs', ()):
            if failure is not None:
                self._avatar_failed(pause_account, backend, str(path), failure)
            else:
                self._avatar_pauses(pause_account, backend, current=True).pop(str(path), None)
        if not result:
            temporary.unlink(missing_ok=True)
            if failure is None:
                none.touch()  # The completed request confirmed that no photo is available.
            return None
        none.unlink(missing_ok=True)
        marker = path.with_suffix('.id')
        if photo_id:
            marker.write_text(str(photo_id))
        else:
            marker.unlink(missing_ok=True)
        return path

    def _avatar_pauses(self, account, backend, current=False):
        """Recent avatar failures of one account and backend; any change discards them."""
        if current and (self.account != account or self.backend is not backend):
            return {}  # A late result of a previous account/backend changes nothing.
        owner = self.__dict__.get('_avatar_pause_owner')
        if owner is None or owner[0] != account or owner[1] is not backend:
            self._avatar_pause_owner, self._avatar_pause = (account, backend), OrderedDict()
        return self._avatar_pause

    def _avatar_paused(self, key):
        pauses = self._avatar_pauses(self.account, self.backend)
        deadline = pauses.get(str(key))
        if deadline is not None and avatar_clock() >= deadline:
            pauses.pop(str(key), None)
            deadline = None
        return deadline is not None

    def _avatar_failed(self, account, backend, key, error=None):
        pauses = self._avatar_pauses(account, backend, current=True)
        if not isinstance(pauses, OrderedDict):
            return
        delay = AVATAR_ERROR_PAUSE
        try:
            from telethon.errors import FloodError
        except ImportError:
            FloodError = ()
        seconds = getattr(error, 'seconds', None)
        if FloodError and isinstance(error, FloodError) and type(seconds) is int and seconds > 0:
            delay = max(delay, min(seconds, AVATAR_FLOOD_LIMIT))  # Telegram's own wait.
        now = avatar_clock()
        for stale in [item for item, deadline in pauses.items() if deadline <= now]:
            del pauses[stale]
        pauses.pop(key, None)
        while len(pauses) >= AVATAR_PAUSE_LIMIT:
            pauses.popitem(last=False)
        pauses[key] = now + delay

    def photo_id(self, peer):
        """The chat's current photo id from the list (0: no photo; None: unknown)."""
        chat = next((item for item in self.chats if item.id == peer), None)
        return self.entity_photo_id(getattr(chat, 'entity', None))

    @staticmethod
    def entity_photo_id(entity):
        if entity is None or not hasattr(entity, 'photo'):
            return None
        photo = entity.photo
        if photo is None or type(photo).__name__ in ('UserProfilePhotoEmpty', 'ChatPhotoEmpty'):
            return 0
        ident = getattr(photo, 'photo_id', None)
        return int(ident) if ident else None

    # -- more message types ----------------------------------------------------------------
    async def api_send_poll(self, peer, question, answers, multiple=False, quiz=False, correct=0,
                            anonymous=True, reply_to=None, thread_root=None, account=None, solution='',
                            open_answers=False, revoting=True, shuffle=False, hidden_results=False,
                            subscribers_only=False, countries=(), close_period=None, files=None, topic_id=None):
        reply_to = self.send_reply(peer, reply_to, thread_root, account)
        if topic_id is not None:
            reply_to = await self.forum_call('forum_reply', int(peer), int(topic_id),
                                           reply_to if reply_to != thread_root else None, account=account)
        answers = [str(item).strip() for item in answers]
        if not quiz:
            answers = [answer for answer in answers if answer]
        selected = (correct if isinstance(correct, list) else [int(correct or 0)]) if quiz else []
        account, backend = self.account, self.backend
        question = str(question).strip()
        options = dict(anonymous=bool(anonymous), multiple=bool(multiple or len(set(selected)) > 1),
                       quiz=bool(quiz), correct=selected, solution=str(solution) if quiz else '',
                       open_answers=bool(open_answers), revoting=bool(revoting), shuffle=bool(shuffle),
                       hidden_results=bool(hidden_results), subscribers_only=bool(subscribers_only),
                       countries=countries, close_period=close_period)
        paths = {}
        if files:
            if not isinstance(files, dict) or files.keys() - {'attached_media', 'solution_media'}:
                raise ValueError('Unknown poll attachment')
            paths = {slot: self.staged(key) for slot, key in files.items()}
            options.update(await asyncio.wait_for(
                backend.prepare_poll_attachments(peer, question, answers, paths, **options), 120))
            self.send_reply(peer, reply_to, thread_root, account)
            if backend is not self.backend:
                raise ValueError('The active account changed.')
        result = await self._action(backend.send_poll(peer, question, answers, reply_to=reply_to, **options))
        if paths:
            await self.api_discard_files(files.values())
        return result

    async def api_poll_answer(self, peer, id, answer, account=None):
        self.send_reply(peer, None, None, account)
        return await self._action(self.backend.append_poll_answer(peer, int(id), answer))

    async def api_poll_close(self, peer, id, account=None):
        self.send_reply(peer, None, None, account)
        return await self._action(self.backend.close_poll(peer, int(id)))

    async def api_send_contact(self, peer, first, last, phone, reply_to=None, thread_root=None, account=None, topic_id=None):
        reply_to = self.send_reply(peer, reply_to, thread_root, account)
        if topic_id is not None:
            reply_to = await self.forum_call('forum_reply', int(peer), int(topic_id),
                                           reply_to if reply_to != thread_root else None, account=account)
        return await self._action(self.backend.send_contact_card(peer, str(first), str(last), _plus(phone), reply_to=reply_to))

    async def api_save_to_saved(self, peer, id):
        account, backend = self.account, self.backend
        me = await asyncio.wait_for(backend.client.get_me(), 20)
        self.check_backend_context(account, backend)
        return await self._action(backend.forward_message(peer, int(id), me.id))

    # -- contact menu ------------------------------------------------------------------------
    async def api_common_chats(self, peer):
        chats = await asyncio.wait_for(self.backend.profile_common_chats(peer), 30)
        return [{'id': chat.id, 'name': self.text(chat.name), 'kind': chat.kind,
                 **self.peer_styles.entity(getattr(chat, 'entity', None))} for chat in chats]

    async def api_shared_media(self, peer, kind='photos', offset=0, account=None):
        kinds = {'photos': 'media', 'photos_only': 'photos', 'videos': 'videos',
                 'files': 'files', 'links': 'links', 'voice': 'voice', 'audio': 'audio', 'gifs': 'gifs', 'polls': 'polls'}
        if kind not in kinds:
            raise ValueError('kind')
        self.check_active_account(account)
        owner, backend = self.account, self.backend
        found = await asyncio.wait_for(backend.search_messages(int(peer), '', kinds[kind], int(offset)), 30)
        if self.account != owner or self.backend is not backend or self.locked:
            raise PermissionError('The active account changed.')
        messages = found[0] if isinstance(found, tuple) else found
        return [item for item in (self.message_json(m) for m in messages or []) if item]

    async def api_block(self, peer, blocked):
        return await self._action(self.backend.profile_block(peer, bool(blocked)))

    async def api_add_contact(self, first, last, phone, peer=None):
        """New contact by phone, or save the person being viewed (peer) as a contact."""
        account = self.account
        if peer is not None:
            await asyncio.wait_for(self.backend.save_contact(peer, str(first), str(last), str(phone or '')), 30)
            self.forget_contact(account, peer)
        else:
            user = await asyncio.wait_for(self.backend.add_contact(str(first), str(last), _plus(phone)), 30)
            self.forget_contact(account, user.id)
            return {'id': user.id}
        return True

    async def api_delete_contact(self, peer):
        account = self.account
        try:
            return await self._action(self.backend.profile_delete_contact(peer))
        finally:
            self.forget_contact(account, peer)


    # -- appearance only on this device (backgrounds, icon, typeface) -------------------
    APPEARANCE = {'background': '', 'dim': 55, 'chats': {}, 'icon': 'default', 'font': '',
                  'layout': 'auto', 'side_width': 0, 'windows': [], 'watch_own': False,
                  'swipe_right': 'read', 'swipe_left': 'menu',
                  'adaptive_incoming': False, 'incoming_source': 'auto', 'keep_connected': False, 'background_sync': False, 'chat_sync': {}, 'effects': {},
                  'brand_logo': {}, 'brand_photo': '', 'official_logo': '', 'presentation': {}, 'color_stops': {},
                  'native_dialogs': False, 'native': {}}
    LAYOUTS = ('auto', 'single', 'double')
    ICONS = tuple(NATIVE_LOGOS)
    FONTS = ('', 'courier', 'sans', 'serif', 'system', 'rounded', 'humanist', 'classic', 'book', 'mono', 'sf',
             # 3.2: Apple system faces and Android system families (web/app.js FONTS).
             'sf_rounded', 'sf_mono', 'new_york', 'sf_compact',
             'condensed', 'light', 'medium', 'noto_serif', 'typewriter', 'casual', 'handwriting', 'smallcaps')
    SWIPE_ACTIONS = ('none', 'menu', 'read', 'archive', 'pin', 'mute', 'profile', 'folders')

    def appearance_path(self):
        return self.root / 'mobile' / 'appearance.json'

    def stored_appearance(self):
        try:
            stored = json.loads(self.appearance_path().read_text('utf-8'))
        except (OSError, ValueError):
            return {}
        return stored if isinstance(stored, dict) else {}

    @staticmethod
    def account_backgrounds(stored):
        """4.1: each account's own interface background, {account: {'name', 'sync'}}, and the
        device's older one, shown only to accounts without their own. Before 4.1 a synced
        background was device-wide; it stays with the primary account."""
        entries = stored.get('backgrounds')
        fallback = stored.get('background') if isinstance(stored.get('background'), str) else ''
        if not isinstance(entries, dict):
            entries = {'account': {'name': fallback, 'sync': True}} if stored.get('background_sync') is True and fallback else {}
            if entries:
                fallback = ''
        entries = {str(key): {'name': str(item.get('name') or ''), 'sync': item.get('sync') is True}
                   for key, item in entries.items() if isinstance(item, dict)}
        return entries, fallback

    def appearance(self):
        values = dict(self.APPEARANCE)
        stored = self.stored_appearance()
        for key, default in self.APPEARANCE.items():
            if isinstance(stored.get(key), type(default)):
                values[key] = stored[key]
        # A background (synced with other devices or not) belongs to the account that set it.
        entries, fallback = self.account_backgrounds(stored)
        own = entries.get(self.account)
        values['background'], values['background_sync'] = (own['name'], own['sync']) if own else (fallback, False)
        # Older installs kept peer choices in the primary account's appearance file.
        if self.account != 'account':
            values['chats'] = values['chat_sync'] = {}
        values['chat_wallpapers'] = self.chat_wallpapers(self.account)
        values['chat_themes'] = self.saved_chat_themes(self.account)
        from .incoming_settings import exceptions, SOURCES, update_palettes
        if values['incoming_source'] not in SOURCES:
            values['incoming_source'] = 'auto'
        update_palettes(values['chat_themes'])
        values.update(exceptions(self.wallpaper_dir(self.account)))
        suspended = values['chat_wallpapers'].pop('_under_theme', {})
        if 'all' in suspended:
            values['chat_wallpapers']['fallback'] = suspended['all']
        folder = self.root / 'mobile-backgrounds'
        values['chats'] = {str(peer): name for peer, name in values['chats'].items()
                           if name == 'interface' or (folder / str(name)).is_file()}
        if values['background'] and not (folder / values['background']).is_file():
            values['background'] = ''
        values['dim'] = max(0, min(100, int(values['dim'])))
        values['icon'] = values['icon'] if values['icon'] in self.ICONS else 'default'
        values['brand_logo'] = self.brand_logo(values['brand_logo'], values['icon'])
        if values['brand_photo'] and self.logo_photo_file(values['brand_photo']) is None:
            values['brand_photo'] = ''
        if values['official_logo'] and self.official_logo_file(values['official_logo']) is None:
            values['official_logo'] = ''
        values['font'] = values['font'] if values['font'] in self.FONTS else ''
        values['layout'] = values['layout'] if values['layout'] in self.LAYOUTS else 'auto'
        values['side_width'] = max(0, min(4000, int(values['side_width'])))
        values['windows'] = [item for item in values['windows']
                             if isinstance(item, dict) and item.get('account') == self.account][:8]
        values['chat_sync'] = {str(peer): mode for peer, mode in values['chat_sync'].items() if mode in ('devices', 'both')}
        values['effects'] = effects_json(values['effects'])
        values['native'] = native_options(values['native'])
        from .presentation import validated as validated_presentation
        values['presentation'] = validated_presentation(values['presentation'])
        color_stops.reconcile(values, self.prefs.values if self.prefs else {})
        # 4.1: 4.0.1's «Pestañas inferiores» is now Appearance's «Navegación»; a file of 4.0.1 keeps what it showed
        # until the next save, which stores the native options without it.
        navigation = legacy_navigation(stored)
        if navigation is not None:
            values['presentation']['navigation'] = navigation
        return values

    def save_appearance(self, values):
        path = self.appearance_path()
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        temporary = path.with_suffix('.tmp')
        stored_windows = self.stored_appearance().get('windows')
        if not isinstance(stored_windows, list):
            stored_windows = []
        other_windows = [item for item in stored_windows if isinstance(item, dict)
                         and item.get('account') and item['account'] != self.account]
        saved = {**values, 'windows': other_windows + values['windows']}
        saved.pop('chat_wallpapers', None)
        saved.pop('chat_themes', None)
        saved.pop('adaptive_incoming_chats', None)
        saved.pop('adaptive_incoming_themes', None)
        saved.pop('incoming_source_chats', None)
        saved.pop('incoming_source_themes', None)
        entries, fallback = self.account_backgrounds(self.stored_appearance())
        if self.account in entries or values['background_sync'] or values['background'] != fallback:
            entries[self.account] = {'name': values['background'], 'sync': bool(values['background_sync'])}
        saved.update(backgrounds=entries, background=fallback, background_sync=False)
        if self.account != 'account':
            legacy = self.stored_appearance()
            for key in ('chats', 'chat_sync'):
                saved[key] = legacy.get(key, {})
        temporary.write_text(json.dumps(saved), 'utf-8')
        temporary.replace(path)
        self.prune_backgrounds(saved)
        self.emit('appearance', values)
        self.publish_wear_appearance()
        return values

    @property
    def auto_save(self):
        """4.3 (punto 22): saves new photos and videos to the gallery as the account's Telegram settings say."""
        saver = self.__dict__.get('_auto_save')
        if saver is None:
            from .auto_save import AutoSave
            saver = self.__dict__['_auto_save'] = AutoSave(self)
        return saver

    @property
    def auto_download(self):
        """4.3 (punto 21): fetches new media of the active account as its «Automatic media download» says."""
        fetcher = self.__dict__.get('_auto_download')
        if fetcher is None:
            from .exceptions import AutoDownload
            fetcher = self.__dict__['_auto_download'] = AutoDownload(self)
        return fetcher

    # -- 4.3 (punto 21): exceptions in notifications, privacy and automatic media download (exceptions.py) --
    async def api_remove_notify_exception(self, peer, account):
        from . import exceptions
        return await exceptions.remove_notify_exception(self, peer, account)

    async def api_clear_notify_exceptions(self, account, kind=None):
        from . import exceptions
        return await exceptions.clear_notify_exceptions(self, kind, account)

    async def api_privacy_rules(self, account):
        from . import exceptions
        return await exceptions.privacy_rules(self, account)

    async def api_set_privacy_rule(self, key, base, allow, deny, account):
        from . import exceptions
        return await exceptions.set_privacy_rule(self, key, base, allow, deny, account)

    async def api_auto_download(self, account=None):
        return self.auto_download.settings(account or self.account)

    async def api_set_auto_download(self, name, value, account, media=None):
        if not self.accounts or account not in self.accounts.entries:
            raise ValueError('The account is no longer signed in.')
        return self.auto_download.set(account, media, name, value)

    async def api_reset_auto_download(self, account):
        if not self.accounts or account not in self.accounts.entries:
            raise ValueError('The account is no longer signed in.')
        return self.auto_download.reset(account)

    async def api_auto_save(self, account=None):
        from . import auto_save
        return await auto_save.settings(self, account)

    async def api_set_auto_save(self, kind, photos, videos, video_max_size, account=None):
        from . import auto_save
        return await auto_save.set_kind(self, kind, {'photos': photos, 'videos': videos,
                                                     'video_max_size': video_max_size}, account)

    async def api_set_auto_save_exception(self, peer, photos, videos, video_max_size, account=None):
        from . import auto_save
        return await auto_save.set_exception(self, peer, {'photos': photos, 'videos': videos,
                                                          'video_max_size': video_max_size}, account)

    async def api_remove_auto_save_exception(self, peer, account=None):
        from . import auto_save
        return await auto_save.remove_exception(self, peer, account)

    async def api_clear_auto_save_exceptions(self, account=None):
        from . import auto_save
        return await auto_save.clear_exceptions(self, account)

    @property
    def account_notify(self):
        """4.3 (punto 23): each account's own notification settings (account_notifications.py)."""
        store = self.__dict__.get('_account_notify')
        if store is None:
            from .account_notifications import AccountNotifications
            store = self.__dict__['_account_notify'] = AccountNotifications(self.root)
        return store

    def notify_pref(self, name, account=None):
        """An app notification setting as it applies to `account`: the app-wide one and the account's own."""
        return self.account_notify.effective(name, self.prefs.values if self.prefs else {}, account)

    async def api_account_notifications(self):
        """Every signed-in account with its own notification settings, for Ajustes › Notificaciones."""
        if not self.accounts:
            return []
        return [{'key': item['key'], 'label': item.get('alias') or item.get('label') or item['key'],
                 'current': item['key'] == self.account, **self.account_notify.own(item['key'])}
                for item in self.account_list()]

    async def api_set_account_notifications(self, account, name, value):
        if not self.accounts or account not in self.accounts.entries:
            raise ValueError('The account is no longer signed in.')
        self.account_notify.set(account, name, value)
        if name in ('notifications', 'notify_preview') and value is False:
            self.forget_notification_chats(account)
        if name in ('notifications', 'notify_preview'):
            cache = getattr(self, 'ios_notice_cache', None)
            if cache:
                cache.sync(self)
            await self.sync_push_registration()
        return await self.api_account_notifications()

    def forget_account_background(self, account):
        """A removed account takes its interface background with it."""
        stored = self.stored_appearance()
        entries, fallback = self.account_backgrounds(stored)
        if account not in entries:
            return
        entries.pop(account)
        path = self.appearance_path()
        temporary = path.with_suffix('.tmp')
        try:
            temporary.write_text(json.dumps({**stored, 'backgrounds': entries, 'background': fallback, 'background_sync': False}), 'utf-8')
            temporary.replace(path)
        except OSError as exc:
            # Removing the account goes on; its picture just stays until the next save.
            print('account background:', type(exc).__name__)
            return
        self.prune_backgrounds({**stored, 'backgrounds': entries, 'background': fallback})

    def prune_backgrounds(self, values):
        folder = self.root / 'mobile-backgrounds'
        entries, fallback = self.account_backgrounds(values)
        # Stored values: 'background' is the device's older one, each account's is in 'backgrounds'.
        used = {fallback, *(values.get('chats') or {}).values(), *(item['name'] for item in entries.values())}
        for item in folder.glob('*.jpg') if folder.is_dir() else ():
            if item.name not in used:
                item.unlink(missing_ok=True)

    @staticmethod
    def brand_logo(values, legacy='default'):
        from tg_ascii.logos import LOGO_PALETTES, VARIANTS
        variant, theme, color = NATIVE_LOGOS.get(legacy, NATIVE_LOGOS['default'])
        defaults = {'variant': variant, 'theme': theme, 'color': color}
        for key, allowed in (('variant', VARIANTS), ('color', LOGO_PALETTES), ('theme', ('dark', 'light'))):
            if isinstance(values.get(key), str) and values[key] in allowed:
                defaults[key] = values[key]
        return defaults

    async def api_open_home_icons(self, account):
        """Open the local home icon editor from the unlocked primary window."""
        self.check_active_account(account)
        icons = getattr(self, 'home_icons', None)
        return await icons.open(account) if icons else False

    async def api_logo_catalogue(self):
        from tg_ascii.logos import LOGO_PALETTES, VARIANTS
        return {'variants': list(VARIANTS.items()), 'colors': list(LOGO_PALETTES)}

    async def brand_logo_file(self, variant, theme, color):
        from tg_ascii.logos import LOGO_PALETTES, VARIANTS, brand_asset_path
        if variant not in VARIANTS or theme not in ('dark', 'light') or color not in LOGO_PALETTES:
            return None
        return await asyncio.to_thread(brand_asset_path, self.root / 'mobile', variant, theme, color, size=1024)

    def official_logo_file(self, key):
        """Official Telegram artwork is not offered (Telegram API terms 2.4).

        Kept as a None-returning hook so a selection saved by an earlier
        version falls back to TeleGraph's own logo everywhere it is read.
        """
        return None

    def logo_photo_file(self, name):
        import re
        if not re.fullmatch(r'[0-9a-f]{32}\.jpg', str(name)):
            return None
        path = self.root / 'mobile-logos' / name
        return path if path.is_file() else None

    async def api_set_logo_photo(self, key, account=None):
        self.check_active_account(account)
        owner, backend = self.account, self.backend
        source, name, saved = self.staged(key), None, False
        folder = self.root / 'mobile-logos'
        try:
            name = await asyncio.to_thread(self.background_image, source, folder)
            self.check_backend_context(owner, backend)
            current = self.appearance()
            current.update(brand_photo=name, official_logo='')
            self.save_appearance(current)
            saved = True
            return current
        finally:
            source.unlink(missing_ok=True)
            if name is not None and not saved:
                (folder / name).unlink(missing_ok=True)

    async def api_native_dialog(self, request, account):
        return await native_dialogs.request(self, request, account)

    async def api_native_dialog_cancel(self, request_id, account):
        return native_dialogs.cancel(self, request_id, account)

    async def api_appearance(self, values=None, account=None):
        current = self.appearance()
        if values:
            if isinstance(values.get('brand_logo'), dict):
                current.update(brand_logo=self.brand_logo(values['brand_logo']), brand_photo='', official_logo='')
                if values.get('apply_native_logo'):
                    logo = current['brand_logo']
                    values = {**values, 'icon': NAMES[logo['variant'], logo['theme'], logo['color']]}
            if 'official_logo' in values:
                if values['official_logo'] != '':
                    raise ValueError('Invalid official logo.')
                current['official_logo'] = ''
            if values.get('brand_photo') == '':
                current['brand_photo'] = ''
            if 'dim' in values:
                current['dim'] = max(0, min(100, int(values['dim'])))
            for direction in ('swipe_left', 'swipe_right'):
                if values.get(direction) in self.SWIPE_ACTIONS:
                    current[direction] = values[direction]
            if values.get('font') in self.FONTS:
                current['font'] = values['font']
            if 'watch_own' in values:
                current['watch_own'] = bool(values['watch_own'])
            if type(values.get('native_dialogs')) is bool:
                current['native_dialogs'] = values['native_dialogs']
                if not current['native_dialogs']:
                    native_dialogs.cancel(self)
            if 'keep_connected' in values:
                current['keep_connected'] = bool(values['keep_connected'])
                if current['keep_connected'] and self.native_battery_exemption is not None:
                    self.native_battery_exemption()
            if values.get('layout') in self.LAYOUTS:
                current['layout'] = values['layout']
            if isinstance(values.get('effects'), dict):
                current['effects'] = effects_json({**current['effects'], **values['effects']})
            if isinstance(values.get('native'), dict):
                current['native'] = native_options({**current['native'], **values['native']})
            motion = (current.get('presentation') or {}).get('animate_color_stops', False)
            if isinstance(values.get('presentation'), dict):
                from .presentation import INDEPENDENT_KEYS, validated as validated_presentation
                previous = validated_presentation(current.get('presentation'))
                independent = {k: previous[k] for k in INDEPENDENT_KEYS}
                current['presentation'] = validated_presentation({**independent, **values['presentation']})
            if isinstance(values.get('presentation_changes'), dict):
                # 5.1.1 (2): a few options changed from the screens themselves (the archive's row hidden from the
                # chat list), over the presentation as it is now rather than a copy of it the app had.
                from .presentation import validated as validated_presentation
                current['presentation'] = validated_presentation({**(current.get('presentation') or {}),
                                                                  **values['presentation_changes']})
                if type(values['presentation_changes'].get('list_avatar_size')) is int:
                    current['presentation']['avatar_size'] = 0
            if current['presentation'].get('animate_color_stops', False) != motion:
                current['presentation']['color_motion_exceptions'] = ''
            if 'background_sync' in values:
                current['background_sync'] = bool(values['background_sync'])
            if 'side_width' in values:
                current['side_width'] = max(0, min(4000, int(values['side_width'] or 0)))
            if isinstance(values.get('windows'), list):
                if account != self.account:
                    raise ValueError('The active account changed.')
                # Only the active account can save its windows.
                current['windows'] = window_layout(values['windows'], account)
            mac_logo = bool(getattr(self, 'ios_on_mac', False) and values.get('apply_native_logo'))
            # UIKit can apply an icon before its confirmation is dismissed. If the app closed
            # then, its saved choice is stale. An explicit Apply must consult UIKit again.
            verify_ios = (self.system == 'iOS' and self.native_icon is not None
                          and values.get('apply_native_logo') is True)
            if values.get('icon') in self.ICONS and (values['icon'] != current['icon'] or mac_logo or verify_ios):
                ok = not mac_logo
                if self.native_icon is not None:
                    original = self.appearance()
                    future = self.loop.create_future()
                    self.native_icon(values['icon'], lambda ok: self.loop.call_soon_threadsafe(
                        lambda: future.done() or future.set_result(ok)))
                    # iOS finishes only when the user dismisses the system's
                    # confirmation, which can stay open for any length of time.
                    ok = await future if self.system == 'iOS' else await asyncio.wait_for(future, 30)
                    if not ok and not mac_logo:
                        raise RuntimeError('icon')
                    changed = {k: v for k, v in current.items() if v != original[k]}
                    current = {**self.appearance(), **changed}
                if ok:
                    current['icon'] = values['icon']
                else:
                    from tg_ascii.i18n import get_language
                    explanation = ('Logo aplicado en TeleGraph. macOS conserva el icono del sistema.'
                                   if get_language().startswith('es') else
                                   'Logo applied in TeleGraph. macOS kept the system icon.')
                    self.emit('toast', {'text': explanation})
            if any(k in values for k in ('adaptive_incoming', 'adaptive_incoming_chat', 'adaptive_incoming_theme',
                                           'incoming_source', 'incoming_source_chat', 'incoming_source_theme')):
                from .incoming_settings import apply_changes
                if not account or account != self.account or self.locked:
                    raise ValueError('The active account changed.')
                apply_changes(self.wallpaper_dir(account), current, values)
            if 'windows' in values and account != self.account:
                raise ValueError('The active account changed.')
            changes = {}
            if 'color_stops' in values:
                if account is not None and account != self.account or self.locked:
                    raise ValueError('The active account changed.')
                changes = color_stops.edit(current, values['color_stops'])
            if changes:
                self.prefs.save(changes)
            color_stops.reconcile(current, self.prefs.values if self.prefs else {})
            self.save_appearance(current)
            if changes:
                self.emit('settings', self.settings_snapshot())
            if 'keep_connected' in values:
                self.keep_connected()
        return current

    def background_image(self, path, folder=None):
        """Our own copy of a chosen picture: oriented, at most 2560 px, JPEG."""
        import uuid
        from PIL import Image, ImageOps
        folder = folder or self.root / 'mobile-backgrounds'
        folder.mkdir(parents=True, exist_ok=True, mode=0o700)
        with Image.open(path) as image:
            if image.width * image.height > 40_000_000:
                raise ValueError('image too large')
            picture = ImageOps.exif_transpose(image).convert('RGB')
            picture.thumbnail((2560, 2560))
            target = folder / (uuid.uuid4().hex + '.jpg')
            picture.save(target, quality=90)
        return target.name

    async def api_set_background(self, key, target='interface', sync='', account=None):
        """Apply the picked background only to the account that began the edit."""
        self.check_active_account(account)
        owner, backend = self.account, self.backend
        path, name, applied = self.staged(key), None, False
        try:
            name = await asyncio.to_thread(self.background_image, path)
            self.check_backend_context(owner, backend)
            saved = self.root / 'mobile-backgrounds' / name
            current = self.appearance()
            if target == 'interface':
                if sync:
                    await asyncio.wait_for(self.upload_account_wallpaper(saved), 120)
                    self.check_backend_context(owner, backend)
                current['background'] = name
                current['background_sync'] = bool(sync)
            else:
                peer = str(int(target))
                if sync in ('devices', 'both'):
                    await asyncio.wait_for(backend.apply_wallpaper(int(target), saved, for_both=sync == 'both'), 120)
                    self.check_backend_context(owner, backend)
                    current['chat_sync'][peer] = sync
                else:
                    current['chat_sync'].pop(peer, None)
                current['chats'][peer] = name
            result = self.save_appearance(current)
            applied = True
            return result
        finally:
            path.unlink(missing_ok=True)
            if name is not None and not applied:
                (self.root / 'mobile-backgrounds' / name).unlink(missing_ok=True)

    async def upload_account_wallpaper(self, path):
        """Keep the general background in the account's Telegram wallpapers, where
        your other TG-ASCII devices pick it up (newest uploaded one wins)."""
        from telethon import functions, types
        client = self.backend.client
        uploaded = await client.upload_file(str(path))
        settings = types.WallPaperSettings()
        wallpaper = await client(functions.account.UploadWallPaperRequest(uploaded, 'image/jpeg', settings))
        await client(functions.account.SaveWallPaperRequest(types.InputWallPaper(wallpaper.id, wallpaper.access_hash), False, settings))

    async def wallpaper_image(self, wallpaper, backend=None):
        """Local copy (mobile-backgrounds) of a Telegram picture wallpaper; None for
        colours, gradients and patterns."""
        import hashlib
        document = getattr(wallpaper, 'document', None)
        if document is None or getattr(wallpaper, 'pattern', False):
            return None
        name = hashlib.md5(f'telegram-{wallpaper.id}'.encode()).hexdigest() + '.jpg'
        target = self.root / 'mobile-backgrounds' / name
        if not target.is_file():
            target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            backend = backend if backend is not None else self.backend
            data = await backend.client.download_media(document, file=bytes)
            temporary = target.with_suffix('.tmp')
            temporary.write_bytes(data)
            temporary.replace(target)
        return name

    async def _sync_background(self):
        try:
            await self.api_sync_background()
        except Exception as exc:
            print('background sync:', exc)

    async def api_sync_background(self):
        """Synchronised general background: the newest picture uploaded to the account."""
        from telethon import functions
        current = self.appearance()
        if not current.get('background_sync'):
            return current
        account, backend = self.account, self.backend
        result = await asyncio.wait_for(backend.client(functions.account.GetWallPapersRequest(hash=0)), 30)
        self.check_backend_context(account, backend)
        mine = [item for item in getattr(result, 'wallpapers', None) or ()
                if getattr(item, 'creator', False) and getattr(item, 'document', None) is not None and not getattr(item, 'pattern', False)]
        if not mine:
            return current
        name = await self.wallpaper_image(max(mine, key=lambda item: item.id), backend)
        self.check_backend_context(account, backend)
        if name and name != current['background']:
            current['background'] = name
            current = self.save_appearance(current)
            self.emit('appearance', current)
        return current

    async def api_clear_background(self):
        current = self.appearance()
        current['background'] = ''
        return self.save_appearance(current)

    def background_file(self, name):
        import re
        if not re.fullmatch(r'[0-9a-f]{32}\.jpg', str(name)):
            return None
        path = self.root / 'mobile-backgrounds' / name
        return path if path.is_file() else None

    # -- files and links outside the app ----------------------------------------------
    async def api_open_file(self, peer, id, action='file', account=None):
        """Full file, downloaded once, then: 'file' open it with the system viewer,
        'save' keep a copy on the device (Downloads), 'save_gallery' add a photo or video
        to the system gallery, 'share' the share sheet."""
        if action not in ('file', 'save', 'save_gallery', 'share'):
            raise ValueError(action)
        self.check_active_account(account)
        owner, backend = self.account, self.backend
        from tg_ascii.secret_chats import is_secret_peer
        if is_secret_peer(int(peer)):
            return await self.open_secret_attachment(int(peer), int(id), action)
        message = next((m for m in self.histories.get(int(peer)) or [] if m.id == int(id)), None)
        chat = next((c for c in self.chats if c.id == int(peer)), None)
        if (getattr(message, 'protected', False) or has_expiry(message)
                or getattr(getattr(chat, 'entity', None), 'noforwards', False)):
            raise PermissionError('Protected content')
        if action in ('save', 'save_gallery', 'share'):
            rights = await asyncio.wait_for(backend.selected_message_policy(int(peer), [int(id)]), 30)
            if not rights.get('copy'):
                raise PermissionError('Protected content')
        if self.locked or self.account != owner or self.backend is not backend:
            raise PermissionError('The active account changed.')
        path = await asyncio.wait_for(self.media_file(int(peer), int(id), False), 600)
        if path is None:
            raise LookupError('no file')
        if self.locked or self.account != owner or self.backend is not backend:
            raise PermissionError('The active account changed.')
        name = Path(getattr(message, 'filename', '') or '').name
        if not name or name in ('.', '..') or chr(0) in name or name == path.name:
            return await self.open_file_with_system(path, action)
        import shutil
        folder = self.root / 'mobile-open'
        folder.mkdir(parents=True, exist_ok=True, mode=0o700)
        directory = Path(tempfile.mkdtemp(dir=folder))
        keep = False

        def release():
            shutil.rmtree(directory, ignore_errors=True)

        try:
            named = directory / name
            await asyncio.to_thread(shutil.copyfile, path, named)
            if self.locked or self.account != owner or self.backend is not backend:
                raise PermissionError('The active account changed.')
            result = await self.open_file_with_system(named, action, release=release if self.system == 'iOS' else None)
            keep = self.system == 'iOS' and result['opened']
            return result
        finally:
            if not keep:
                release()

    async def open_secret_attachment(self, peer, ident, action):
        import shutil
        import tempfile

        if self.native_open is None:
            return {'opened': False, 'name': ''}
        root = self.root / 'secret-exports'
        root.mkdir(parents=True, exist_ok=True, mode=0o700)
        folder = Path(tempfile.mkdtemp(dir=root))
        keep = False

        def release():
            shutil.rmtree(folder, ignore_errors=True)

        try:
            path = await asyncio.wait_for(self.secret_preview_file(
                peer, ident, False, folder, original_name=True), 600)
            if path is None:
                raise LookupError('no file')
            result = await self.open_file_with_system(path, action,
                                                       release=release if self.system == 'iOS' else None)
            # iOS releases this URL when the preview or share activity ends.
            keep = result['opened'] and self.system == 'iOS'
            return result
        finally:
            if not keep:
                release()

    async def open_file_with_system(self, path, action, *, release=None):
        if self.native_open is None:
            return {'opened': False, 'name': path.name}
        future = self.loop.create_future()
        self.expect_external(120)  # Another app comes to the front.
        def done(ok):
            self.loop.call_soon_threadsafe(lambda: future.done() or future.set_result(ok))

        if release is None:
            self.native_open(action, str(path), done)
        else:
            self.native_open(action, str(path), done,
                             release=lambda: self.loop.call_soon_threadsafe(release))
        result = await future
        # 3.5.1: a save may report where the copy went (Android content URI).
        location = result if isinstance(result, str) and result.startswith('content://') else None
        opened = result is True or location is not None
        answer = {'opened': opened, 'name': path.name}
        if location:
            answer['location'] = location
        if action in ('choose', 'save'):  # A system picker the user may cancel.
            answer['cancelled'] = result is None
            return answer
        if result is None:  # e.g. the user did not allow installing an APK.
            return {'opened': False, 'cancelled': True, 'name': path.name}
        return answer

    async def open_system_target(self, kind, target):
        """Open a saved copy ('location', Android) or a system app URL ('url', iOS)."""
        if self.native_open is None:
            return {'opened': False}
        future = self.loop.create_future()
        self.expect_external(120)

        def done(ok):
            self.loop.call_soon_threadsafe(lambda: future.done() or future.set_result(ok))
        self.native_open(kind, target, done)
        return {'opened': (await future) is True}

    async def api_notification_history(self, account=None):
        if self.locked or (account and account != self.account):
            raise PermissionError('The active account changed.')
        rows = await asyncio.to_thread(self.notification_history.rows)
        return [{'stamp': r[0], 'phase': r[1], 'source': r[2], 'event': r[3], 'content': r[4] if len(r) > 4 else '',
                 'id': r[5] if len(r) > 5 else None} for r in rows]

    async def api_notification_history_delete(self, ids, account=None):
        """3.5.1: remove one or several chosen entries."""
        if self.locked or (account and account != self.account):
            raise PermissionError('The active account changed.')
        if not isinstance(ids, list):
            raise ValueError('ids')
        await asyncio.to_thread(self.notification_history.delete, ids)
        return True

    async def api_notification_history_delete_range(self, account=None, period=None, start=None, end=None):
        """3.5.1 «Delete by period»: a preset period or the [start, end] seconds the web chose."""
        if self.locked or (account and account != self.account):
            raise PermissionError('The active account changed.')
        start, end = history_range(period, start, end)
        await asyncio.to_thread(self.notification_history.delete_range, start, end)
        return True

    async def api_notification_history_clear(self, account=None):
        if self.locked or (account and account != self.account):
            raise PermissionError('The active account changed.')
        await asyncio.to_thread(self.notification_history.clear)
        return True

    async def api_open_url(self, url):
        from tg_ascii.links import browser_url

        url = str(url or '').strip()
        if not url.lower().startswith(('tg://', 'mailto:')):
            url = browser_url(url)
        elif any(char.isspace() or ord(char) < 32 or ord(char) == 127 for char in url):
            raise ValueError('Invalid URL')
        if self.native_open is None:
            return {'opened': False}
        future = self.loop.create_future()
        self.expect_external(120)  # Another app comes to the front.
        self.native_open('url', url, lambda ok: self.loop.call_soon_threadsafe(
            lambda: future.done() or future.set_result(ok)))
        return {'opened': bool(await asyncio.wait_for(future, 20))}

    async def api_outbox_retry(self, peer, key):
        for item in self.outbox.pending(self.account, peer):
            if item.key == key:
                self.outbox.retry(item)
        return True

    async def api_outbox_edit(self, peer, key, text):
        """Change the text of a message that is still waiting to be sent. It keeps
        its Telegram random id: if an earlier attempt did arrive, Telegram drops
        the edited copy instead of sending it twice (edit the delivered one then)."""
        from tg_ascii.i18n import tr
        text = str(text or '').strip()[:4096]
        if not text:
            raise ValueError(tr('Write a message…'))
        for item in self.outbox.pending(self.account, peer):
            if item.key == key:
                if item.state == 'sending' or item.paths:
                    raise RuntimeError(tr('Enviando...'))
                if text != item.text:
                    item.text, item.format_spans, item.custom_spans = text, [], []
                    if item.state == 'failed':
                        item.state, item.error, item.retry_at, item.attempts = 'waiting', '', 0.0, 0
                    self.outbox.save()
                    self.outbox.changed(item.account, item.peer)
                    self.outbox.kick()
                return True
        return False

    async def api_outbox_remove(self, peer, key):
        for item in self.outbox.pending(self.account, peer):
            if item.key == key and item.state != 'sending':
                self.outbox.remove(item)
        return True

    async def _action(self, coroutine, done=None):
        """Run a message action; ``done`` gets the resulting message when Telegram took it (not kept for later)."""
        from tg_ascii.pending_actions import Queued
        result = await asyncio.wait_for(coroutine, ACTION_TIMEOUT)
        if isinstance(result, Queued):
            return {'queued': True}
        if done is not None and result is not None:
            done(result)
        message = self.message_json(result)
        return {'queued': False, 'message': message}

    async def api_edit(self, peer, id, text=None, custom=(), media=None, formats=None):
        """Edits a message's text; 4.0.2: ``media``, a staged file, also replaces its photo (Telegram's edit of
        one's own photo), and without ``text`` its caption stays as it is, formatting included. The staged file
        goes once Telegram has it; an edit stored to send later keeps it.
        5.1: ``formats``, [[start, end, style, argument]] as in ``api_send`` (``pre`` included), is the formatting
        of the new text; given (even empty) with ``text``, the message keeps exactly that formatting."""
        extra = {'file': str(self.staged(media))} if media else {}
        exact = text is not None and formats is not None
        if text is None:
            if not media:
                raise ValueError('empty')
            original = await asyncio.wait_for(self.backend.checked_message(peer, id), ACTION_TIMEOUT)
            text = original.raw_text or ''
        text = str(text)
        if custom or exact:
            spans, emojis = self.outgoing_format(text, formats if exact else (), custom, keep_pre=True)
            if exact and len(spans) != len(formats):
                raise ValueError('Invalid text formatting.')
            extra['entities'] = outgoing_entities(text, spans, emojis)
        account = self.account
        # 4.3: the open chat shows one's own edit at once. Telegram does not always send this session the update
        # of an edit it made itself, and Android then kept the old text until the chat was opened again.
        result = await self._action(self.backend.edit_existing(peer, id, text, **extra),
                                    done=lambda edited: self.on_change(account, 'edit', (int(peer), edited)))
        if media and not result.get('queued'):
            self.staged(media).unlink(missing_ok=True)
        return result

    async def api_delete(self, peer, id, everyone=False, account=None):
        if int(peer) < 0:
            # The selection policy also distinguishes channel-wide deletion from local removal.
            return await self.api_delete_many(peer, [id], everyone, account)
        self.check_active_account(account)
        account = self.account
        result = await self._action(self.backend.delete_message(peer, id, bool(everyone)))
        self.on_change(account, 'delete', (peer, (id,)))
        return result

    async def api_forward(self, peer, id, destination, account=None, topic_id=None):
        self.check_active_account(account)
        if topic_id is not None:
            await self.forum_call('forum_forward', int(destination), int(topic_id), int(peer), [int(id)], account=account)
            return True
        return await self._action(self.backend.forward_message(peer, id, destination))

    async def api_react(self, peer, id, value):
        if isinstance(value, str) and value.isdigit():
            value = int(value)  # a custom emoji reaction (document id)
        from .reaction_usage import record
        backend = self.backend
        result = await self._action(backend.react(peer, id, value))
        if value and any(chosen and key == str(value)
                         for key, _, chosen in result.get('message', {}).get('reactions', ())):
            record(backend, str(value))
        self.loop.create_task(self.refresh_message(peer, id))
        return result

    async def api_pin_message(self, peer, id, unpin=False):
        return await self._action(self.backend.pin_message(peer, id, bool(unpin)))

    async def _chat_flag(self, peer, attribute, value, coroutine):
        chat = next((item for item in self.chats if item.id == peer), None)
        if chat is not None:
            setattr(chat, attribute, value)
            self.emit('chats', self.visible_chat_rows())
            self.schedule_save()
        return await self._action(coroutine)

    async def api_pin_chat(self, peer, pinned):
        account, backend = self.account, self.backend
        if self.prefs.values.get('local_pins'):
            order = self.local_order()
            if order is None:
                order = [chat.id for chat in self.chats if chat.pinned]
            order = [item for item in order if item != peer]
            if pinned:
                order.insert(0, peer)
            self.local_pins.save_order(account, order)
            self.emit('chats', self.visible_chat_rows())
            return {'queued': False}
        result = await self._action(backend.pin(peer, bool(pinned)))
        if account == self.account and not result['queued']:
            await self.refresh_chats()
        return result

    async def api_move_pin(self, peer, direction, account):
        self.check_active_account(account)
        chat = next(c for c in self.chats if c.id == peer)
        if direction not in (-1, 1) or not self.is_pinned(chat):
            raise ValueError('Invalid move')
        order = self.local_order()
        if order is None:
            await self.backend.move_pinned(peer, direction, chat.archived)
            if account == self.account:
                await self.refresh_chats()
        else:
            visible = [c.id for c in self.visible_chats(chat.archived) if self.is_pinned(c)]
            target = visible.index(peer) + direction
            if 0 <= target < len(visible):
                order = order.copy()
                a, b = order.index(peer), order.index(visible[target])
                order[a], order[b] = order[b], order[a]
                self.local_pins.save_order(account, order)
                self.emit('chats', self.visible_chat_rows())
        return True

    async def api_mute_chat(self, peer, muted, duration=None):
        """duration: seconds muted (None: until turned back on), as Desktop's Mute menu."""
        duration = int(duration) if duration else None
        return await self._chat_flag(peer, 'muted', bool(muted), self.backend.mute_chat(peer, bool(muted), duration))

    async def api_mark_read_chat(self, peer):
        """Read everything in a chat without opening it (Desktop: Mark as read)."""
        account, backend = self.account, self.backend
        latest = await asyncio.wait_for(backend.client.get_messages(peer, limit=1), 20)
        self.check_backend_context(account, backend)
        chat = next((item for item in self.chats if item.id == peer), None)
        marked = bool(getattr(chat, 'unread_mark', False))
        if chat is not None:
            chat.unread, chat.unread_mark = 0, False
            self.emit('chats', self.visible_chat_rows())
            self.schedule_save()
        if latest:
            await asyncio.wait_for(backend.mark_read(peer, latest[0].id), 20)
            self.check_backend_context(account, backend)
        if marked:
            await backend.set_chat_unread(peer, False)
        return {'read': True}

    async def api_chats_batch(self, peers, action, value=True, account=None):
        """Selected chats in the list: archive, mute, read, pin, folder, delete."""
        self.check_active_account(account)
        owner = self.account
        done = 0
        for peer in [int(item) for item in peers][:200]:
            self.check_active_account(owner)
            try:
                if action == 'archive':
                    await self.api_archive_chat(peer, bool(value))
                elif action == 'mute':
                    await self.api_mute_chat(peer, bool(value))
                elif action == 'read':
                    await (self.api_mark_read_chat(peer) if value else self.api_mark_unread(peer, True))
                elif action == 'pin':
                    await self.api_pin_chat(peer, bool(value))
                elif action == 'folder':
                    await self.api_folder_membership(int(value), peer, True, owner)
                elif action == 'delete':
                    chat = next((item for item in self.chats if item.id == peer), None)
                    if chat is not None and chat.kind in ('group', 'channel'):
                        await self.api_leave_chat(peer)
                    else:
                        await self.api_delete_chat(peer)
                else:
                    raise ValueError(action)
                done += 1
            except ValueError:
                raise
            except Exception as exc:
                print('batch:', action, peer, exc)
        self.check_active_account(owner)
        return {'done': done}

    async def api_folder_pin(self, folder, peer, account, pinned=None, direction=None):
        from telethon import utils
        self.check_active_account(account)
        backend = self.backend
        records = await backend.folders()
        record = next(item for item in records if item.id == folder)
        if direction is None:
            await backend.pin_in_folder(record, peer, bool(pinned))
        else:
            order = [utils.get_peer_id(p) for p in record.pinned_peers]
            source = order.index(peer)
            target = source + direction
            if direction in (-1, 1) and 0 <= target < len(order):
                order[source], order[target] = order[target], order[source]
                await backend.reorder_folder_pins(record, order)
        self.check_active_account(account)
        return await self.api_folders(True)

    async def api_folder_membership(self, folder, peer, include=True, account=None):
        self.check_active_account(account)
        account, backend = self.account, self.backend
        records = {item.id: item for item in self.folder_records}
        if int(folder) not in records:
            await self.api_folders(True)
            records = {item.id: item for item in self.folder_records}
        record = records.get(int(folder))
        if record is None:
            raise ValueError('folder')
        self.check_active_account(account)
        await asyncio.wait_for(backend.folder_membership(record, int(peer), bool(include)), 30)
        return await self.api_folders(True, account)

    async def api_scheduled(self, peer, thread_root=None):
        from tg_ascii.backend import Message
        items = (await self.forum_call('forum_scheduled', int(peer), int(thread_root))
                 if thread_root is not None and self.is_forum_chat(peer)
                 else await asyncio.wait_for(self.backend.scheduled_history(peer), 30))
        result = []
        for raw in items:
            try:
                message = self.backend.message(raw) if hasattr(self.backend, 'message') else raw
            except Exception:
                continue
            data = self.message_json(message) if isinstance(message, Message) else None
            if data is not None and (thread_root is None or (data.get('topic_id') or data['thread_root']) == thread_root):
                data['scheduled'] = _timestamp(getattr(raw, 'date', None))
                data['sender_name'] = data.get('sender') or ''
                data['repeat_period'] = int(getattr(raw, 'schedule_repeat_period', 0) or 0)
                data['silent'] = bool(getattr(raw, 'silent', False))
                # 4.3: «Send when online» waits here with Telegram's special date instead of a time.
                data['when_online'] = data['scheduled'] == SCHEDULED_ONLINE_DATE
                # 4.3: the words an edit starts from (a text or a caption), or None where none can go.
                fixed = any(getattr(raw, name, None) for name in UNCAPTIONED_MEDIA)
                data['words'] = None if fixed else self.text(getattr(raw, 'message', None) or '')
                result.append(data)
        return result

    async def api_scheduled_edit(self, peer, id, schedule, text=None, spans=(), emojis=(), custom=(), media=None):
        """4.3: a message for later with new words (``text``; None keeps them), a new time (``schedule``, the
        page's local time as in ``api_send``) or both; the list that is left. The time always goes: Telegram
        tells a scheduled message from a sent one with the same number only by it."""
        from tg_ascii.outbox import schedule_moment
        moment = scheduled_at(schedule)
        if moment is None:
            raise ValueError('The scheduled time must be in the future.')
        entities = None
        if text is not None:
            text = str(text)
            if spans or emojis or custom:
                formats, custom_spans = self.outgoing_format(text, spans, custom, emojis, keep_pre=True)
                entities = outgoing_entities(text, formats, custom_spans)
        # A staged photo, video or file takes the place of the message's own (Telegram allows it while it waits).
        file = str(self.staged(media)) if media else None
        await asyncio.wait_for(self.backend.edit_scheduled(int(peer), int(id), schedule_moment(moment), text, entities,
                                                           file=file), UPLOAD_EDIT_TIMEOUT if file else 30)
        if file:
            self.staged(media).unlink(missing_ok=True)
        return await self.api_scheduled(peer)

    async def api_scheduled_action(self, peer, id, send_now=False):
        await asyncio.wait_for(self.backend.change_scheduled(peer, int(id), bool(send_now)), 30)
        return await self.api_scheduled(peer)

    # -- contact card (desktop: contact_tools) -------------------------------------
    async def api_contact_note(self, peer, text):
        from telethon import functions, types, utils
        client = self.backend.client
        user = utils.get_input_user(await client.get_input_entity(peer))
        note = types.TextWithEntities(text=str(text or '')[:4096], entities=[])
        await asyncio.wait_for(client(functions.contacts.UpdateContactNoteRequest(user, note)), 30)
        return True

    async def api_suggest_birthday(self, peer, day, month, year=None):
        from datetime import date
        from telethon import functions, types, utils
        day, month, year = int(day), int(month), int(year) if year else None
        date(year or 2000, month, day)  # a real calendar date (29 Feb with no year is fine)
        client = self.backend.client
        user = utils.get_input_user(await client.get_input_entity(peer))
        await asyncio.wait_for(client(functions.users.SuggestBirthdayRequest(user, types.Birthday(day=day, month=month, year=year))), 30)
        return True

    async def api_contact_photo(self, peer, key=None, suggest=False):
        """Suggest a profile photo to a person, or set one only this account sees
        (key=None and suggest=False removes that personal photo). Desktop: contact_tools."""
        from telethon import functions, utils
        client = self.backend.client
        user = utils.get_input_user(await client.get_input_entity(peer))
        path = self.staged(key) if key else None
        try:
            uploaded = await client.upload_file(str(path)) if path else None
            # save: set (with a file) or remove (without) the personal photo; suggest: propose one.
            await asyncio.wait_for(client(functions.photos.UploadContactProfilePhotoRequest(
                user, suggest=bool(suggest) or None, save=None if suggest else True, file=uploaded)), 60)
        except Exception as exc:
            print('contact photo:', type(exc).__name__, exc, flush=True)
            raise
        finally:
            if path is not None:
                path.unlink(missing_ok=True)
        if not suggest:
            self.forget_avatar(int(peer))
        return True

    # -- translation and Telegram AI (desktop: message_tools, desktop_tools) --------
    def text_entities_json(self, value):
        """Translated / AI text with its custom emoji, for the page."""
        return self.display_translation(translated_content(value))

    def display_translation(self, content):
        raw = content['text']
        shown = self.text(raw)
        return {'text': shown, 'emojis': content.get('emojis') or [],
                'formats': (content.get('formats') or []) if shown == raw else []}

    def translations(self):
        """This account's automatic chat translations (chat_translations.py)."""
        from .chat_translations import ChatTranslations
        store = self.__dict__.get('_translations')
        if store is None or store[0] != self.account:
            store = (self.account, ChatTranslations(self.root / 'mobile', self.account))
            self._translations = store
        return store[1]

    def translation_key(self, peer, thread_root):
        if thread_root is None:
            return int(peer)
        if type(thread_root) is not int or thread_root <= 0:
            raise ValueError('Invalid discussion thread.')
        return f'{int(peer)}/{thread_root}'

    def translation_scope(self):
        presentation = self.stored_appearance().get('presentation')
        scope = presentation.get('translation_scope') if isinstance(presentation, dict) else None
        return scope if scope in ('sent', 'received') else 'all'

    @staticmethod
    def translation_in_scope(message, scope):
        return scope == 'all' or bool(message.outgoing) == (scope == 'sent')

    def translation_state(self, peer, messages, thread_root=None):
        key = self.translation_key(peer, thread_root)
        store = self.translations()
        language = store.language(key)
        translated = {}
        if language:
            scope = self.translation_scope()
            cached = store.lookup(key, language, ((m.id, m.raw_text or m.text) for m in messages
                                                   if self.translation_in_scope(m, scope)))
            for ident, value in cached.items():
                translated[str(ident)] = self.display_translation(value)
        return {'translate': language, 'translated': translated}

    async def api_set_chat_translation(self, peer, language=None, thread_root=None, window_peer=None):
        """Translate this conversation automatically (Premium) into language, or stop."""
        from tg_ascii.i18n import tr
        from tg_ascii.secret_chats import is_secret_peer

        peer = int(peer)
        key = self.translation_key(peer, thread_root)
        account, backend = self.account, self.backend
        if is_secret_peer(peer):
            raise ValueError('Secret chat messages cannot be translated by Telegram.')
        if language and (backend is None or not await asyncio.wait_for(backend.premium_enabled(), 20)):
            raise ValueError(tr('Automatic chat translation requires Telegram Premium.'))
        if self.account != account or self.backend is not backend:
            raise ValueError('The active account changed.')
        if thread_root is not None and self.discussion_view(window_peer)[0] != (account, peer, thread_root):
            raise ValueError('The active discussion changed.')
        store = self.translations()
        store.set_language(key, str(language) if language else None)
        messages = self.histories.get(peer) or () if thread_root is None else self.discussion_view(window_peer)[1].values()
        result = self.translation_state(peer, messages, thread_root)
        self.emit('chat_translation', {'account': account, 'peer': peer, 'thread_root': thread_root, **result})
        return result

    async def api_translate(self, peer, ids, language, chat=False, thread_root=None, window_peer=None):
        """Telegram translation, with local caching for automatic translation."""
        from tg_ascii.secret_chats import is_secret_peer

        peer, language = int(peer), str(language)
        if is_secret_peer(peer):
            raise ValueError('Secret chat messages cannot be translated by Telegram.')
        ids = [int(item) for item in ids][:200]
        account, backend = self.account, self.backend
        if not chat:
            result = await asyncio.wait_for(backend.translate_messages(peer, ids, language, premium=False), 120)
            return {str(ident): self.text_entities_json(value) for ident, value in result.items()}
        key = self.translation_key(peer, thread_root)
        context, discussion = self.discussion_view(window_peer)
        if thread_root is not None and context != (self.account, peer, thread_root):
            raise ValueError('The active discussion changed.')
        messages = discussion.values() if thread_root is not None else self.histories.get(peer) or ()
        store = self.translations()
        if store.language(key) != language:
            return {}
        scope = self.translation_scope()
        requested = set(ids)
        texts = {m.id: (m.raw_text or m.text or '') for m in messages
                 if m.id in requested and self.translation_in_scope(m, scope)}
        if scope != 'all':
            ids = [ident for ident in ids if ident in texts]
            if not ids:
                return {}
        found, missing = {}, []
        saved = store.lookup(key, language, texts.items())
        for ident in ids:
            cached = saved.get(ident)
            if cached is not None:
                found[str(ident)] = self.display_translation(cached)
            else:
                missing.append(ident)
        if missing:
            result = await asyncio.wait_for(backend.translate_messages(peer, missing, language, premium=True), 120)
            if (self.account != account or self.backend is not backend or store.language(key) != language
                    or self.translation_scope() != scope):
                return {}
            current = self.discussion_view(window_peer)[1].values() if thread_root is not None else self.histories.get(peer) or ()
            if thread_root is not None and self.discussion_view(window_peer)[0] != context:
                return {}
            current_texts = {m.id: (m.raw_text or m.text or '') for m in current
                             if m.id in texts and self.translation_in_scope(m, scope)}
            found = {k: v for k, v in found.items() if current_texts.get(int(k)) == texts.get(int(k))}
            rows = []
            for ident, value in result.items():
                if int(ident) not in missing or (int(ident) in texts and
                        current_texts.get(int(ident)) != texts[int(ident)]):
                    continue
                content = translated_content(value)
                found[str(ident)] = self.display_translation(content)
                if int(ident) in texts and current_texts.get(int(ident)) == texts[int(ident)]:
                    rows.append((int(ident), texts[int(ident)], content))
            store.store(key, language, rows)
        return found

    async def api_summarize(self, peer, id, language):
        result = await asyncio.wait_for(self.backend.summarize_message(int(peer), int(id), str(language)), 90)
        return self.text_entities_json(result)

    async def api_compose_ai(self, text, mode='proofread', language='en', emojis=()):
        """Proofread, add emoji or translate the text being written (Telegram AI)."""
        spans, position = [], 0
        for ident, alt in emojis or ():  # match successive occurrences of each fallback
            start = str(text).find(alt, position)
            if start >= 0:
                spans.append((start, start + len(alt), int(ident), alt))
                position = start + len(alt)
        result = await asyncio.wait_for(self.backend.compose_ai(str(text), (), spans, str(mode), str(language)), 90)
        return self.text_entities_json(result)

    async def api_premium(self):
        return {'premium': bool(await asyncio.wait_for(self.backend.premium_enabled(), 20))}

    # -- channel comments (desktop: discussion threads) -------------------------------
    def discussion_view(self, window_peer=None):
        if window_peer is None:
            return self.open_discussion, self.discussion_messages
        return self.window_discussions.get(window_peer, (None, {}))

    def active_discussions(self):
        return [self.discussion_view(), *self.window_discussions.values()]

    async def api_comments(self, peer, id, window_peer=None):
        """Open the post's discussion in the requesting window."""
        if window_peer is None:
            self.open_revision += 1
            revision = self.open_revision
        else:
            if window_peer not in self.window_peers:
                raise ValueError('The chat window is no longer open.')
            revision = object()
            self.window_revisions[window_peer] = revision

        def current():
            active = self.open_revision if window_peer is None else self.window_revisions.get(window_peer)
            return active == revision and not self.locked

        account, backend = self.account, self.backend
        if window_peer is None:
            self._opening_thread = (revision, int(peer))
        try:
            found = await asyncio.wait_for(backend.discussion_message(int(peer), int(id)), 30)
            if not current():
                raise ValueError('The active conversation changed.')
            group, root = found['peer'], found['root_id']
            if window_peer is not None and window_peer not in (int(peer), group):
                raise ValueError('The chat window is no longer open.')
            page = await asyncio.wait_for(backend.discussion_history(group, root), 30)
        finally:
            if window_peer is None and self._opening_thread == (revision, int(peer)):
                self._opening_thread = None
        if self.account != account or self.backend is not backend:
            raise ValueError('The active account changed.')
        if not current():
            raise ValueError('The active conversation changed.')
        discussion = [found['root'], *page]
        context = (account, group, root)
        messages = {message.id: message for message in discussion}
        if window_peer is None:
            self._discussion_source = int(peer)
            self.open_discussion, self.discussion_messages = context, messages
            self.open_peer = None
        else:
            self.window_discussions[window_peer] = (context, messages)
        self.loop.create_task(self._read_comments(backend, group, root, list(page)))
        return {'peer': group, 'root_id': root, 'root': self.message_json(found['root']),
                'draft': self.draft_record(group, root), 'outbox': [item for item in self.outbox_items(account, group)['items'] if item['thread_root'] == root],
                'messages': [item for item in self.peer_styles.rows(self, group, page) if item],
                'next': page.next_offset, 'more': page.more, **self.translation_state(group, discussion, root)}

    async def api_comments_older(self, peer, root_id, offset, window_peer=None):
        peer, root_id = int(peer), int(root_id)
        account, backend = self.account, self.backend
        page = await asyncio.wait_for(backend.discussion_history(peer, root_id, int(offset)), 30)
        if self.account != account or self.backend is not backend:
            raise ValueError('The active account changed.')
        context, messages = self.discussion_view(window_peer)
        if context == (account, peer, root_id):
            messages.update((message.id, message) for message in page)
        return {'messages': [item for item in self.peer_styles.rows(self, peer, page) if item],
                'next': page.next_offset, 'more': page.more, **self.translation_state(peer, page, root_id)}

    async def _read_comments(self, backend, peer, root_id, messages):
        if self.in_background or self.locked or backend is not self.backend or not any(
                context == (self.account, peer, root_id) for context, _ in self.active_discussions()):
            return
        try:
            newest = max((m.id for m in messages), default=0)
            if newest:
                if self.is_forum_chat(peer):
                    await backend.forum_mark_read(peer, root_id, newest)
                else:
                    await backend.read_discussion(peer, root_id, newest)
        except Exception:
            pass

    # -- call history (desktop: Calls list) ---------------------------------------
    async def enable_call_manager(self):
        if (self.stage != 'ready' or self.backend is None or self.native_call_available is None
                or getattr(self, 'switching_account', False)):
            return
        async with self.call_manager_lock:
            if self.call_manager is not None or not await asyncio.to_thread(self.native_call_available):
                return
            from tg_ascii.calls import CallManager
            backend = self.backend
            if backend is None or self.stage != 'ready' or getattr(self, 'switching_account', False):
                return
            factory = self.native_call_manager or CallManager
            manager = factory(backend.client, self.on_native_call,
                                  engine_factory=self.native_call_engine, available=self.native_call_available)
            await manager.enable()
            self.call_manager = manager

    def on_native_call(self, snapshot):
        self.emit('native_call', self.call_json(snapshot))
        if self.native_callkit_update is not None:
            chat = next((item for item in self.chats if item.id == snapshot.get('peer')), None)
            name = self.text(chat.name) if chat is not None and not self.locked else ''
            self.native_callkit_update({**snapshot, 'name': name})
        if self.native_telecom is not None:
            manager = self.call_manager
            token = snapshot.get('token')

            async def control(answer):
                if self.call_manager is not manager or not manager or manager.snapshot.get('token') != token:
                    return
                phase = manager.snapshot.get('state')
                if answer:
                    if phase == 'incoming' and not self.locked and not self.in_background:
                        await self.api_call_action('accept', token=token)
                elif phase not in ('idle', 'ended'):
                    await manager.decline(token=token)

            def schedule(answer):
                future = asyncio.run_coroutine_threadsafe(control(answer), self.loop)
                future.add_done_callback(lambda result: result.exception() if not result.cancelled() else None)

            self.native_telecom(snapshot, lambda: schedule(True), lambda: schedule(False))
        self.sync_incoming_call_notification()

    def sync_incoming_call_notification(self):
        notify = self.native_incoming_call
        if notify is None:
            return
        manager = self.call_manager
        snapshot = manager.snapshot if manager else {}
        token = snapshot.get('token')
        notice = None
        if token and snapshot.get('state') == 'incoming' and (self.in_background or self.locked):
            if not self.prefs or self.prefs.values.get('notifications', True):
                notice = (manager, token)
        if notice == self._incoming_call_notice:
            return
        self._incoming_call_notice = notice
        if notice is None:
            notify(None, None)
            return

        async def decline():
            if self.call_manager is manager and manager.snapshot.get('token') == token:
                if manager.snapshot.get('state') == 'incoming':
                    await manager.decline(token=token)

        def schedule_decline():
            future = asyncio.run_coroutine_threadsafe(decline(), self.loop)
            future.add_done_callback(lambda result: result.exception() if not result.cancelled() else None)

        notify(token, schedule_decline)

    async def close_call_manager(self):
        if getattr(self, '_story_live', None):
            from .story_live import leave_broadcast
            try:
                await leave_broadcast(self)
            except Exception:
                pass  # The device must always release the camera and microphone.
        if getattr(self, 'call_pip', None):
            self.call_pip.close()
        async with self.call_manager_lock:
            manager, self.call_manager = self.call_manager, None
            if self.native_telecom is not None:
                self.native_telecom({}, None, None)
            self.sync_incoming_call_notification()
            if self.native_callkit_update is not None:
                self.native_callkit_update({})
            group, self.group_call_manager = self.group_call_manager, None
            self._channel_calls = None
            for item in (group, manager):
                if item:
                    await item.close()

    def call_json(self, snapshot):
        return {**snapshot, 'can_pip': bool(getattr(self, 'call_pip', None)), 'can_share_screen': hasattr(self.call_manager, 'share_screen')}

    async def api_call_state(self):
        await self.enable_call_manager()
        manager = self.call_manager
        return {'available': manager is not None, 'call': self.call_json(manager.snapshot) if manager else None}

    async def api_call_action(self, action, peer=None, token=None, video=False, value=False):
        return await self._call_action(action, peer, token, video, value)

    async def _call_action(self, action, peer=None, token=None, video=False, value=False, *, from_system=False):
        from tg_ascii.i18n import tr
        await self.enable_call_manager()
        manager = self.call_manager
        if manager is None:
            raise ValueError(tr('Calls are unavailable on this device.'))
        if action != 'start' and (not token or token != manager.snapshot['token']):
            raise ValueError(tr('This call is no longer active'))
        if action in ('start', 'accept') or (action == 'camera' and value):
            await self.native_call_permission(value if action == 'camera' else video)
            if self.call_manager is not manager or self.locked:
                raise ValueError(tr('This call is no longer active'))
        if action == 'accept' and not from_system and self.native_callkit_answer is not None:
            result = await self.native_callkit_answer(token, video)
            if result is not None:
                return result
        if action == 'start':
            await manager.start(int(peer), video)
        elif action == 'accept':
            await manager.accept(peer, video, token=token)
        elif action == 'end':
            await manager.decline(peer, token=token)
        elif action == 'mute':
            await manager.mute(value, token=token)
        elif action == 'screen' and hasattr(manager, 'share_screen'):
            await manager.share_screen(bool(value), token=token)
        elif action == 'camera':
            if manager.snapshot.get('screen'):
                raise ValueError(tr('Stop sharing screen'))
            await manager.set_camera(value, token=token)
        else:
            raise ValueError('call action')
        return self.call_json(manager.snapshot)

    async def api_call_pip(self, token, group=False):
        pip = getattr(self, 'call_pip', None)
        return bool(pip and await pip.open(token, group))

    async def api_call_frames(self, token):
        if getattr(self, 'call_pip', None) and self.call_pip.matches(token):
            return {}
        manager = self.call_manager
        if manager is None or manager.snapshot['token'] != token:
            return {}
        from .android_calls import frame_jpeg
        frames = {'remote': manager.take_frame(), 'local': manager.take_local_frame()}
        encoded = await asyncio.gather(*(asyncio.to_thread(frame_jpeg, frame)
                                         for frame in frames.values() if frame and frame['token'] == token))
        if self.locked or self.call_manager is not manager or manager.snapshot['token'] != token:
            return {}
        return dict(zip((key for key, frame in frames.items() if frame and frame['token'] == token), encoded))

    # -- group voice/video chats and conferences (desktop: calls_group, channel_calls) --
    async def enable_group_call_manager(self):
        if self.stage != 'ready' or self.backend is None or self.native_group_call_manager is None:
            return None
        async with self.call_manager_lock:
            if self.group_call_manager is None:
                if not await asyncio.to_thread(self.native_call_available):
                    return None
                backend = self.backend
                manager = self.native_group_call_manager(
                    backend.client, lambda snapshot: self.emit('group_call', self.group_call_json(snapshot)),
                    available=self.native_call_available)
                await manager.enable()
                if self.backend is not backend or self.stage != 'ready':
                    await manager.close()
                    return None
                self.group_call_manager = manager
            return self.group_call_manager

    def group_call_json(self, snapshot):
        if not snapshot:
            return None
        manager = self.group_call_manager
        live_peer = getattr(manager, 'live_peer', None)
        if live_peer is not None:
            snapshot = {**snapshot, 'peer':live_peer, 'live_story':True}
        chat = next((item for item in self.chats if item.id == snapshot.get('peer')), None)
        return {**snapshot, 'name': self.text(chat.name) if chat else '',
                'conference': bool(manager and manager.conference),
                'can_pip': bool(getattr(self, 'call_pip', None)),
                'can_manage': bool(manager and manager.can_manage),
                'can_share_screen': bool(live_peer is None and manager and hasattr(manager, 'share_screen'))}

    def channel_calls(self):
        from tg_ascii.channel_calls import ChannelCalls
        client = self.backend.client
        if self._channel_calls is None or self._channel_calls.client is not client:
            self._channel_calls = ChannelCalls(client)
        return self._channel_calls

    async def api_group_call_state(self):
        manager = await self.enable_group_call_manager()
        return {'available': manager is not None,
                'call': self.group_call_json(manager.snapshot) if manager else None}

    async def api_group_call_info(self, peer):
        """Whether the group or channel has a voice/video chat now, and what you may do."""
        from tg_ascii.i18n import tr
        manager = await self.enable_group_call_manager()
        if manager is None:
            raise ValueError(tr('Calls are unavailable on this device.'))
        info = await asyncio.wait_for(self.channel_calls().info(int(peer)), 25)
        scheduled = info.get('scheduled')
        return {**info, 'scheduled': _timestamp(scheduled) if scheduled else None,
                'title': self.text(info.get('title') or '')}

    async def api_conference_invitation(self, peer, message):
        """A conference invitation message: whether it can still be joined."""
        from tg_ascii.conference_invitations import invitation
        info = await asyncio.wait_for(invitation(self.backend, int(peer), int(message)), 25)
        return {**info, 'title': self.text(info.get('title') or ''),
                'participants': [self.text(name) for name in info.get('participants') or ()][:20]}

    async def api_group_call_manage(self, peer, call_id, action, value=None):
        """Administrators: end, start or cancel a scheduled call, or (anyone) be
        notified when it starts, without joining it (desktop: Channel calls)."""
        from tg_ascii.i18n import tr
        if action not in ('end', 'start', 'cancel', 'subscribe'):
            raise ValueError('group call action')
        if self.backend is None:
            raise ValueError(tr('Calls are unavailable on this device.'))
        await asyncio.wait_for(self.channel_calls().change(
            int(peer), int(call_id), action, **({'enabled': bool(value)} if action == 'subscribe' else {})), 25)
        return await self.api_group_call_info(peer)

    async def api_group_call_action(self, action, peer=None, token=None, video=False, value=None,
                                    user=None, title=None, message=None):
        from tg_ascii.i18n import tr
        manager = await self.enable_group_call_manager()
        if manager is None:
            raise ValueError(tr('Calls are unavailable on this device.'))
        starts = {'join': {}, 'create': {'create': True}, 'conference': {'conference': True},
                  'invitation': {'conference': int(message or 0)}}
        if action in starts:
            if self.call_manager is not None and self.call_manager.snapshot.get('state') not in ('idle', 'ended'):
                raise ValueError(tr('Another call is already active'))
            if action == 'invitation' and not message:
                raise ValueError('call invitation')
            await manager.start(int(peer), video=bool(video), **starts[action])
            return self.group_call_json(manager.snapshot)
        if not token or token != manager.snapshot.get('token'):
            raise ValueError(tr('This call is no longer active'))
        if getattr(manager, 'live_peer', None) is not None:
            allowed = {'leave', 'view', 'participant_volume'}
            if not manager.view_only:
                allowed.update(('end_all', 'mute', 'camera'))
            if action not in allowed:
                raise ValueError(tr('This call is no longer active'))
        stream = getattr(self, '_story_live', None)
        if (action in ('leave', 'end_all') and stream and stream.manager is manager
                and stream.group_token == token and not stream.ended):
            await self.api_story_live(self.account, 'stop', token=stream.token)
            return self.group_call_json(manager.snapshot)
        if action == 'leave':
            await manager.hangup(token=token)
        elif action == 'end_all':
            await manager.end_for_everyone(token=token)
        elif action == 'mute':
            await manager.mute(bool(value), token=token)
        elif action == 'screen' and hasattr(manager, 'share_screen'):
            await manager.share_screen(bool(value), token=token)
        elif action == 'camera':
            if manager.snapshot.get('screen'):
                raise ValueError(tr('Stop sharing screen'))
            if value:
                await self.native_call_permission(True)
            await manager.set_camera(bool(value), token=token)
        elif action == 'raise_hand':
            me = await self.backend.client.get_me(input_peer=False)
            await manager.participant_action(me.id, token=token, raise_hand=bool(value))
        elif action == 'mute_participant':
            await manager.participant_action(int(user), token=token, muted=bool(value))
        elif action == 'participant_volume':
            if type(value) is not int or not 0 <= value <= 200:
                raise ValueError(tr('Invalid local volume'))
            await manager.local_participant_volume(int(user), token=token, volume=value * 100)
        elif action == 'invite':
            await manager.invite(int(user), token=token)
        elif action == 'view':
            await manager.view_participant(int(user), token=token, screen=bool(value))
        elif action == 'title':
            await manager.edit_title(str(title or ''), token=token)
        elif action == 'join_muted':
            await manager.set_join_muted(bool(value), token=token)
        elif action == 'record':
            await manager.set_recording(bool(value), token=token, title=str(title or ''))
        else:
            raise ValueError('group call action')
        return self.group_call_json(manager.snapshot)

    async def api_group_call_details(self, token, offset=0):
        """Participants (and pending invitations) plus the call's settings."""
        manager = self.group_call_manager
        if manager is None or manager.snapshot.get('token') != token:
            return {'items': [], 'next': None, 'control': {}}
        page = await manager.participants(token=token, offset=int(offset or 0))
        control = await manager.control_info(token=token)
        scheduled = control.get('scheduled')
        control = {**control, 'title': self.text(control.get('title') or ''),
                   'scheduled': _timestamp(scheduled) if scheduled else None}
        items = [{**item, 'name': self.text(item.get('name') or '')} for item in page['items']]
        return {'items': items, 'next': page['next'], 'control': control}

    async def api_group_call_frames(self, token):
        if getattr(self, 'call_pip', None) and self.call_pip.matches(token):
            return {}
        manager = self.group_call_manager
        if manager is None or manager.snapshot.get('token') != token:
            return {}
        from .android_calls import frame_jpeg
        local = manager.take_local_frame()
        grid = manager.video_grid
        tiles = []
        if grid:
            frames = manager.take_frames()
            tiles = [str(ssrc) for ssrc in manager.active_tiles()]
        else:
            frame = manager.take_frame()
            frames = {'remote': frame} if frame else {}

        def encode():
            images = {str(ssrc): frame_jpeg(frame, 240 if len(tiles) > 1 else 480)
                      for ssrc, frame in frames.items() if frame['token'] == token}
            result = {'tiles': tiles, 'cameras': images} if grid else images
            if local and local['token'] == token:
                result['local'] = frame_jpeg(local)
            return result

        result = await asyncio.to_thread(encode)
        if self.locked or self.group_call_manager is not manager or manager.snapshot.get('token') != token:
            return {}
        return result

    async def api_calls(self, offset=None, missed=False, account=None):
        from tg_ascii.call_outcomes import LABELS
        from tg_ascii.i18n import tr

        self.check_active_account(account)
        owner, backend = self.account, self.backend
        result = await asyncio.wait_for(backend.call_history(offset, bool(missed)), 30)
        self.check_backend_context(owner, backend)
        items = []
        for item in result['items']:
            outcome = item.get('outcome')
            label = LABELS.get(outcome) if outcome != 'ended' else None
            items.append({**item, 'name': self.text(item['name']), 'date': _timestamp(item['date']),
                          'outcome_label': tr(label) if label else ''})
        return {**result, 'items': items}

    async def api_call_link(self, account, action, token=None):
        """Keep the call handle private and bind revocation to the creating account."""
        from .call_links import create_link, revoke_link
        from .native_ui import qr_matrix

        backend = self.backend
        if not account or not backend or not self.feature('calls'):
            raise PermissionError('Calls are unavailable on this device.')
        self.check_backend_context(account, backend)
        links = self.__dict__.setdefault('_created_call_links', {})
        if action == 'create' and token is None:
            link, call = await create_link(backend.client)
            self.check_backend_context(account, backend)
            token = secrets.token_urlsafe(24)
            links[token] = (account, call)
            if len(links) > 64:
                del links[next(iter(links))]
            matrix = await asyncio.to_thread(qr_matrix, link)
            self.check_backend_context(account, backend)
            return {'link': link, 'token': token, 'matrix': matrix}
        if action == 'join' and isinstance(token, str) and links.get(token, (None,))[0] == account:
            call = links[token][1]
            manager = await self.enable_group_call_manager()
            self.check_backend_context(account, backend)
            if manager is None or manager is not self.group_call_manager:
                raise ValueError('Calls are unavailable on this device.')
            if self.call_manager is not None and self.call_manager.snapshot.get('state') not in ('idle', 'ended'):
                raise ValueError('Another call is already active')
            result = await manager.start('me', conference=True, link_call=call)
            self.check_backend_context(account, backend)
            return self.group_call_json(result)
        if action != 'revoke' or not isinstance(token, str) or links.get(token, (None,))[0] != account:
            raise ValueError('This call is no longer active')
        await revoke_link(backend.client, links[token][1])
        links.pop(token, None)
        self.check_backend_context(account, backend)
        return True

    async def api_call_history_delete(self, account, peer=None, ids=None, clear=False, everyone=False):
        """One confirmed call group or a separate, explicit whole-history action."""
        from telethon import functions, types, utils

        backend = self.backend
        if not account or not backend or not self.feature('call_history'):
            raise PermissionError('Call history unavailable.')
        self.check_backend_context(account, backend)
        if type(clear) is not bool or type(everyone) is not bool:
            raise ValueError('Invalid call history request.')
        if clear:
            if peer is not None or ids is not None:
                raise ValueError('Select either a group or the entire call history.')
            previous = None
            while True:
                result = await asyncio.wait_for(backend.client(
                    functions.messages.DeletePhoneCallHistoryRequest(revoke=everyone)), 30)
                self.check_backend_context(account, backend)
                removed = tuple(result.messages)
                if removed:
                    self.on_change(account, 'delete', (None, removed))
                if not result.offset:
                    return True
                if not removed or removed == previous:
                    raise RuntimeError('Call history did not advance.')
                previous = removed

        if (type(peer) is not int or not peer or not isinstance(ids, list) or not 1 <= len(ids) <= 100
                or any(type(i) is not int or i <= 0 for i in ids)):
            raise ValueError('Invalid call history selection.')
        ids = list(dict.fromkeys(ids))
        # Non-channel message IDs are account-wide. Confirm both the peer and
        # service action before letting a stale selection reach delete_messages.
        messages = await asyncio.wait_for(backend.client.get_messages(peer, ids=ids), 30)
        self.check_backend_context(account, backend)
        actions = (types.MessageActionPhoneCall, types.MessageActionConferenceCall)
        if ({m.id for m in messages if isinstance(getattr(m, 'action', None), actions)
                and utils.get_peer_id(m.peer_id) == peer} != set(ids)):
            raise ValueError('This message is no longer available in this chat.')
        await asyncio.wait_for(backend.client.delete_messages(peer, ids, revoke=everyone), 30)
        self.check_backend_context(account, backend)
        self.on_change(account, 'delete', (peer, tuple(ids)))
        return True

    # -- Telegram Premium (desktop: profile customization, privacy) ----------------------
    async def api_premium_settings(self):
        from tg_ascii.profile_customization import color_options
        backend = self.backend
        me = await asyncio.wait_for(backend.client.get_me(), 20)
        premium = bool(getattr(me, 'premium', False))
        status = getattr(me, 'emoji_status', None)
        cached = getattr(getattr(backend, 'account_profile', None), 'user', None)
        # Some server responses confirm the change without a separate status update.
        if (cached is not None and backend is self.backend and cached.id == me.id
                and getattr(cached, 'emoji_status', None) != status):
            self.on_change(self.account, 'emoji_status', (me.id, status))
        until = getattr(status, 'until', None)

        # Telegram's seven built-in name colours come without a palette.
        builtin = {0: [0xe17076], 1: [0xfaa774], 2: [0xa695e7], 3: [0x7bc862], 4: [0x6ec9cb], 5: [0x65aadd], 6: [0xee7aae]}

        def colors(items):
            result = []
            for item in items:
                palette = []
                for source in (getattr(item, 'colors', None), getattr(item, 'dark_colors', None)):
                    palette = (getattr(source, 'colors', None) or getattr(source, 'bg_colors', None)
                               or getattr(source, 'palette_colors', None) or [])
                    if palette:
                        break
                palette = palette or builtin.get(item.color_id, [])
                result.append({'id': item.color_id, 'colors': ['#%06x' % (value & 0xFFFFFF) for value in palette[:3]]})
            return result
        try:
            names, profiles = await asyncio.gather(color_options(backend), color_options(backend, profile=True))
        except Exception:
            names, profiles = [], []
        try:
            privacy = await asyncio.wait_for(backend.global_privacy(), 20)
        except Exception:
            privacy = None
        return {'premium': premium,
                'emoji_status': {'id': str(getattr(status, 'document_id', '') or ''), 'until': until.timestamp() if until else None}
                if getattr(status, 'document_id', None) else None,
                'name_color': getattr(getattr(me, 'color', None), 'color', None),
                'profile_color': getattr(getattr(me, 'profile_color', None), 'color', None),
                'name_colors': colors(names), 'profile_colors': colors(profiles),
                'privacy': {key: bool(getattr(privacy, key, False)) for key in
                            ('hide_read_marks', 'archive_and_mute_new_noncontact_peers', 'new_noncontact_peers_require_premium')}
                if privacy is not None else None}

    async def api_set_emoji_status(self, id=None, duration=None):
        from tg_ascii.profile_customization import set_native
        value = None
        if id:
            value = int(id)
            if duration:
                value = {'document_id': int(id), 'until': int(time.time() + int(duration))}
        await asyncio.wait_for(set_native(self.backend, 'emoji_status', value), 30)
        return await self.api_premium_settings()

    async def api_set_color(self, field, color=None):
        from tg_ascii.profile_customization import set_native
        if field not in ('name_color', 'profile_color'):
            raise ValueError(field)
        await asyncio.wait_for(set_native(self.backend, field, {'color': int(color)} if color is not None else None), 30)
        return await self.api_premium_settings()

    async def api_global_privacy(self, changes):
        await asyncio.wait_for(self.backend.save_global_privacy({str(key): bool(value) for key, value in dict(changes).items()}), 30)
        return await self.api_premium_settings()

    # -- articles and checklists (desktop: advanced messaging) ---------------------------
    async def api_send_article(self, peer, source, format='markdown', rtl=False, noautolink=False, reply_to=None, account=None, thread_root=None, topic_id=None):
        reply_to = self.send_reply(peer, reply_to, thread_root, account)
        if topic_id is not None:
            reply_to = await self.forum_call('forum_reply', int(peer), int(topic_id),
                                           reply_to if reply_to != thread_root else None, account=account)
        from telethon import errors
        from tg_ascii.i18n import tr
        try:
            await asyncio.wait_for(self.backend.send_article(int(peer), str(source), format=str(format), rtl=bool(rtl),
                                                             noautolink=bool(noautolink), reply_to=reply_to), 60)
        except errors.RPCError as exc:
            print('article:', type(exc).__name__, exc, flush=True)
            raise ValueError(tr('Telegram did not accept the article') + f' ({getattr(exc, "message", "") or type(exc).__name__}).')
        return True

    async def api_send_checklist(self, peer, title, items, reply_to=None, account=None, thread_root=None, topic_id=None):
        reply_to = self.send_reply(peer, reply_to, thread_root, account)
        if topic_id is not None:
            reply_to = await self.forum_call('forum_reply', int(peer), int(topic_id),
                                           reply_to if reply_to != thread_root else None, account=account)
        await asyncio.wait_for(self.backend.send_checklist(int(peer), str(title), [str(item) for item in items if str(item).strip()][:30],
                                                           reply_to=reply_to), 60)
        return True

    async def api_article(self, peer, id):
        """A whole article: its text and how many photos it has (carousel)."""
        from tg_ascii.rich_articles import rich_article_text
        account, backend = self.account, self.backend
        rich, own = await asyncio.wait_for(backend.article_state(int(peer), int(id)), 60)
        if self.account != account or self.backend is not backend or self.locked:
            raise PermissionError('The active account changed.')
        return {'text': self.text(rich_article_text(rich) or ''), 'photos': len(getattr(rich, 'photos', None) or ()), 'own': own}

    async def article_photo(self, peer, ident, index):
        from telethon import types
        account, backend = self.account, self.backend
        raw, restricted = await self.media_message(peer, ident, account, backend, fresh=True, article=True)
        rich = getattr(raw, 'rich_message', None)
        if rich is None or getattr(rich, 'part', False):
            rich, _own = await backend.article_state(int(peer), int(ident))
        if self.account != account or self.backend is not backend or self.locked:
            raise PermissionError('The active account changed.')
        photos = list(getattr(rich, 'photos', None) or ())
        if not 0 <= index < len(photos):
            raise LookupError('photo')
        media = types.MessageMediaPhoto(photo=photos[index])
        if restricted:
            return await self.transient_media().file(account, backend, peer, ident, raw, False, 'original',
                                                     media=media, variant=('article', index))
        folder = self.media_folder()
        folder.mkdir(parents=True, exist_ok=True, mode=0o700)
        target = folder / f'{int(peer)}-{int(ident)}-a{index}.jpg'
        if not target.is_file():
            await backend.download_media(media, target)
        if self.account != account or self.backend is not backend or self.locked:
            target.unlink(missing_ok=True)
            raise PermissionError('The active account changed.')
        return target

    # -- group and channel management (desktop: community management) ---------------------
    async def api_group_change(self, peer, field, value=None, key=None, account=None):
        """Title, description, photo (staged key; None removes), username, auto-delete,
        slow mode, default permissions, reactions or a new invite link."""
        if account is not None and account != self.account:
            raise ValueError('The active account changed.')
        path = self.staged(key) if field == 'photo' and key else None
        result = await asyncio.wait_for(self.backend.profile_change(int(peer), field, str(path) if path else value), 120)
        if path is not None:
            path.unlink(missing_ok=True)
        if field == 'photo':
            self.forget_avatar(int(peer))
        link = getattr(result, 'link', None)
        return {'link': link} if link else True

    async def api_member(self, peer, user, account=None):
        from tg_ascii.i18n import tr
        from tg_ascii.profile_details import PERMISSIONS
        if account is not None and account != self.account:
            raise ValueError('The active account changed.')
        found = await asyncio.wait_for(self.backend.community_member(int(peer), int(user)), 30)
        rights, banned = found['rights'], found['banned']
        from telethon import types
        entity = found['entity']
        channel = isinstance(entity, types.Channel)
        own_rights = getattr(entity, 'admin_rights', None)
        return {'role': found['role'], 'rank': getattr(found['participant'], 'rank', '') or '',
                'can_admin': found['can_admin'], 'can_ban': found['can_ban'], 'basic': not channel,
                'can_restrict': found['can_ban'] and channel and bool(entity.megagroup),
                'admin_rights': [[key, tr(label), bool(getattr(rights, key, False)),
                                  bool(entity.creator or getattr(own_rights, key, False))]
                                 for key, label in found['fields'].items()],
                'permissions': [[key, tr(label), allowed] for key, label, allowed in permission_rows(banned, PERMISSIONS, tr)],
                'until': int(banned.until_date.timestamp()) if getattr(banned, 'until_date', None) else None}

    async def api_member_admin(self, peer, user, changes, rank=None, account=None):
        if account is not None and account != self.account:
            raise ValueError('The active account changed.')
        await asyncio.wait_for(self.backend.community_admin(int(peer), int(user), changes, rank), 30)
        return True

    async def api_member_restrict(self, peer, user, changes=None, action='restrict', duration=None, account=None):
        from datetime import datetime, timedelta, timezone
        if account is not None and account != self.account:
            raise ValueError('The active account changed.')
        if duration is not None and (type(duration) is not int or not 60 <= duration <= 366 * 86400):
            raise ValueError('Invalid restriction duration.')
        until = datetime.now(timezone.utc) + timedelta(seconds=duration) if duration is not None else None
        await asyncio.wait_for(self.backend.community_restrict(int(peer), int(user), changes,
                                                               action=action, until=until), 30)
        return True

    async def api_community_permissions(self, peer):
        from tg_ascii.i18n import tr
        from tg_ascii.profile_details import PERMISSIONS
        data = await asyncio.wait_for(self.backend.profile(int(peer)), 30)
        if data.get('kind') != 'group' or not data.get('can_ban'):
            raise PermissionError(tr('Telegram does not allow this action for your account.'))
        return permission_rows(data.get('default_banned_rights'), PERMISSIONS, tr)

    async def api_members_add(self, peer, users, account=None):
        if account is not None and account != self.account:
            raise ValueError('The active account changed.')
        result = await asyncio.wait_for(self.backend.community_add(int(peer), users), 60)
        return {'missing': len(getattr(result, 'missing_invitees', ()) or ())}

    async def api_discussion_groups(self, peer):
        result = await asyncio.wait_for(self.backend.discussion_groups(int(peer)), 30)
        return {'linked': result['linked'], 'items': [{**item, 'name': self.text(item['name'])} for item in result['items']]}

    async def api_set_discussion(self, peer, group=None, expected=None, expose=False, migrate=False, account=None):
        if account is not None and account != self.account:
            raise ValueError('The active account changed.')
        await asyncio.wait_for(self.backend.set_discussion_group(int(peer), int(group) if group else None,
                                                                 expected_link=expected, expose_history=bool(expose), migrate=bool(migrate)), 60)
        return True

    async def api_share_contacts(self, target, people, account=None, topic_id=None):
        """Contact cards for people with a phone, a profile link for the rest."""
        from telethon import utils
        self.check_active_account(account)
        backend = self.backend
        client = backend.client
        sent = 0
        for ident in [int(item) for item in people][:50]:
            person = await client.get_entity(ident)
            if self.backend is not backend or self.locked:
                raise ValueError('The contact selection is no longer active.')
            phone = getattr(person, 'phone', None)
            first = getattr(person, 'first_name', '') or utils.get_display_name(person) or str(person.id)
            last = getattr(person, 'last_name', '') or ''
            if phone:
                reply = await self.forum_call('forum_reply', int(target), int(topic_id), account=account) if topic_id is not None else None
                await backend.send_contact_card(int(target), first, last, '+' + str(phone).lstrip('+'), reply_to=reply)
            else:
                username = getattr(person, 'username', None)
                link = f'https://t.me/{username}' if username else f'tg://user?id={person.id}'
                text = f'{utils.get_display_name(person) or first}\n{link}'
                if topic_id is not None:
                    await self.forum_call('forum_send', int(target), int(topic_id), text, account=account)
                else:
                    await backend.send(int(target), text)
            sent += 1
            await asyncio.sleep(0.3)
        return {'sent': sent}

    async def api_members(self, peer, offset=0, query='', admins=False, mode='members'):
        result = await asyncio.wait_for(self.backend.profile_members(int(peer), int(offset), str(query or ''), bool(admins), str(mode)), 30)
        seconds = bool(self.prefs and self.prefs.values.get('show_seconds'))
        from tg_ascii.telegram_actions import peer_activity
        items = []
        for item in result['items']:
            try:
                status = peer_activity(item.get('activity_entity'), seconds)
            except Exception:
                status = ''
            items.append({'id': item['id'], 'name': self.text(item['name']), 'role': item['role'], 'rank': self.text(item.get('rank') or ''),
                          'status': self.text(status or ''), **self.peer_styles.entity(item.get('activity_entity'))})
        return {'items': items, 'next': result['next_offset'], 'more': result['more']}

    async def api_create_community(self, title, about='', channel=False, account=None, forum=False):
        if account is not None and account != self.account:
            raise ValueError('The active account changed.')
        chat = await asyncio.wait_for(self.backend.create_community(title, about, channel, forum=bool(forum)), 60)
        if account is None or account == self.account:
            self.loop.create_task(self.refresh_chats())
        return self.chat_json(chat)

    async def api_create_group(self, title, people):
        title = str(title or '').strip()
        if not title:
            from tg_ascii.i18n import tr
            raise ValueError(tr('Nombre del grupo:'))
        chat, missing = await asyncio.wait_for(self.backend.create_group(title, [int(item) for item in people]), 60)
        return {'id': chat.id, 'name': self.text(chat.name), 'kind': 'group', 'missing': int(missing or 0),
                **self.peer_styles.entity(getattr(chat, 'entity', None))}

    async def api_archive_chat(self, peer, archived):
        return await self._chat_flag(peer, 'archived', bool(archived), self.backend.archive_chat(peer, bool(archived)))

    async def api_mark_unread(self, peer, unread):
        return await self._chat_flag(peer, 'unread_mark', bool(unread), self.backend.set_chat_unread(peer, bool(unread)))

    async def api_search_messages(self, peer, query, thread_root=None, date=None, day_bounds=None):
        account, backend = self.account, self.backend
        if date:
            messages = await self.search_day(backend, int(peer), str(query or '').strip(), str(date), thread_root, day_bounds)
        elif thread_root is not None and self.is_forum_chat(peer):
            messages = await backend.forum_search(peer, thread_root, query)
        elif thread_root is not None:
            messages = await backend.search_discussion(peer, thread_root, query)
        else:
            messages = await backend.search_messages(peer, query)
        if self.account != account or self.backend is not backend:
            raise ValueError('The active account changed.')
        if isinstance(messages, tuple):
            messages = messages[0]
        return [self.message_json(m) for m in messages or []]

    async def search_day(self, backend, peer, query, day, thread_root, day_bounds):
        """Search the device's local day, or find its very first message."""
        from datetime import datetime, timedelta, timezone
        from tg_ascii.secret_chats import is_secret_peer

        midnight = datetime.strptime(day, '%Y-%m-%d')
        if day_bounds is None:
            day_bounds = (int(midnight.timestamp()), int((midnight + timedelta(days=1)).timestamp()))
        lower, upper = day_bounds
        if (type(lower) is not int or type(upper) is not int or not 0 < upper - lower <= 172800
                or abs(lower - midnight.replace(tzinfo=timezone.utc).timestamp()) > 86400):
            raise ValueError('Invalid date range.')
        start, end = (datetime.fromtimestamp(value, timezone.utc) for value in (lower, upper))
        def matches(text):
            return query.casefold() in (text or '').casefold()

        if is_secret_peer(peer):
            manager = backend.secret_chats
            page = manager.history(peer)
            found = []
            while page:
                for message in reversed(page):
                    stamp = _timestamp(message.date)
                    if stamp is None or stamp >= upper:
                        continue
                    if stamp < lower:
                        return found
                    if matches(message.raw_text or message.text):
                        if query:
                            found.append(message)
                            if len(found) == 100:
                                return found
                        else:
                            found = [message]
                page = manager.older_messages(peer, page[0].id)
            return found

        async def collect():
            if query and thread_root is None:
                messages = await backend.client.get_messages(peer, search=query, offset_date=end, limit=100)
                return [item for item in messages if item.date and start <= item.date < end]
            # Telegram's replies iterator ignores the search argument. Apply the
            # text filter to just this thread and day. For a date alone iterate
            # from midnight forwards, so busy chats still land at the first item.
            options = {'offset_date': end if query else start - timedelta(seconds=1), 'reverse': not query}
            if thread_root is not None:
                options['reply_to'] = int(thread_root)
            found = []
            async for item in backend.client.iter_messages(peer, **options):
                if not item.date:
                    continue
                if (query and item.date < start) or (not query and item.date >= end):
                    break
                if start <= item.date < end and matches(item.message):
                    found.append(item)
                    if len(found) >= (100 if query else 1):
                        break
            return found

        found = await asyncio.wait_for(collect(), 30)
        await backend.resolve_missing_senders(found)
        return [backend.message(item) for item in found]

    # settings
    async def api_notify_preferences(self, peer=None):
        from .notification_settings import read_settings
        backend = self.backend
        if peer is None:
            records = await asyncio.wait_for(backend.notification_settings(), 20)
            return {key: read_settings(record, self.system) for key, record in records.items()}
        from telethon import functions, types
        input_peer = await backend.client.get_input_entity(int(peer))
        record = await asyncio.wait_for(backend.client(functions.account.GetNotifySettingsRequest(
            types.InputNotifyPeer(input_peer))), 20)
        return read_settings(record, self.system)

    async def api_save_notify_preferences(self, target, changes, account):
        from .notification_settings import changes_from_web
        if account != self.account:
            raise ValueError('The active account changed.')
        values = changes_from_web(changes)
        backend = self.backend
        await asyncio.wait_for(backend.save_notification_settings(target, values), 20)
        self.check_backend_context(account, backend)
        if self.system == 'iOS' and str(changes.get('sound', '')).startswith('ringtone:'):
            from .notification_tones import prepare
            self.loop.create_task(prepare(backend, account, changes['sound']))
        if values.get('show_previews') is False:
            peer = int(target) if str(target).removeprefix('-').isdigit() else None
            self.forget_notification_chats(account, peer)
        return True

    async def api_notify_exceptions(self):
        """4.3 (punto 21): the chats with their own settings, with their kind and whether they are muted."""
        from . import exceptions
        return await exceptions.notify_exceptions(self)

    async def api_notify_reactions_and_contacts(self):
        from telethon import functions
        from .notification_settings import read_reactions
        client = self.backend.client
        reactions, signups_silent = await asyncio.wait_for(asyncio.gather(
            client(functions.account.GetReactionsNotifySettingsRequest()),
            client(functions.account.GetContactSignUpNotificationRequest()),
        ), 20)
        return {'reactions': read_reactions(reactions), 'contacts_joining': not signups_silent}

    async def api_save_notify_reactions(self, changes, account):
        from telethon import functions
        from .notification_settings import reactions_from_web
        if account != self.account:
            raise ValueError('The active account changed.')
        backend = self._tools_context(account)
        client = backend.client
        current = await asyncio.wait_for(client(functions.account.GetReactionsNotifySettingsRequest()), 20)
        self.check_backend_context(account, backend)
        result = await asyncio.wait_for(client(functions.account.SetReactionsNotifySettingsRequest(
            reactions_from_web(current, changes))), 20)
        self.check_backend_context(account, backend)
        if result is False:
            raise ValueError('Telegram did not save the notification settings.')
        return True

    async def api_ringtones(self):
        """The account's saved notification sounds (Telegram ringtones)."""
        items = await self._account_tool(self.account, 'tone_items')
        return [{**row, 'title': self.text(row['title'])} for row in items]

    async def api_notify_reset(self, account):
        """Telegram's 'Reset all notifications' (exceptions included)."""
        from telethon import functions
        if account != self.account:
            raise ValueError('The active account changed.')
        backend = self._tools_context(account)
        result = await asyncio.wait_for(backend.client(functions.account.ResetNotifySettingsRequest()), 20)
        if result is False:
            raise ValueError('Telegram did not reset the notification settings.')
        backend.invalidate_notification_policy()
        self.check_backend_context(account, backend)
        return True

    async def api_save_notify_contacts(self, enabled, account):
        from telethon import functions
        if account != self.account or type(enabled) is not bool:
            raise ValueError('Invalid notification setting.')
        backend = self._tools_context(account)
        result = await asyncio.wait_for(backend.client(functions.account.SetContactSignUpNotificationRequest(
            silent=not enabled)), 20)
        self.check_backend_context(account, backend)
        if result is False:
            raise ValueError('Telegram did not save the notification settings.')
        return result

    async def api_siri_chats(self, account, peers=None):
        result = self.siri_vocabulary.configure(self, account, peers)
        if peers is None and not self.chats:
            # Validate the account before joining the initial refresh and again
            # after it. An empty offline sheet could erase saved selections.
            backend = self.backend
            if backend is not None:
                await asyncio.wait_for(self.refresh_chats(), 10)
                if self.backend is not backend:
                    raise PermissionError('Account changed.')
                result = self.siri_vocabulary.configure(self, account, None)
            if not self.chats and self.siri_vocabulary.accounts.get(account):
                raise ConnectionError('Connect to Telegram.')
        return result

    async def api_settings(self, values=None):
        if values:
            snapshot = self.settings_snapshot()
            changes = {key: value for key, value in values.items() if key in snapshot
                       and key not in ('advanced_features', 'font_min', 'font_max', 'radius_max', 'color_gradients')}
            if isinstance(values.get('advanced_features'), dict):
                # The desktop's Complex features, on unless turned off here (mobile_features).
                stored = dict(self.prefs.values.get('mobile_features') or {})
                stored.update({key: value for key, value in values['advanced_features'].items()
                               if (key in MOBILE_FEATURES or key in MOBILE_FEATURES_OFF) and type(value) is bool})
                changes['mobile_features'] = stored
            self.prefs.save(changes)
            if any(key.endswith('_color') for key in changes):
                stored = self.stored_appearance().get('color_stops')
                if stored:
                    look = self.appearance()
                    if look['color_stops'] != stored:
                        self.save_appearance(look)
            await self.apply_settings_changes(changes)
        return self.settings_snapshot()

    async def apply_settings_changes(self, changes, request_permission=True):
        from tg_ascii.i18n import set_language
        if 'app_display_name' in changes and getattr(self, 'native_display_name', None):
            self.native_display_name(self.prefs.values.get('app_display_name'))
            if getattr(self, 'native_home_name', None):
                self.native_home_name(self.prefs.values.get('app_display_name'))
        if 'history_retention_days' in changes:
            await asyncio.to_thread(self.prune_histories)
        if 'local_pins' in changes:
            if changes['local_pins'] and self.chats and self.account not in self.local_pins.values:
                self.local_pins.save_order(self.account, [c.id for c in self.chats if c.pinned])
            self.emit('chats', self.visible_chat_rows())
        if changes.get('mobile_features', {}).get('preload_startup'):
            self.loop.create_task(self.preload())
        set_language(self.prefs.values['language'])
        if request_permission and changes.get('notifications') and self.native_notify_permission is not None:
            self.native_notify_permission()
        if 'notifications' in changes:
            self.keep_connected()
            if not self.prefs.values.get('notifications', True) and self.native_notify_disable:
                self.native_notify_disable()
        if changes.get('notify_preview') is False or changes.get('notifications') is False:
            self.forget_notification_chats()
        if 'notify_preview' in changes or 'notifications' in changes:
            await self.sync_push_registration()
        self.apply_keep_loaded()
        self.emit('settings', self.settings_snapshot())
        self.publish_wear_appearance()

    async def api_reset_settings(self, scope, account):
        from .settings_reset import reset_settings
        return await reset_settings(self, scope, account)


    # -- Complex features › Keep more loaded / Prepare content at startup (3.0.0.2) --
    def feature(self, key):
        return bool(self.prefs) and mobile_features(self.prefs.values).get(key, False)

    def keep_loaded(self):
        return self.feature('keep_loaded')

    def apply_keep_loaded(self):
        """Memory budgets and the offline copy follow the switch (shared core)."""
        from tg_ascii import resources
        resources.set_keep_loaded(self.keep_loaded())
        if not self.keep_loaded():
            self.forget_details()

    async def _load_detail(self, key, read):
        """Share only overlapping lookups. A mutation invalidates both stored and outstanding results."""
        account, backend = self.account, self.backend
        self.check_backend_context(account, backend)
        pending = self.__dict__.setdefault('_detail_pending', {})
        scope = account, id(backend), key

        async def load():
            self.check_backend_context(account, backend)
            result = await read()
            self.check_backend_context(account, backend)
            if pending.get(scope) is not asyncio.current_task():
                raise ValueError('The contact changed.')
            return self.remember_detail(key, result)

        result = await _share_read(pending, scope, load)
        self.check_backend_context(account, backend)
        return result

    def cached_detail(self, key):
        """A profile or the contact list asked for a few minutes ago (Keep more loaded)."""
        if not self.keep_loaded():
            return None
        found = self.__dict__.get('detail_cache', {}).get((self.account, key))
        if found is not None and time.monotonic() - found[0] < KEEP_DETAILS:
            return found[1]
        return None

    def remember_detail(self, key, value):
        if self.keep_loaded():
            cache = self.__dict__.setdefault('detail_cache', {})
            cache[(self.account, key)] = (time.monotonic(), value)
            while len(cache) > 200:
                cache.pop(next(iter(cache)))
        return value

    def forget_details(self):
        self.__dict__.pop('detail_cache', None)
        self.__dict__.get('_detail_pending', {}).clear()

    def forget_contact(self, account, peer):
        """4.0: a contact added, changed or deleted; the list and its profile are asked again."""
        cache = self.__dict__.get('detail_cache', {})
        cache.pop((account, 'contacts'), None)
        pending = self.__dict__.get('_detail_pending', {})
        for scope in tuple(pending):
            owner, _, detail = scope
            if owner == account and (detail == 'contacts' or str(detail[1]) == str(peer)):
                pending.pop(scope, None)
        try:
            cache.pop((account, ('profile', int(peer))), None)
        except (TypeError, ValueError):
            pass
        cache.pop((account, ('profile', peer)), None)

    def forget_fresh_histories(self):
        self.__dict__.get('history_fresh', {}).clear()

    # 5.0.1.1: a chat opened while Telegram could not be read (just back from the background, connecting,
    # a timeout) stayed empty until a new message came: its 'history_error' had no answer and nothing read
    # it again. It is read again when the connection is back, and a few seconds later if it already was.
    HISTORY_RETRY_DELAYS = (3, 8, 20)
    HISTORY_PAGE_TIMEOUT = 30

    def _clear_history_retry(self, peer):
        handle = self.__dict__.get('_history_timers', {}).pop(peer, None)
        if handle is not None:
            handle.cancel()
        self.__dict__.get('_history_retries', {}).pop(peer, None)
        self.__dict__.get('_history_waiting', set()).discard(peer)

    def _reset_history_retries(self):
        for handle in self.__dict__.pop('_history_timers', {}).values():
            handle.cancel()
        self.__dict__.pop('_history_retries', None)
        self.__dict__.pop('_history_waiting', None)

    def _history_paused(self, peer):
        return self.in_background and peer not in self.companion_peers

    def _history_still_shown(self, peer):
        return peer in ({self.open_peer} | self.window_peers | self.floating_peers | self.companion_peers)

    def retry_history_later(self, peer):
        """Read `peer` again if it is still on screen: at once when Telegram comes back online, and
        after a short wait while it is online, at most len(HISTORY_RETRY_DELAYS) times in a row."""
        if self.locked or self.stage != 'ready' or not self._history_still_shown(peer):
            return
        self.__dict__.setdefault('_history_waiting', set()).add(peer)
        timers = self.__dict__.setdefault('_history_timers', {})
        if self.connection != 'online' or self._history_paused(peer) or peer in timers:
            return  # foreground / connectivity change will drain pending reads
        retries = self.__dict__.setdefault('_history_retries', {})
        attempt = retries.get(peer, 0)
        if attempt >= len(self.HISTORY_RETRY_DELAYS):
            return
        retries[peer] = attempt + 1
        account, backend = self.account, self.backend

        def again():
            timers.pop(peer, None)
            if (self.account != account or self.backend is not backend or backend is None
                    or peer not in self.__dict__.get('_history_waiting', ())):
                return
            if not self._history_still_shown(peer):
                self._clear_history_retry(peer)
                return
            if self.locked or self.connection != 'online' or self._history_paused(peer):
                return
            self._history_waiting.discard(peer)
            self.loop.create_task(self._read_history_again(peer, account, backend))

        timers[peer] = self.loop.call_later(self.HISTORY_RETRY_DELAYS[attempt], again)

    async def _read_history_again(self, peer, account, backend, *, header=False):
        # The tab or account can change between create_task and its first tick.
        if (self.account != account or self.backend is not backend or self.stage != 'ready'
                or not self._history_still_shown(peer)):
            return
        if self.locked or self.connection != 'online' or self._history_paused(peer):
            self.__dict__.setdefault('_history_waiting', set()).add(peer)
            return
        if header:
            if self.open_peer == peer:
                await self.refresh_header(peer)
            return
        try:
            await self.refresh_history(peer)
        except Exception:
            if self.account == account and self.backend is backend:
                self.retry_history_later(peer)

    def history_when_online(self):
        """The connection is back: read again the chats on screen whose last read failed."""
        waiting = self.__dict__.get('_history_waiting')
        if not waiting or self.backend is None or self.locked:
            return
        for peer in tuple(waiting):
            if self._history_paused(peer):
                continue
            self._clear_history_retry(peer)
            if self._history_still_shown(peer):
                self.loop.create_task(self._read_history_again(peer, self.account, self.backend))
                if peer == self.open_peer:
                    self.loop.create_task(self._read_history_again(peer, self.account, self.backend, header=True))

    async def refresh_history(self, peer):
        """Keep more loaded: a chat reloaded a few minutes ago, with the
        connection up since then (live updates arrived meanwhile), only asks
        Telegram for the messages newer than the last one it has, as the
        official apps do. Otherwise the latest page is read again."""
        from tg_ascii.secret_chats import is_secret_peer
        fresh = self.__dict__.setdefault('history_fresh', {})
        cached = self.histories.get(peer)
        if (self.keep_loaded() and cached and not is_secret_peer(peer) and self.connection == 'online'
                and not self.in_background and time.monotonic() - fresh.get(peer, float('-inf')) < KEEP_FRESH):
            return await self.reload_newer(peer)
        return await self.reload_history(peer)

    async def reload_newer(self, peer):
        backend = self.backend
        previous = self.histories.get(peer)
        if backend is None or not previous:
            return await self.reload_history(peer)
        newest = max(message.id for message in previous)
        key = self.account, id(backend), peer, id(previous), newest
        return await _share_read(self._history_refreshing, key,
                                 lambda: self._reload_newer(peer, backend, previous, newest))

    async def _reload_newer(self, peer, backend, previous, newest):
        if backend is not self.backend or self.histories.get(peer) is not previous:
            return

        async def request():
            raw = await backend.client.get_messages(peer, min_id=newest, limit=100)
            if len(raw) >= 100:
                raise OverflowError('gap')  # many new messages: read the latest page instead
            await backend.resolve_missing_senders(raw)
            messages = [backend.message(item) for item in reversed(raw)]
            maximum = getattr(backend, 'read_max', {}).get(peer, 0)
            for message in messages:
                message.read = message.outgoing and message.id <= maximum
            return messages
        try:
            async with asyncio.timeout(self.HISTORY_PAGE_TIMEOUT):
                arrived = await self.history_page(peer, request(), include_new=True)
        except Exception:
            # Never turn an old account's timeout into a read on its successor.
            if backend is self.backend and self.histories.get(peer) is previous and not self.locked:
                return await self.reload_history(peer)
            return
        if backend is not self.backend or self.histories.get(peer) is not previous:
            return
        self._clear_history_retry(peer)
        known = {message.id for message in previous}
        additions = [message for message in arrived if message.id not in known]
        if not additions:
            return  # nothing new: the screen is already up to date
        previous.extend(additions)
        previous.sort(key=lambda message: message.id)
        del previous[:-400]
        self.emit('history', {'peer': peer, 'messages': self.peer_styles.rows(self, peer, previous),
                              **self.translation_state(peer, previous), **self.unread_after_open(peer, previous)})
        self.schedule_save()

    async def preload(self):
        """Complex features › Prepare content at startup: once per account and
        launch, after the chat list, prepare what the first screens show."""
        account, backend = self.account, self.backend
        done = self.__dict__.setdefault('preloaded_accounts', set())
        if not self.feature('preload_startup') or backend is None or account in done:
            return

        def current():
            return (self.account == account and self.backend is backend and not self.locked
                    and not self.in_background and self.connection == 'online' and self.feature('preload_startup'))
        active = self.__dict__.setdefault('preloading_accounts', set())
        if not current() or not self.chats or account in active:
            return
        active.add(account)
        try:
            await self._prepare_chats(current)
            if current():
                done.add(account)
        finally:
            active.discard(account)

    async def _prepare_chats(self, current):
        from tg_ascii.secret_chats import is_secret_peer
        chats = self.visible_chats()[:80]
        slots = asyncio.Semaphore(3)

        async def gently(work):
            async with slots:
                if not current():
                    work.close()
                    return
                try:
                    await asyncio.wait_for(work, 60)
                except Exception:
                    pass
        # One lane for first pages and two for portraits. Never queue 80 avatar
        # coroutines ahead of a visible chat, or issue reads after an account switch.
        portraits = iter(chats)

        async def avatars():
            for chat in portraits:
                if not current():
                    return
                await gently(self.avatar_file(chat.id))

        async def histories():
            for chat in chats[:12]:
                if not current():
                    return
                if not is_secret_peer(chat.id) and chat.id not in self.__dict__.get('history_fresh', {}):
                    await gently(self.reload_history(chat.id))
                    await asyncio.sleep(0.2)
            await avatars()

        previews_enabled = self.prefs.values.get('photo_previews', True)
        await asyncio.gather(histories(), avatars(), avatars())
        if not current():
            return
        previews = []
        for chat in chats[:12]:
            if is_secret_peer(chat.id):
                continue
            visual = [m for m in self.histories.get(chat.id) or () if m.media_kind in VISUAL_KINDS and m.media is not None]
            previews += [(chat.id, m.id) for m in visual[-6:]]
        if previews_enabled and self.prefs.values.get('inline_media', True):
            await asyncio.gather(*(gently(self.media_file(peer, ident, True)) for peer, ident in previews[:60]))
        emoji = {int(ident) for chat in chats for ident, _ in (self.previews.get(chat.id) or {}).get('emojis') or ()}
        await asyncio.gather(*(gently(self.sticker_file(ident)) for ident in list(emoji)[:80]))


    def default_reaction(self, account):
        values = self.prefs.values
        return str(values.get('mobile_quick_reactions', {}).get(account) or values.get('quick_reaction') or '👍')

    async def api_default_reaction_choices(self):
        """Standard reactions and recently used custom emoji (desktop: Reactions picker)."""
        account, backend = self.account, self.backend
        from .reaction_usage import frequent, suggestions
        standard, (top, recent) = await asyncio.gather(
            asyncio.wait_for(backend.available_reactions(), 20), suggestions(backend))
        custom = [str(value) for value in recent if isinstance(value, int)]
        if self.account != account or self.backend is not backend:
            raise ValueError('The active account changed.')
        current = self.default_reaction(account)
        if current.isascii() and current.isdecimal():
            custom.insert(0, current)
        return {'standard': [value for value in standard if isinstance(value, str)],
                'quick': frequent(backend, standard, top, recent),
                'custom': list(dict.fromkeys(custom))[:40], 'current': current}

    async def api_set_default_reaction(self, value, account):
        """Save this account's double-tap reaction and try to sync it to Telegram."""
        backend = self.backend
        if account != self.account:
            raise ValueError('The active account changed.')
        value = str(value or '').strip()
        if not value or len(value) > 32:
            raise ValueError('reaction')
        stored = int(value) if value.isascii() and value.isdecimal() else value
        if isinstance(stored, int) and not 0 < stored < 2 ** 63:
            raise ValueError('reaction')
        # Serialize writes, including local fallbacks. A cancelled write must not leave
        # the synchronization guard set, or overwrite a more recent reaction.
        lock = self.__dict__.setdefault('_reaction_lock', asyncio.Lock())
        async with lock:
            self.check_backend_context(account, backend)
            self._reaction_write = self.__dict__.get('_reaction_write', 0) + 1
            try:
                choices = {**self.prefs.values.get('mobile_quick_reactions', {}), account: str(stored)}
                self.prefs.save({'mobile_quick_reactions': choices})
                self.emit('settings', self.settings_snapshot())
                try:
                    synced = await asyncio.wait_for(backend.set_default_reaction(stored), 20)
                except Exception:
                    synced = False
                overrides = dict(self.prefs.values.get('local_reaction_override') or {})
                if synced:
                    overrides.pop(account, None)
                else:
                    overrides[account] = True
                self.prefs.save({'local_reaction_override': overrides})
            finally:
                self._reaction_write += 1
            return {'current': str(stored), 'synced': bool(synced)}

    async def api_alias(self, key, alias):
        aliases = dict(self.prefs.values.get('account_aliases') or {})
        if alias.strip():
            aliases[key] = alias
        else:
            aliases.pop(key, None)
        self.prefs.save({'account_aliases': aliases})
        self.emit('accounts', self.account_list())
        return self.account_list()

    # accounts
    async def switch_finished(self, state):
        self.invalidate_mini_apps()
        self.invalidate_exports()
        self.invalidate_news()
        self.open_peer, self.preview = None, False
        self.open_revision += 1
        self.open_discussion = None
        self.discussion_messages.clear()
        self.window_discussions.clear()
        self.window_revisions.clear()
        self.window_peers.clear()
        self.floating_peers.clear()
        self._pane_reads.clear()
        self._opening_thread = self._discussion_source = None
        self.load_snapshot()
        self.emit('chats', self.visible_chat_rows())
        self.after_login(state)

    @suspend_vocabulary
    async def api_account_select(self, key):
        async with self._account_switch:
            if key == self.account and self.stage == 'ready' and self.backend is not None:
                return 'ready'  # A repeated tap on the account already open.
            self.switching_account = True
            try:
                native_dialogs.cancel(self)
                await self.close_media_requests()
                await self.cancel_current_voice()
                await self.save_snapshot()
                await self.close_call_manager()
                self.disconnect_tv()
                state = await self.accounts.select(key)
            finally:
                self.switching_account = False
            await self.switch_finished(state)
            return state

    @suspend_vocabulary
    async def api_account_add(self):
        async with self._account_switch:
            self.switching_account = True
            try:
                native_dialogs.cancel(self)
                await self.close_media_requests()
                self.disconnect_tv()
                await self.cancel_current_voice()
                await self.save_snapshot()
                await self.close_call_manager()
                state = await self.accounts.add()
            finally:
                self.switching_account = False
            await self.switch_finished(state)
            return state

    async def api_account_reorder(self, keys):
        self.accounts.reorder(list(keys))
        return self.account_list()

    @suspend_vocabulary
    async def api_logout(self, key):
        native_dialogs.cancel(self, account=key)
        self.invalidate_exports(key)
        if key == self.account:
            self.invalidate_mini_apps()
        await self.close_downloads(key)
        self.disconnect_tv()
        if key == self.account:
            await self.cancel_current_voice()
            await self.close_call_manager()
        self._push_logging_out.add(key)
        try:
            if getattr(self, 'ios_notice_cache', None):
                self.ios_notice_cache.sync(self)
            await self.unregister_push_account(key)
            state = await self.accounts.logout(key)
        finally:
            self._push_logging_out.discard(key)
            if key not in self.accounts.entries:
                from .story_live import forget_external
                forget_external(self, key)
                from tg_ascii.recent_searches import RecentSearches
                RecentSearches(self.root).forget_account(key)
                self.__dict__.get('_frequent_peers', {}).pop(key, None)
                self.siri_vocabulary.forget(key)
                if getattr(self, 'home_icons', None):
                    self.home_icons.forget(key)
                self.forget_notification_chats(key)
                if (self.root / 'mobile' / 'notification-receipts.sqlite3').is_file():
                    with self.android_receipts() as db:
                        db.execute('DELETE FROM receipts WHERE account=?', (key,))
                import shutil
                shutil.rmtree(self.root / 'mobile-avatars' / key, ignore_errors=True)
                self.purge_account_drafts(key)
                self.purge_chat_wallpapers(key)
                self.forget_account_background(key)
                self.account_notify.forget(key)
                self.auto_save.forget(key)
                self.auto_download.forget(key)
                self.forget_news(key)
                self.forget_transcripts(key)
                if self.__dict__.get('_translations', (None,))[0] == key:
                    self.__dict__.pop('_translations', None)
                for suffix in ('.json', '.invalid.json', '.sqlite3', '.sqlite3-journal'):
                    (self.root / 'mobile' / f'translations-{key}{suffix}').unlink(missing_ok=True)
            if getattr(self, '_push_token', None):
                self.loop.create_task(self.sync_push_registration())
        await self.switch_finished(state)
        return state

    def purge_account_drafts(self, account):
        for key, task in tuple(self.draft_pull_jobs.items()):
            if key[0] == account:
                task.cancel()
                self.draft_pull_jobs.pop(key, None)
        job = self.draft_jobs.pop(account, None)
        if job is not None:
            job.cancel()
        self.loaded_draft_accounts.discard(account)
        secret_drafts = self.__dict__.get('_secret_drafts', {})
        for key in tuple(secret_drafts):
            if key[0] == account:
                del secret_drafts[key]
        self.draft_store.remove_account(account)
        for owner in tuple(self.draft_store.records):
            if owner.startswith((f'discussion:{account}:', f'forum:{account}:')):
                self.draft_store.remove(owner)
        self.draft_store.flush()
        legacy = self.root / 'mobile' / f'drafts-{account}.json'
        legacy.unlink(missing_ok=True)
        legacy.with_suffix('.migrated.json').unlink(missing_ok=True)

    # -- remote push registration (APNs / FCM -> account.registerDevice) --------------
    def install_notification_permission(self, enable, disable=None):
        """Called on the worker loop; native setup may finish after login."""
        self.native_notify_permission = enable
        self.native_notify_disable = disable
        if self.stage == 'ready':
            self.apply_notification_permission()

    def apply_notification_permission(self):
        if self.prefs:
            callback = (self.native_notify_permission if self.prefs.values.get('notifications', True)
                        else self.native_notify_disable)
            if callback:
                callback()

    def register_push_token(self, token_type, token, sandbox=False):
        token = str(token or '').strip()
        if not token:
            return
        info = (int(token_type), token, bool(sandbox))
        changed = info != getattr(self, '_push_token', None)
        self._push_token = info
        def accepted():
            if self._push_stopped or self._push_token != info:
                return
            self._push_retry_native = False
            self._push_status = {'state': 'registering', 'provider': 'APNs' if token_type == 1 else 'FCM',
                                 'phase': 'telegram', 'error': None}
            if changed and self._push_receipt is not None:
                self._push_receipt_errors.clear()
                self._push_receipt.begin()
                self.write_push_receipt()
            self.schedule_push_check(0)
        self.loop.call_soon_threadsafe(accepted)

    def schedule_push_check(self, delay):
        if self._push_stopped:
            return
        if self._push_check is not None:
            self._push_check.cancel()
        def run():
            self._push_check = None
            if self.prefs and not self.prefs.values.get('notifications', True):
                return
            if self._push_retry_native and self.native_push_retry is not None:
                self.native_push_retry()
            elif getattr(self, '_push_token', None):
                self.loop.create_task(self.sync_push_registration())
            elif self.native_push_retry is not None:
                self.native_push_retry()
        self._push_check = self.loop.call_later(max(0, delay), run)

    @staticmethod
    def push_error_code(error):
        """Only fixed categories cross the UI bridge; RPC messages can contain secrets."""
        import re
        from telethon.errors import RPCError
        # Literal codes confirmed by Telegram's registerDevice reference,
        # Telegram-iOS RegisterNotificationToken.swift and tdlib/td#1948.
        # Unknown Telethon errors otherwise collapse to BadRequestError/RPCError.
        if isinstance(error, RPCError):
            message = error.message
            if type(message) is str and message in RPC_CODES:
                return message  # Exact equality only; never expose surrounding text.
        code = type(error).__name__ if isinstance(error, BaseException) else error
        if isinstance(code, str) and (code in ERROR_CODES or code in RPC_CODES or re.fullmatch(r'APNs_-?\d{1,10}', code)):
            return code
        return 'registration_error'

    def native_push_failed(self, provider, code, retry=True, native=False, *, phase=None):
        """Only fixed/numeric error codes, never provider payloads or tokens."""
        if self._push_stopped:
            return
        code = self.push_error_code(code)
        if code in ('permission_denied', 'permission_not_requested'):
            self._push_permission = 'denied' if code == 'permission_denied' else 'not_requested'
        if phase not in {'permission', 'native', 'privacy', 'telegram'}:
            phase = 'permission' if code.startswith('permission_') else 'native' if native else 'telegram'
        self._push_status = {'state': 'retrying' if retry else 'unavailable',
                             'provider': provider if provider in {'APNs', 'FCM'} else None,
                             'phase': phase, 'error': code}
        if native and self._push_receipt is not None:
            self._push_receipt_errors.clear()
            self._push_receipt.begin()
        self.write_push_receipt()
        self._push_retry_native = native
        if retry:
            self.schedule_push_check(self._push_retry_delay)
            self._push_retry_delay = min(300, self._push_retry_delay * 2)
        elif self._push_check is not None:
            self._push_check.cancel()
            self._push_check = None

    def write_push_receipt(self):
        if self._push_receipt is None or self._push_stopped:
            return
        token = getattr(self, '_push_token', None)
        if token and token[0] != 1:
            return
        clients = self.push_clients()
        accepted = self.push_accepted_count(clients, token)
        failures = [code for key, (client, code) in self._push_receipt_errors.items()
                    if clients.get(key) is client]
        warnings = [code for key, (client, _, generation, code) in self._push_privacy_warnings.items()
                    if clients.get(key) is client and generation == self._push_generation]
        errors = list(failures)
        if self._push_status.get('phase') in ('permission', 'native'):
            errors.append(self._push_status.get('error'))
        if self._push_permission in ('denied', 'not_requested'):
            errors.append('permission_' + self._push_permission)
        environment = ('development' if token[2] else 'production') if token else 'unknown'
        self._push_receipt.write(environment, accepted, len(clients) - accepted, len(failures), errors, warnings)

    def push_accepted_count(self, clients, token):
        if not token:
            return 0
        return sum(self._push_registered.get(key) == (client, token, self.push_other_users(key, clients))
                   for key, client in clients.items())

    async def api_notification_status(self):
        clients = self.push_clients()
        token = getattr(self, '_push_token', None)
        registered = self.push_accepted_count(clients, token)
        self.write_push_receipt()
        return {**self._push_status, 'permission': self._push_permission,
                'token_received': bool(token), 'registered_accounts': registered,
                'connected_accounts': len(clients), 'pending_accounts': len(clients) - registered,
                'sandbox': bool(token[2]) if token else False,
                **self.push_privacy_warning(clients)}

    PUSH_PRIVACY_RETRY = 300  # seconds; a failed privacy update is retried without re-registering

    def push_privacy_warning(self, clients):
        """Current warnings only: same live client and generation; fixed codes only."""
        warnings = [code for key, (client, _period, generation, code)
                    in getattr(self, '_push_privacy_warnings', {}).items()
                    if clients.get(key) is client and generation == self._push_generation]
        enabled = not (self.prefs and not self.prefs.values.get('notifications', True))
        return {'privacy_warning': (warnings[0] if warnings else None) if enabled else None,
                'privacy_warning_accounts': len(warnings) if enabled else 0}

    async def connect_saved_push_account(self, key):
        """Attach a known saved session while keeping the start-up chooser open."""
        async with self._startup_account_gate:
            if self.stage != 'choose_account' or key in self._push_logging_out:
                return
            if not self.accounts.identities.get(key):
                return
            service = self.accounts.service(key)
            if service.backend is None and service.session_path.with_suffix('.session').is_file():
                if await service.connect(self.accounts.credentials) == 'ready':
                    await self.accounts.register(key)

    async def prepare_android_push_accounts(self):
        if self.stage == 'loading':
            await self._push_ready.wait()
        if self.stage == 'choose_account':
            for key in tuple(self.accounts.identities):
                await self.connect_saved_push_account(key)
            if self.stage == 'loading':
                await self._push_ready.wait()
        return self.stage != 'error'

    async def sync_android_badge(self, sent_at, user_id=None):
        """Discover actual unread messages via MTProto, restricted to the addressed account if present."""
        if not isinstance(sent_at, int) or sent_at <= 0:
            return 1
        if self.stage == 'loading':
            await self._push_ready.wait()
        if self.stage == 'error':
            return 2
        if not self.prefs or not self.prefs.values.get('notifications', True):
            return 1
        if user_id is not None:
            if type(user_id) is not int or user_id <= 0:
                return 1
            keys = [key for key, identity in self.accounts.identities.items() if identity == user_id]
            if len(keys) != 1:
                return 1
        else:
            keys = tuple(self.accounts.identities if self.stage == 'choose_account' else self.push_clients())
        # WorkManager retries failures. Give every account a chance to post before reporting one.
        results = await asyncio.gather(*(self._sync_account_badge(key, sent_at - 90, user_id) for key in keys),
                                       return_exceptions=True)
        for result in results:
            if isinstance(result, BaseException):
                raise result
        return 0 if any(results) else 1

    async def _sync_account_badge(self, key, cutoff, user_id):
        if self.stage == 'choose_account':
            await self.connect_saved_push_account(key)
        if self.stage == 'loading':
            await self._push_ready.wait()
        client = self.push_clients().get(key)
        if client is None or (user_id is not None and self.accounts.identities.get(key) != user_id):
            return False
        delivered = False
        async for item in client.iter_dialogs():
            raw = item.message
            if raw is None or raw.date is None:
                continue
            if raw.date.timestamp() < cutoff:
                if item.pinned or getattr(item.dialog, 'folder', None) is not None:
                    continue
                break
            read_through = item.dialog.read_inbox_max_id
            if not item.unread_count or raw.id <= read_through:
                continue
            # A newer outgoing message or call can conceal the incoming message that woke us.
            if raw.out or getattr(raw, 'action', None) is not None:
                async for earlier in client.iter_messages(item.input_entity, offset_id=raw.id, min_id=read_through):
                    if earlier.date is None or earlier.date.timestamp() < cutoff:
                        break
                    if not earlier.out and getattr(earlier, 'action', None) is None:
                        raw = earlier
                        break
                if raw.out or getattr(raw, 'action', None) is not None:
                    continue
            if (self.push_clients().get(key) is not client
                    or (user_id is not None and self.accounts.identities.get(key) != user_id)):
                continue
            ident = (key, item.id, raw.id)
            if ident in self.recent_incoming_messages:
                job = self.recent_incoming_messages[ident]
                if job is not None:
                    await asyncio.shield(job)
                continue
            service = self.accounts.services[key]
            # Dialog state already includes this message. Posting directly avoids incrementing
            # the local unread counter a second time when a socket update also arrives.
            if await self.notify(key, item.id, service.backend.message(raw)):
                delivered = True
        return delivered

    async def refresh_android_push_token(self, token):
        if not await self.prepare_android_push_accounts():
            return 2
        info = (2, token, False)
        self._push_token = info
        await self.sync_push_registration()
        if self._push_token != info or (self.prefs and not self.prefs.values.get('notifications', True)):
            return 1
        for key, client in self.push_clients().items():
            registered = self._push_registered.get(key)
            if not registered or registered[:2] != (client, info):
                return 2
        return 0

    def push_clients(self):
        services = getattr(self.accounts, 'services', {}) or {}
        return {key: service.backend.client for key, service in tuple(services.items())
                if key not in self._push_logging_out
                and getattr(getattr(service, 'backend', None), 'client', None) is not None}

    def push_other_users(self, key, clients):
        identities = getattr(self.accounts, 'identities', {}) or {}
        return tuple(sorted({uid for other, uid in identities.items()
                             if other != key and other in clients and type(uid) is int and uid > 0}))

    async def sync_push_registration(self):
        from telethon import functions

        generation, accounts = self._push_generation, self.accounts
        def current():
            return not self._push_stopped and self._push_generation == generation and self.accounts is accounts
        if not current():
            return
        cache = getattr(self, 'ios_notice_cache', None)
        if cache:
            cache.sync(self)
        async with self._push_gate:
            if not current():
                return
            info = getattr(self, '_push_token', None)
            if not info or self.accounts is None:
                return
            token_type, token, sandbox = info
            live = self.push_clients()
            failure = None
            failure_phase = None
            now = time.monotonic()
            cycle_started = False

            def begin_receipt_cycle():
                nonlocal cycle_started
                if self._push_receipt is not None and not cycle_started:
                    cycle_started = True
                    self._push_receipt_errors.clear()
                    self._push_receipt.begin()
                    self.write_push_receipt()

            for key in set(self._push_registered_at) - live.keys():
                self._push_registered_at.pop(key, None)
            warnings = self._push_privacy_warnings
            for key, (client, _period, warned_generation, _code) in tuple(warnings.items()):
                if live.get(key) is not client or warned_generation != generation:
                    warnings.pop(key, None)
            for key, client in live.items():
                if self._push_token != info or self.push_clients().get(key) is not client:
                    continue
                others = self.push_other_users(key, live)
                registration = (client, info, others)
                previous = self._push_registered.get(key)
                # 4.3 (punto 23): an account whose notifications are off gets no push at all.
                if self.prefs and not self.notify_pref('notifications', key):
                    warnings.pop(key, None)
                    if await self.remove_push_registration(previous or registration, ()):
                        if not current():
                            return
                        self._push_registered.pop(key, None)
                    continue
                if token_type == 1 and self.prefs:
                    period = 0 if self.lock_record() or not self.notify_pref('notify_preview', key) else -1
                    if self._push_privacy.get(key) != (client, period):
                        begin_receipt_cycle()
                        privacy_error = 'privacy_registration'
                        try:
                            updated = await asyncio.wait_for(client(functions.account.UpdateDeviceLockedRequest(period)), 8)
                        except Exception as error:
                            updated = False
                            privacy_error = self.push_error_code(error)
                        if not current() or self._push_token != info:
                            return
                        warnings.pop(key, None)
                        if updated:
                            self._push_privacy[key] = (client, period)
                        elif period == 0:
                            failure, failure_phase = privacy_error, 'privacy'
                            if self._push_receipt is not None:
                                self._push_receipt_errors[key] = (client, privacy_error)
                        else:
                            # Previews allowed: this request hides nothing, so its failure
                            # must not deny an accepted registerDevice. Kept as a warning and
                            # retried at PUSH_PRIVACY_RETRY; the protected branch is unchanged.
                            warnings[key] = (client, period, generation, privacy_error)
                        if not updated and period == 0:
                            # Retry on reconnect before enabling previews on a protected device.
                            if await self.remove_push_registration(previous or registration, ()):
                                self._push_registered.pop(key, None)
                            if self._push_token == info and current():
                                self.write_push_receipt()
                            continue
                if previous == registration and now - self._push_registered_at.get(key, 0) < 23 * 3600:
                    continue
                if previous and previous[1] != info:
                    await self.remove_push_registration(previous, ())
                    if not current():
                        return
                    self._push_registered.pop(key, None)
                if self._push_token != info or self.push_clients().get(key) is not client:
                    continue
                begin_receipt_cycle()
                try:
                    result = await asyncio.wait_for(client(functions.account.RegisterDeviceRequest(
                        token_type=token_type, token=token, app_sandbox=sandbox,
                        secret=b'', other_uids=list(others))), 20)
                    if not current():
                        return
                    if result:
                        self._push_registered[key] = registration
                        self._push_registered_at[key] = time.monotonic()
                    elif self._push_token == info:
                        failure, failure_phase = 'registration_rejected', 'telegram'
                        if self._push_receipt is not None:
                            self._push_receipt_errors[key] = (client, failure)
                except Exception as error:
                    failure, failure_phase = self.push_error_code(error), 'telegram'
                    if self._push_receipt is not None and current() and self._push_token == info:
                        self._push_receipt_errors[key] = (client, failure)
                if self._push_token != info or not current():
                    return
                self.write_push_receipt()
            if not current() or self._push_token != info:
                return
            if self.prefs and not self.prefs.values.get('notifications', True):
                warnings.clear()
                self._push_receipt_errors.clear()
                if self._push_check is not None:
                    self._push_check.cancel()
                    self._push_check = None
                self._push_status = {'state': 'disabled', 'provider': 'APNs' if token_type == 1 else 'FCM',
                                     'phase': None, 'error': None}
            elif failure:
                self.native_push_failed('APNs' if token_type == 1 else 'FCM', failure, phase=failure_phase)
            elif live:
                self._push_retry_delay = 5
                self._push_status = {'state': 'registered', 'provider': 'APNs' if token_type == 1 else 'FCM',
                                     'phase': None, 'error': None}
                renewal = min(max(1, 23 * 3600 - (time.monotonic() - self._push_registered_at.get(key, 0))) for key in live)
                # A pending privacy warning must not wait for the 23 h renewal.
                self.schedule_push_check(min(renewal, self.PUSH_PRIVACY_RETRY) if warnings else renewal)
            self.write_push_receipt()

    @staticmethod
    async def remove_push_registration(registration, others):
        from telethon import functions

        client, (token_type, token, _sandbox), _other_users = registration
        try:
            return bool(await asyncio.wait_for(client(functions.account.UnregisterDeviceRequest(
                token_type=token_type, token=token, other_uids=list(others))), 5))
        except Exception:
            return False

    async def unregister_push_account(self, key):
        async with self._push_gate:
            self._push_privacy.pop(key, None)
            self._push_privacy_warnings.pop(key, None)
            self._push_receipt_errors.pop(key, None)
            registration = self._push_registered.pop(key, None)
            self.write_push_receipt()
            if registration:
                await self.remove_push_registration(registration, self.push_other_users(key, self.push_clients()))

    async def api_reply_to_notice(self, token, text):
        from .notification_reply import reply_to_banner
        return await reply_to_banner(self, token, text)

    async def reply_from_notification(self, user_id, peer, message_id, text, action_id, *, still_authorized=None):
        from .notification_reply import send_reply
        return await send_reply(self, user_id, peer, message_id, text, action_id, still_authorized=still_authorized)

    def receive_push_payload(self, payload):
        return asyncio.run_coroutine_threadsafe(self._handle_push_payload(payload), self.loop)

    async def _handle_push_payload(self, payload):
        from tg_ascii.push_notifications import parse_hint
        from telethon import functions, utils
        from telethon.types import InputDialogPeer
        hint = parse_hint(payload if isinstance(payload, str) else json.dumps(payload))
        if hint is None:
            return 1  # UIBackgroundFetchResultNoData
        try:
            async with asyncio.timeout(23):
                if self.stage == 'loading':
                    await self._push_ready.wait()
                identities = getattr(self.accounts, 'identities', {}) or {}
                account = next((k for k, uid in identities.items() if uid == hint.user_id), None)
                if self.stage == 'choose_account' and account is not None:
                    await self.connect_saved_push_account(account)
                    if self.stage == 'loading':
                        await self._push_ready.wait()
                    if self.accounts.identities.get(account) != hint.user_id:
                        return 1
                if self.stage == 'error':
                    return 2
                services = getattr(self.accounts, 'services', {}) or {}
                client = self.push_clients().get(account)
                if client is None:
                    return 1
                backend = services[account].backend
                await client.catch_up()
                if hint.peer is None or hint.message_id is None:
                    return 1
                peer = await client.get_input_entity(hint.peer)
                dialogs, raw = await asyncio.gather(
                    client(functions.messages.GetPeerDialogsRequest([InputDialogPeer(peer)])),
                    client.get_messages(peer, ids=hint.message_id))
                dialog = next(iter(getattr(dialogs, 'dialogs', ())), None)
                if (raw is None or getattr(raw, 'id', None) != hint.message_id
                        or getattr(raw, 'out', False) or dialog is None
                        or getattr(dialog, 'read_inbox_max_id', 0) >= hint.message_id):
                    return 1
                raw_peer = getattr(raw, 'peer_id', None)
                if raw_peer is not None and utils.get_peer_id(raw_peer) != hint.peer:
                    return 1
                if self.push_clients().get(account) is not client:
                    return 1
                already_seen = (account, hint.peer, hint.message_id) in self.recent_incoming_messages
                delivery = self.on_message(account, hint.peer, backend.message(raw))
                if delivery is not None:
                    await asyncio.shield(delivery)
                return 1 if already_seen else 0  # NoData / NewData
        except Exception:
            return 2  # UIBackgroundFetchResultFailed

    # app data (1.5.3)
    def _mobile_cache_bytes(self, clear=False):
        import shutil
        from tg_ascii.app_data import folder_size
        total = 0
        for name in MOBILE_CACHE_FOLDERS:
            folder = self.root / name
            if not folder.is_symlink() and folder.is_dir():
                size = folder_size(folder)
                if clear:
                    shutil.rmtree(folder, ignore_errors=True)
                    size -= folder_size(folder) if folder.exists() else 0
                total += max(0, size)
        return total

    async def api_cache_size(self):
        from tg_ascii.app_data import cache_size, human_size
        total = await asyncio.to_thread(lambda: cache_size(self.root) + self._mobile_cache_bytes())
        return human_size(total)

    async def api_clear_cache(self):
        from tg_ascii.app_data import remove_cache, human_size
        freed = await asyncio.to_thread(lambda: remove_cache(self.root) + self._mobile_cache_bytes(clear=True))
        self.forget_media_index()
        return human_size(freed)

    @suspend_vocabulary
    async def api_delete_all(self):
        from tg_ascii.app_data import safe_to_wipe, wipe
        for key in list(self.accounts.entries):
            try:
                await asyncio.wait_for(self.accounts.logout(key), 30)
            except Exception:
                pass
        if getattr(self, 'home_icons', None):
            self.home_icons.forget('')
        await self.shutdown()
        if safe_to_wipe(self.root):
            await asyncio.to_thread(wipe, self.root)
        self.siri_vocabulary.accounts.clear()
        self.root.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.loop.create_task(self.boot())
        return True



# The startup preview can read the list and configure the shell. Chat operations wait for ready.
STARTUP_METHODS = {'chats', 'retry', 'reconnect', 'restart', 'quit', 'take_notification_chat',
                   'system_window', 'expect_external', 'logo_catalogue', 'design', 'appearance',
                   'account_select', 'choose_account', 'native_dialog', 'native_dialog_cancel'}
UNLOCKED_METHODS = {'state', 'launch_ready', 'strings', 'languages', 'unlock', 'lock_now', 'unlock_biometric', 'lock_info',
                    'app_hidden', 'app_visible', 'draft', 'close', 'native_look'}


def _text(value):
    return getattr(value, 'text', value) if value is not None else ''


EFFECT_LIMITS = {'text_border': 16, 'text_shadow': 32, 'text_underline': 32, 'button_border': 48, 'button_shadow': 48,
                 'menu_border': 48, 'menu_shadow': 48}
EFFECT_FLAGS = ('text_bold', 'text_italic', 'text_strike', 'text_uppercase')


def effects_json(values):
    """Text and control effects (desktop: visual_effects) plus bold / italic /
    strikethrough / capitals for message text."""
    import re
    values = values if isinstance(values, dict) else {}
    result = {}
    for key, limit in EFFECT_LIMITS.items():
        size = values.get(key)
        result[key] = size if type(size) is int and 0 <= size <= limit else 0
        color = values.get(key + '_color')
        result[key + '_color'] = color.lower() if isinstance(color, str) and re.fullmatch(r'#[0-9a-fA-F]{6}', color) else ''
    for key in EFFECT_FLAGS:
        result[key] = values.get(key) is True
    return result


# Desktop "Complex features" that exist on mobile; on mobile they start on (the
# app already offered them): 'mobile_features' keeps only the ones turned off.
MOBILE_FEATURES = ('polls', 'checklists', 'locations', 'contacts', 'articles', 'stars_gifts', 'links', 'stories',
                   'chat_translation', 'call_history', 'calls', 'chat_list_activity', 'contact_list_details')
# 3.0.0.2: off unless turned on (Complex features): Keep more loaded and
# Prepare content at startup.
MOBILE_FEATURES_OFF = ('keep_loaded', 'preload_startup', 'media_originals', 'native_liquid_glass')
KEEP_FRESH = 600      # seconds a reloaded chat is trusted while the connection stays up
KEEP_DETAILS = 300    # seconds profiles and the contact list are reused
# Calls that change a profile or the contacts: the kept copies are dropped.
CHANGES_DETAILS = ('contact', 'block', 'profile', 'group', 'member', 'username', 'photo', 'bio', 'name',
                   'privacy', 'emoji_status', 'leave', 'join', 'delete_chat', 'note')


def mobile_features(values):
    stored = values.get('mobile_features') if isinstance(values.get('mobile_features'), dict) else {}
    features = {key: stored.get(key, True) is not False for key in MOBILE_FEATURES}
    features.update({key: stored.get(key) is True for key in MOBILE_FEATURES_OFF})
    return features


def name_art(name, entity):
    """Only substitute emoji whose Telegram document is actually attached to this name."""
    title = getattr(entity, 'title', None)
    entities = getattr(entity, 'name_entities', None) or getattr(entity, 'title_entities', None)
    if getattr(title, 'text', None) == name:
        entities = getattr(title, 'entities', None) or entities
    if not name or not entities:
        return {}
    return {'name_emojis': custom_emoji_spans(name, entities, limit=200)}


def verification_icon(entity):
    """Telegram assigns this *before* the name. Never infer it from verified or an emoji status.
    Decimal strings keep the full document id across JavaScript and JSON number conversions.
    """
    value = getattr(entity, 'bot_verification_icon', None)
    return str(value) if type(value) is int and 0 < value < 2 ** 63 else None


def emoji_status_expiry(status):
    from datetime import datetime, timezone
    until = getattr(status, 'until', None)
    if isinstance(until, datetime):
        return (until if until.tzinfo else until.replace(tzinfo=timezone.utc)).timestamp()
    return int(until) if until is not None else None


def emoji_status_id(entity):
    """The custom emoji id of a user's (or channel's) emoji status, while it lasts."""
    status = getattr(entity, 'emoji_status', None)
    ident = getattr(status, 'document_id', None)
    if not ident:
        return None
    until = emoji_status_expiry(status)
    if until is not None and until <= time.time():
        return None
    return str(ident)


def custom_emoji_spans(text, entities, limit=20):
    """[[document id, alt text]] of the custom emoji entities of a text."""
    spans, raw = [], None
    for entity in entities or ():
        ident = getattr(entity, 'document_id', None)
        if not ident:
            continue
        raw = raw if raw is not None else text.encode('utf-16-le')
        try:
            alt = raw[entity.offset * 2:(entity.offset + entity.length) * 2].decode('utf-16-le')
        except (UnicodeDecodeError, AttributeError, TypeError):
            continue
        spans.append([str(ident), alt])
    return spans[:limit]


def message_emoji_spans(message, shown, visual):
    """Preserve exact positions alongside the legacy Web pairs, even for identical fallbacks."""
    raw = message.raw_text or ''
    entities = getattr(message, 'entities', None)
    if not raw or not entities or (not visual and raw != shown) or not message.custom_emojis:
        return []
    from tg_ascii.message_tools import entity_spans
    try:
        _, emojis = entity_spans(raw, entities)
    except (AttributeError, TypeError, ValueError):
        return []
    return [[start, end, str(doc), alt] for start, end, doc, alt in sorted(emojis)[:200]]


def formats_json(message, shown, visual):
    """Return UTF-16 ranges matching the web composer's string offsets."""
    raw = message.raw_text or ''
    if not raw or (not visual and shown != raw):
        return []
    return text_format_ranges(raw, getattr(message, 'entities', None) or ())


def translated_content(value):
    text = getattr(value, 'text', '') or ''
    entities = getattr(value, 'entities', None) or ()
    return {'text': text, 'emojis': custom_emoji_spans(text, entities, limit=None),
            'formats': text_format_ranges(text, entities)}


def code_language(value):
    """5.1: a code block's language as Telegram takes it (``python``, ``c++``): one short word, or ''."""
    value = str(value or '').strip()
    return value[:32] if value and not any(character.isspace() for character in value) else ''


def outgoing_entities(text, formats, custom=()):
    """Telegram entities for [[start, end, style, argument]] (Python indexes) and custom emoji, as the shared core
    builds them, plus 5.1's ``pre``: a code block (MessageEntityPre) with its language. A code block cannot overlap
    anything, as inline code cannot: it is checked as ``code`` and then replaced."""
    from telethon import types
    from tg_ascii.message_tools import formatted_entities

    blocks, spans = {}, []
    for start, end, style, *rest in formats or ():
        argument = rest[0] if rest else ''
        if style == 'pre':
            offset = len(text[:start].encode('utf-16-le')) // 2
            blocks[offset, len(text[start:end].encode('utf-16-le')) // 2] = code_language(argument)
            spans.append((start, end, 'code', ''))
        else:
            spans.append((start, end, style, argument))
    entities = formatted_entities(text, spans, [tuple(item) for item in custom or ()])
    if not blocks:
        return entities
    return [types.MessageEntityPre(entity.offset, entity.length, blocks[entity.offset, entity.length])
            if type(entity) is types.MessageEntityCode and (entity.offset, entity.length) in blocks else entity
            for entity in entities]


def code_blocks(raw, entities):
    """5.1: Telegram code blocks (MessageEntityPre) as (start, end, 'pre', language) in Python indexes."""
    from telethon import types

    blocks = [entity for entity in entities or () if isinstance(entity, types.MessageEntityPre)]
    if not blocks:
        return []
    positions, offset = {0: 0}, 0
    for index, character in enumerate(raw):
        offset += 2 if ord(character) > 0xffff else 1
        positions[offset] = index + 1
    result = []
    for entity in blocks:
        start, end = positions.get(entity.offset), positions.get(entity.offset + entity.length)
        if start is not None and end is not None and start < end:
            result.append((start, end, 'pre', code_language(getattr(entity, 'language', ''))))
    return result


def text_format_ranges(raw, entities):
    from tg_ascii.links import browser_url, message_links
    from tg_ascii.message_tools import entity_spans

    try:
        spans, _emojis = entity_spans(raw, entities)
    except (AttributeError, TypeError, ValueError):
        spans = []
    spans = [span for span in spans if span[2] not in ('link', 'pre')]
    try:
        spans += code_blocks(raw, entities)
    except (AttributeError, TypeError, ValueError):
        pass
    for start, end, target in message_links(raw, entities):
        try:
            url = browser_url(target)
        except ValueError:
            continue
        spans.append((start, end, 'link', url))
    if not spans:
        return []
    offsets = [0]
    for character in raw:
        offsets.append(offsets[-1] + (2 if ord(character) > 0xffff else 1))
    return [[offsets[start], offsets[end], style, argument or ''] for start, end, style, argument in spans][:300]


def default_permissions(banned):
    """What members may do by default: {permission: allowed}."""
    from tg_ascii.profile_details import PERMISSIONS
    return {key: allowed for key, _label, allowed in permission_rows(banned, PERMISSIONS, lambda text: text)}


def permission_rows(banned, permissions, tr):
    rows = []
    for key, label in permissions.items():
        blocked = bool(getattr(banned, key, False))
        if key in ('send_plain', 'send_stickers', 'send_gifs', 'send_polls', 'embed_links') and getattr(banned, 'send_messages', False):
            blocked = True
        if key in ('send_photos', 'send_videos', 'send_roundvideos', 'send_audios', 'send_voices', 'send_docs') and getattr(banned, 'send_media', False):
            blocked = True
        rows.append((key, tr(label), not blocked))
    return rows


def share_link(data, usernames):
    """A link that opens this person, group or channel (desktop: profile link)."""
    if usernames:
        return f'https://t.me/{usernames[0]}'
    if data.get('is_user') and data.get('phone'):
        return 'https://t.me/+' + str(data['phone']).lstrip('+')
    if data.get('is_user') and data.get('entity') is not None:
        return f'tg://user?id={data["entity"].id}'
    return data.get('invite_link') or ''


def joined_telegram(data):
    """When a person joined Telegram (account_age.joined), for the contact card; None otherwise."""
    if not data.get('is_user') or data.get('deleted'):
        return None
    from tg_ascii_mobile.account_age import joined
    user = data.get('user_id') if data.get('is_secret') else data.get('id')
    return joined(data.get('registration_month'), user)


def birthday_text(birthday):
    if birthday is None or not getattr(birthday, 'day', None):
        return ''
    text = f'{birthday.day:02d}/{birthday.month:02d}'
    return text + (f'/{birthday.year}' if getattr(birthday, 'year', None) else '')


def media_dimensions(media):
    """Width and height of a photo/video/sticker (the page reserves its space
    before the preview arrives). (0, 0) when Telegram does not say."""
    try:
        photo = getattr(media, 'photo', None)
        if photo is not None:
            sizes = [size for size in getattr(photo, 'sizes', None) or ()
                     if getattr(size, 'w', 0) and getattr(size, 'h', 0)]
            if sizes:
                largest = max(sizes, key=lambda size: size.w * size.h)
                return int(largest.w), int(largest.h)
        document = getattr(media, 'document', None) or media
        for attribute in getattr(document, 'attributes', None) or ():
            width, height = getattr(attribute, 'w', 0), getattr(attribute, 'h', 0)
            if isinstance(width, int) and isinstance(height, int) and width > 0 and height > 0:
                return width, height
    except Exception:
        pass
    return 0, 0


def audio_json(message):
    """Voice message / audio file details (duration, voice) for the player."""
    if message.media_kind != 'audio':
        document = getattr(message.media, 'document', None)
        for item in getattr(document, 'attributes', None) or ():
            if type(item).__name__ == 'DocumentAttributeVideo' and getattr(item, 'round_message', False):
                return {'round': True, 'duration': max(1, round(getattr(item, 'duration', 0) or 0))}
        return {}
    document = getattr(message.media, 'document', None)
    for attribute in getattr(document, 'attributes', None) or ():
        if type(attribute).__name__ == 'DocumentAttributeAudio':
            voice = bool(getattr(attribute, 'voice', False))
            result = {'voice': voice, 'duration': int(getattr(attribute, 'duration', 0) or 0),
                      'performer': getattr(attribute, 'performer', None), 'title': getattr(attribute, 'title', None)}
            if voice:
                result['waveform'] = waveform_json(getattr(attribute, 'waveform', None))
            return result
    return {}


def webpage_photo_size(page):
    """A link preview's photo: its largest size's width and height; (0, 0) without a photo or sizes."""
    photo = getattr(page, 'photo', None)
    if photo is None:
        return 0, 0
    return media_dimensions(types.SimpleNamespace(photo=photo, document=None))


WAVEFORM_BARS = 100  # what Telegram's apps record (5-bit levels, 0-31)


def waveform_json(data):
    """5.1: a voice message's waveform as Telegram sent it, decoded to its levels (0-31). Empty when it sent
    none (an app draws a flat line)."""
    if not isinstance(data, (bytes, bytearray)) or not data:
        return []
    # Telegram packs 5 bits a level, least significant bit first (Telethon's decoder drops the last level).
    bits = int.from_bytes(bytes(data[:WAVEFORM_BARS * 2 * 5 // 8 + 1]), 'little')
    count = min(len(data) * 8 // 5, WAVEFORM_BARS * 2)
    return [(bits >> (5 * index)) & 31 for index in range(count)]


def poll_attachment_kind(media):
    from telethon.tl import types

    if isinstance(media, types.MessageMediaPhoto):
        return 'photo'
    if isinstance(media, types.MessageMediaDocument) and getattr(media.document, 'mime_type', '') == 'video/mp4':
        return 'video'
    return None


def poll_json(media):
    """A poll in a message: question, answers with votes and the options to vote."""
    import base64
    poll = getattr(media, 'poll', None)
    if poll is None or type(media).__name__ != 'MessageMediaPoll':
        return None
    results = {bytes(item.option): item for item in (getattr(media.results, 'results', None) or [])}
    total = getattr(media.results, 'total_voters', 0) or 0
    answers = []
    for answer in poll.answers:
        result = results.get(bytes(answer.option))
        answers.append({'option': base64.b64encode(bytes(answer.option)).decode(), 'text': str(_text(answer.text)),
                        'voters': getattr(result, 'voters', 0) or 0, 'chosen': bool(getattr(result, 'chosen', False)),
                        'correct': bool(getattr(result, 'correct', False))})
    return {'question': str(_text(poll.question)), 'answers': answers, 'total': total, 'closed': bool(poll.closed),
            'multiple': bool(poll.multiple_choice), 'quiz': bool(poll.quiz),
            'revoting': not (poll.quiz or poll.revoting_disabled), 'open_answers': bool(poll.open_answers),
            'hidden_results': bool(poll.hide_results_until_close), 'shuffle': bool(poll.shuffle_answers),
            'creator': bool(poll.creator), 'solution': getattr(media.results, 'solution', None) or '',
            'attached_media': poll_attachment_kind(media.attached_media),
            'solution_media': poll_attachment_kind(media.results.solution_media),
            'voted': any(item['chosen'] for item in answers)}


def keyboard_json(markup):
    """Inline keyboards, plus simple Mini App launchers on reply keyboards."""
    from tg_ascii.bot_buttons import button_action, button_supported
    rows = getattr(markup, 'rows', None)
    reply = type(markup).__name__ == 'ReplyKeyboardMarkup'
    if not rows or not (reply or type(markup).__name__ == 'ReplyInlineMarkup'):
        return None
    result = []
    for r, row in enumerate(rows):
        line = []
        for c, button in enumerate(row.buttons):
            kind, _action = button_action(button)
            if reply and kind != 'simplewebview':
                continue
            line.append({'text': str(getattr(button, 'text', '')), 'kind': kind or '', 'row': r, 'column': c,
                         'signature': bytes(button).hex(), 'supported': bool(button_supported(button))})
        if line:
            result.append(line)
    return result or None


def preview_author(message):
    """5.1: {'author': short name} for the list's «Ana: …» of an incoming message, else {}; chat_json shows it only
    in groups."""
    if message.outgoing or message.service:
        return {}
    name = message_extras.facts_of(message).get('author') or message.sender
    return {'author': str(name)[:64]} if name else {}


async def newer_messages(backend, peer, after, limit):
    """5.1: up to ``limit`` messages newer than ``after``, oldest first, converted as the history is."""
    from telethon import types as tl
    from tg_ascii.secret_chats import is_secret_peer
    if is_secret_peer(peer):
        chats = backend.secret_chats
        session = chats.session_for_peer(peer)
        return [chats._record_to_message(session, record) for record in session.messages
                if record['id'] > after][:limit]
    from tg_ascii.flood_control import read_with_flood_wait
    raw = await read_with_flood_wait(backend, 'history', lambda: backend.client.get_messages(
        peer, limit=limit, min_id=after, reverse=True))
    await backend.resolve_missing_senders(raw)
    messages = sorted((backend.message(item) for item in raw if isinstance(item, (tl.Message, tl.MessageService))),
                      key=lambda message: message.id)
    maximum = getattr(backend, 'read_max', {}).get(peer, 0)
    for message in messages:
        message.read = message.outgoing and message.id <= maximum
    return messages


def unread_json(messages, unread, read_inbox):
    """5.1: the opening's reading position. ``unread_above`` is true when there are unread messages but this
    page does not reach the first one: ``unread`` (api_unread) opens there."""
    first = first_unread(messages, unread, read_inbox)
    return {'unread': unread, 'read_inbox_max_id': read_inbox, 'first_unread': first,
            'unread_above': bool(unread and unread > 0 and first is None)}


async def mark_contents_read(backend, peer, ident):
    """Tells Telegram that one voice or round message was played (its dot goes away everywhere).

    The desktop's helper lives in a Tk module that the phone builds leave out, so the phones keep their own."""
    from telethon import functions, types as tl, utils

    async def send():
        if utils.resolve_id(peer)[1] is tl.PeerChannel:
            entity = await backend.client.get_input_entity(peer)
            await backend.client(functions.channels.ReadMessageContentsRequest(entity, [ident]))
        else:
            await backend.client(functions.messages.ReadMessageContentsRequest([ident]))
    await asyncio.wait_for(send(), 30)


async def shared_inbox(core, backend, peer, timeout):
    """The first live page can ask for its unread anchor while the opening is still finding it."""
    pending = core.__dict__.setdefault('_inbox_reads', {})
    key = core.account, id(backend), peer
    task = pending.get(key)
    if task is None or task.done():
        task = asyncio.create_task(asyncio.wait_for(read_inbox_of(backend, peer), timeout))
        pending[key] = task

        def done(finished):
            if pending.get(key) is finished:
                pending.pop(key)
            if not finished.cancelled():
                finished.exception()
        task.add_done_callback(done)
    return await asyncio.shield(task)


async def read_inbox_of(backend, peer):
    """Telegram's read mark for one chat (the newest incoming message read), from its dialog."""
    from telethon import functions, types as tl
    entity = await backend.client.get_input_entity(peer)
    result = await backend.client(functions.messages.GetPeerDialogsRequest([tl.InputDialogPeer(entity)]))
    for dialog in getattr(result, 'dialogs', None) or ():
        value = getattr(dialog, 'read_inbox_max_id', None)
        if type(value) is int:
            return value
    return None


def first_unread(messages, unread, read_inbox=None):
    """5.1: the id of the first unread incoming message in ``messages`` (oldest first), or None when the page
    does not show it: Telegram counts as unread the incoming messages newer than ``read_inbox`` (the newest one
    read). Without that id, the last ``unread`` incoming messages of the page are the unread ones."""
    if not unread or unread <= 0 or not messages:
        return None
    incoming = sorted(message.id for message in messages if not message.outgoing)
    if read_inbox is None:
        return incoming[-unread] if len(incoming) >= unread else None
    after = [ident for ident in incoming if ident > read_inbox]
    if after and (min(message.id for message in messages) <= read_inbox or len(after) >= unread):
        return min(after)
    return None


def reply_keyboard_json(message):
    """5.1: a bot's reply keyboard (it takes the system keyboard's place), as ``{'reply_keyboard': {...}}``:
    ``rows`` of buttons shaped as in ``keyboard`` (a tap is ``api_bot_button``; a ``text`` one sends its words
    as a reply), with ``resize``, ``single_use``, ``persistent`` and ``placeholder``; or ``{'hide': True}`` when
    the bot removes it and ``{'force_reply': True, 'placeholder': ...}`` when it asks for an answer. The newest
    message carrying it decides. Empty when the message has none or it is meant for someone else."""
    from tg_ascii.bot_buttons import button_action, button_supported
    markup = getattr(message, 'reply_markup', None)
    kind = type(markup).__name__
    if (kind not in ('ReplyKeyboardMarkup', 'ReplyKeyboardHide', 'ReplyKeyboardForceReply')
            or not getattr(message, 'keyboard_applicable', True)):
        return {}
    if kind == 'ReplyKeyboardHide':
        return {'reply_keyboard': {'hide': True}}
    placeholder = str(getattr(markup, 'placeholder', None) or '')
    if kind == 'ReplyKeyboardForceReply':
        return {'reply_keyboard': {'force_reply': True, 'placeholder': placeholder}}
    rows = []
    for r, row in enumerate(getattr(markup, 'rows', None) or ()):
        line = []
        for c, button in enumerate(getattr(row, 'buttons', None) or ()):
            action, _ = button_action(button)
            line.append({'text': str(getattr(button, 'text', '')), 'kind': action or '', 'row': r, 'column': c,
                         'signature': bytes(button).hex(), 'supported': bool(button_supported(button))})
        if line:
            rows.append(line)
    if not rows:
        return {}
    return {'reply_keyboard': {'rows': rows, 'resize': bool(getattr(markup, 'resize', False)),
                               'single_use': bool(getattr(markup, 'single_use', False)),
                               'persistent': bool(getattr(markup, 'persistent', False)), 'placeholder': placeholder}}


# Telethon's Message properties of what carries no words, so a message for later of these keeps none.
# 4.3: a scheduled message's new photo, video or file goes up before the edit is answered.
UPLOAD_EDIT_TIMEOUT = 300
# 4.3: the date Telegram gives a message that waits for the other person to come online.
SCHEDULED_ONLINE_DATE = 0x7FFFFFFE
UNCAPTIONED_MEDIA = ('sticker', 'video_note', 'poll', 'dice', 'geo', 'venue', 'contact', 'game', 'invoice')


def scheduled_at(value):
    """ISO time chosen in the page (local time, 'YYYY-MM-DDTHH:MM') -> outbox
    schedule string, or None to send now. Telegram needs it in the future."""
    if not value:
        return None
    from tg_ascii.outbox import SCHEDULE_WHEN_ONLINE
    if value == SCHEDULE_WHEN_ONLINE:
        return SCHEDULE_WHEN_ONLINE
    from datetime import datetime, timedelta
    moment = datetime.fromisoformat(str(value))
    if moment.tzinfo is None:
        moment = moment.astimezone()
    if moment <= datetime.now().astimezone() + timedelta(seconds=30):
        raise ValueError('The scheduled time must be in the future.')
    return moment.isoformat()


def preview_details(message):
    """Match offsets to the single-line preview. Never disclose hidden text in a list or its accessibility label."""
    import re
    from .media_lifetime import transient
    text = preview_text(message) or ''
    raw = getattr(message, 'raw_text', None) or ''
    kind = getattr(message, 'media_kind', '') or ''
    media = getattr(message, 'media', None)
    if getattr(message, 'gif', False):
        kind = 'animation'
    elif kind == 'audio':
        audio = audio_json(message)
        if audio.get('voice'):
            kind = 'voice'
        elif audio.get('title'):
            text = ' — '.join(str(v) for v in (audio.get('performer'), audio['title']) if v)
            if raw:
                text += ' ' + raw
    elif kind == 'video' and audio_json(message).get('round'):
        kind = 'round'
    elif kind == 'sticker':
        for attr in getattr(getattr(media, 'document', None), 'attributes', ()) or ():
            if getattr(attr, 'alt', None):
                text = attr.alt + ' ' + text
                break
    if not kind and media is not None:
        kind = {'MessageMediaContact':'contact', 'MessageMediaPoll':'poll', 'MessageMediaGeo':'location',
                'MessageMediaGeoLive':'location', 'MessageMediaVenue':'location', 'MessageMediaDice':'dice',
                'MessageMediaStory':'story', 'MessageMediaWebPage':'webpage'}.get(type(media).__name__, '')
    spans, masks = [], []
    if raw and getattr(message, 'entities', None):
        start = text.find(raw)
        if start < 0 and raw.strip() and text.endswith(raw.strip()):
            start = len(text) - len(raw.strip()) - (len(raw)-len(raw.lstrip()))
        if start >= 0:
            # Convert UTF-16 to code points before whitespace folding and clipping.
            positions = [0]
            for i, char in enumerate(raw):
                if ord(char)>65535:
                    positions.append(i)
                positions.append(i+1)
            for a,b,style,_ in text_format_ranges(raw, message.entities):
                if not 0 <= a < b < len(positions):
                    continue
                left, right = start+positions[a], start+positions[b]
                if style == 'spoiler':
                    masks.append((left,right))
                else:
                    spans.append((left,right,style))
        elif any(type(e).__name__=='MessageEntitySpoiler' for e in message.entities):
            text = '••••'
    if masks:
        redacted = list(text)
        for left,right in masks:
            redacted[left:right] = ['•']*(right-left)
        text = ''.join(redacted)
    line, offsets, length = [], {}, 0
    for word in re.finditer(r'\S+', text):
        if line:
            line.append(' ')
            length += 1
        for index in range(word.start(), word.end()):
            if len(line) >= PREVIEW_LIMIT:
                break
            char = text[index]
            offsets[index] = length
            line.append(char)
            length += 2 if ord(char)>65535 else 1
        if len(line) >= PREVIEW_LIMIT:
            break
    formats = []
    for left,right,style in spans[:32]:
        indices = [i for i in offsets if left<=i<right]
        if indices:
            end = indices[-1]
            formats.append([offsets[indices[0]],offsets[end]+(2 if ord(text[end])>65535 else 1),style,''])
    thumb = bool(kind in ('image','video','animation','round','sticker') and media is not None and
                 not getattr(media,'spoiler',False) and not transient(message) and not message.service)
    # A media replacement retains the message ID. Partition only the decoded thumbnail,
    # never include access hashes, file references or signed URLs in row state.
    revision = ''
    if thumb:
        from tg_ascii.media_cache import media_identity
        identity = media_identity(media)
        revision = ''.join(map(str, identity)) if identity else str(_timestamp(getattr(message, 'edited_at', None)) or '')
    return {'preview_revision': revision, 'text': ''.join(line).rstrip(), 'preview_media': {'image':'photo','file':'document'}.get(kind,kind),
            'preview_thumb': thumb, 'preview_formats': formats,
            'emojis': [] if masks else [[str(ident), alt] for ident, alt in (message.custom_emojis or ())][:30],
            **preview_author(message)}


def preview_text(message):
    """Chat list summary: '[Photo] caption' instead of the file line."""
    from tg_ascii.i18n import tr
    labels = {'image': '[Photo]', 'video': '[Video]', 'sticker': 'Sticker', 'audio': '[Audio]', 'file': 'File'}
    kind = getattr(message, 'media_kind', '')
    if kind in labels and getattr(message, 'media', None) is not None:
        label = tr('Voice message') if kind == 'audio' and audio_json(message).get('voice') else tr(labels[kind])
        if not label.startswith('['):
            label = f'[{label}]'
        if kind == 'file' and getattr(message, 'filename', ''):
            label += ' ' + message.filename
        caption = getattr(message, 'raw_text', '') or ''
        return (label + ' ' + caption).strip()
    return getattr(message, 'text', '') or ''


def qr_svg(url):
    import qrcode
    import qrcode.image.svg
    image = qrcode.make(url, image_factory=qrcode.image.svg.SvgPathImage, box_size=10, border=2)
    return image.to_string(encoding='unicode')
