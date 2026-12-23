"""An account-scoped connection between Telegram feed settings and the three mobile views."""
import asyncio
import base64
import time

from telethon import errors, events, functions, types

from tg_ascii.news_feed import _posts, _read
from tg_ascii.news_settings import NewsActions, settings_json, change_request, news_interests, hidden_channels

from .store_restrictions import active, ignored_reasons, visible_news


def present(core, backend, rows):
    """Apply store policy before caching, displaying or translating, including in channel previews."""
    if active():
        rows = visible_news(rows, ignored_reasons(getattr(backend, '_capability_config', None) or {}))
    styles = getattr(core, 'peer_styles', None)
    for row in rows:
        row.pop('restrictions', None)
        color = row.get('color')
        if styles is not None and type(color) is int and color >= 0:
            row.update(styles.entity(None, {'color': types.PeerColor(color=color)}))
        for key in ('text', 'channel', 'link_title', 'link_description', 'original'):
            if key in row:
                row[key] = core.text(row[key])
        preview = row.pop('thumbnail', None)
        if isinstance(preview, (bytes, bytearray)) and len(preview) <= 8192:
            row['preview'] = base64.b64encode(preview).decode('ascii')
    return rows


class Reader:
    SETTINGS_GRACE = .25
    SETTINGS_AGE = 60

    def __init__(self, core, account, backend):
        self.core = core
        self.account = account
        self.backend = backend
        self.client = backend.client
        self.lock = asyncio.Lock()
        self.actions = NewsActions(self.client)
        self.snapshot = None
        self.revision = 0
        self.hidden_peers = set()
        self.dismissed = set()
        self.hidden_choices = set()
        self.watching = False
        self.fetched_at = None
        self.settings_task = None
        self.inflight = {}
        self.heads = {}
        self.prepared = {}  # at most one speculative page per section

    async def shared(self, key, read):
        """One read per page and session. A closed window only cancels its own subscription."""
        if key not in self.inflight:
            self.inflight[key] = (asyncio.create_task(read()), set())
        task, subscribers = self.inflight[key]
        ticket = object()
        subscribers.add(ticket)
        try:
            return await asyncio.shield(task)
        finally:
            subscribers.remove(ticket)
            if not subscribers:
                del self.inflight[key]
                if not task.done():
                    task.cancel()
                    await asyncio.gather(task, return_exceptions=True)
                elif not task.cancelled():
                    task.exception()  # The last subscriber may have been cancelled at completion.

    def current(self):
        if self.core._news_backend(self.account) is not self.backend or self.backend.client is not self.client:
            raise PermissionError('News view changed')
        return self.core._push_generation, getattr(self.core, '_news_epoch', 0)

    def check(self, token):
        if token != self.current():
            raise PermissionError('News view changed')

    def edition(self, section):
        policy = tuple(self.core._news_policy()) if active() else None
        return self.revision, self.heads.get(section), policy

    def check_page(self, token, section, edition):
        self.check(token)
        if edition != self.edition(section):
            raise PermissionError('News view changed')

    def accept(self, result, *, external=False):
        settings = settings_json(result)
        self.fetched_at = time.monotonic()
        self.fetched_token = self.current()
        if self.snapshot == settings:
            return
        old = self.snapshot
        self.snapshot = settings
        if old is not None and any(settings[k] != old[k] for k in ('translate_to', 'skip_languages',
                                                                   'include_archived', 'folder_ids')):
            self.revision += 1
            self.core.forget_news(self.account)
        if external:
            self.core.emit('news_settings', dict(settings))

    async def changed(self, update):
        async with self.lock:
            try:
                self.current()
            except PermissionError:
                return
            self.accept(update.settings, external=True)

    async def fetch(self, token, *, notify=None):
        if not self.watching:
            self.client.add_event_handler(self.changed, events.Raw(types.UpdateForYouSettings))
            self.watching = True
        value = await _read(self.client, functions.feed.GetSettingsRequest())
        self.check(token)
        self.accept(value, external=notify is not None and notify.is_set())

    async def _refresh(self, token, notify):
        async with self.lock:
            self.check(token)
            await self.fetch(token, notify=notify)
            return dict(self.snapshot)

    async def _preferences(self, token, details):
        # The feed can start with the local selection. If Telegram is slow, its settings arrive via
        # the same event as an edit from another device. The settings editor still waits for the server.
        if (not details and self.fetched_at is not None and token == self.fetched_token and not self.lock.locked()
                and time.monotonic() - self.fetched_at < self.SETTINGS_AGE):
            return dict(self.snapshot)
        if self.settings_task is None or self.settings_task[0] != token or self.settings_task[1].done():
            if self.settings_task is not None:
                self.settings_task[1].cancel()
            notify = asyncio.Event()
            task = asyncio.create_task(self._refresh(token, notify))
            self.settings_task = token, task, notify
            pending = self.core.__dict__.setdefault('_news_settings_tasks', set())
            pending.add(task)

            def finished(done):
                pending.discard(done)
                if self.settings_task and self.settings_task[1] is done:
                    self.settings_task = None
                if not done.cancelled():
                    done.exception()  # A background read has no caller left to receive its error.

            task.add_done_callback(finished)
        _, task, notify = self.settings_task
        if not details:
            await asyncio.wait({task}, timeout=self.SETTINGS_GRACE if self.snapshot is None else 0)
            self.check(token)
            if not task.done():
                notify.set()
                return dict(self.snapshot or {})
        try:
            result = await asyncio.shield(task)
        except asyncio.CancelledError:
            self.check(token)
            raise
        self.check(token)
        return dict(result)

    async def settings(self, details):
        if type(details) is not bool:
            raise ValueError('Invalid news settings')
        token = self.current()
        answer = await self._preferences(token, details)
        if details:
            interests = await news_interests(self.client)
            self.check(token)
            answer.update(interests)
            try:
                folders = await asyncio.wait_for(self.backend.folders(), 15)
            except (errors.RPCError, OSError):
                folders = getattr(self.core, 'folder_records', ())
            self.check(token)
            answer['folders'] = [dict(id=f.id, title=self.core.text(getattr(f.title, 'text', f.title) or ''))
                                 for f in folders if getattr(f, 'id', 0) > 0 and hasattr(f, 'title')]
        return answer

    async def update(self, changes):
        token = self.current()
        async with self.lock:
            self.check(token)
            if self.snapshot is None:
                await self.fetch(token)
            request = change_request(self.snapshot, changes)
            value = await asyncio.wait_for(self.client(request), 25)
            self.check(token)
            if isinstance(request, functions.feed.SetInterestCategoriesRequest):
                if value is not True:
                    raise ValueError('News unavailable')
                self.revision += 1
                self.core._news_kept(self.account, 'for_you').unlink(missing_ok=True)
                return dict(self.snapshot, selected=request.category_ids)
            self.accept(getattr(value, 'settings', value))
            return dict(self.snapshot)

    async def hidden(self, offset, query):
        token = self.current()
        data = await hidden_channels(self.client, offset, query)
        self.check(token)
        if not query and not offset:
            self.hidden_choices.clear()
            if not data['next']:
                self.hidden_peers = {channel['peer'] for channel in data['channels']}
        for channel in data['channels']:
            self.hidden_choices.add(channel['peer'])
            channel['channel'] = self.core.text(channel['channel'])
        return data

    def allowed(self, rows):
        return [r for r in rows if r.get('peer') not in self.hidden_peers
                and (r.get('peer'), r.get('id')) not in self.dismissed]

    async def action(self, section, action, peer, ident):
        token = self.current()
        if action == 'hide_channel' and not any(p == peer for _, p, _ in self.actions.posts):
            raise ValueError('Invalid news channel')
        if action == 'show_channel' and peer not in self.hidden_choices and peer not in self.hidden_peers:
            raise ValueError('Invalid news channel')
        await asyncio.wait_for(self.actions.act(section, action, peer, ident, check=lambda: self.check(token)), 30)
        self.check(token)
        if action == 'less':
            self.dismissed.add((peer, ident))
        elif action == 'more':
            self.dismissed.discard((peer, ident))
        elif action == 'hide_channel':
            self.hidden_peers.add(peer)
        elif action == 'show_channel':
            self.hidden_peers.discard(peer)
            self.hidden_choices.discard(peer)
        if action in ('less', 'more', 'hide_channel', 'show_channel', 'read_all'):
            self.prepared.clear()
        if action in ('less', 'hide_channel', 'read_all'):
            # A hidden row must not reappear from yesterday's cache after a cold start.
            for tab in ('for_you', 'added'):
                rows = (await self.core.api_news_kept(self.account, tab))['rows']
                if action == 'read_all' and tab == 'added':
                    for row in rows:
                        row['unread'] = False
                if rows or self.core._news_kept(self.account, tab).exists():
                    self.core._keep_news(self.account, tab, self.allowed(rows))
        return True

    async def preview(self, peer, ident):
        token = self.current()
        if type(peer) is not int or type(ident) is not int or not any(
                (section, peer, ident) in self.actions.posts for section in ('added', 'for_you')):
            raise ValueError('Invalid news post')
        channel = await self.client.get_input_entity(peer)
        self.check(token)
        answer = await _read(self.client, functions.messages.GetHistoryRequest(
            peer=channel, offset_id=ident, offset_date=None, add_offset=-2, limit=5, max_id=0, min_id=0, hash=0))
        self.check(token)
        channels = {c.id: c for c in answer.chats if isinstance(c, types.Channel)}
        posts = _posts(reversed(answer.messages), channels, embedded_previews=True)
        return {'rows': present(self.core, self.backend, [p for p in posts if p['peer'] == peer])}

    async def translate(self, rows):
        settings = self.snapshot
        if not settings or not settings['translate_to'] or not rows:
            return
        from .news_language import batches, to_translate
        token = self.current()
        selected = await asyncio.to_thread(to_translate, rows, settings)
        if not selected:
            return
        # Resolve each channel once. A missing channel must not prevent translating the remaining posts.
        slots = asyncio.Semaphore(4)

        async def resolve(peer):
            async with slots:
                self.check(token)
                try:
                    return await self.client.get_input_entity(peer)
                except (ValueError, errors.RPCError, OSError):
                    return None

        peers = list(dict.fromkeys(row['peer'] for row in selected))
        entities = dict(zip(peers, await asyncio.gather(*(resolve(peer) for peer in peers))))
        self.check(token)
        # The Telegram request uses only ids, never the contents of an unrelated conversation.
        for batch in batches(row for row in selected if entities[row['peer']] is not None):
            self.check(token)
            posts = [types.InputFeedPost(entities[r['peer']], r['id']) for r in batch]
            translations = await _read(self.client, functions.feed.TranslatePostsRequest(posts, settings['translate_to']),
                                       attempts=1)
            self.check(token)
            for row, translated in zip(batch, translations.result):
                if translated.text and not any(isinstance(e, types.MessageEntitySpoiler) for e in translated.entities):
                    value = self.core.text(translated.text)
                    if value and value != row['text']:
                        row['original'], row['text'] = row['text'], value
