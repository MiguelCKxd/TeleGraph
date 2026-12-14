"""An account-scoped connection between Telegram feed settings and the three mobile views."""
import asyncio
import base64

from telethon import errors, events, functions, types

from tg_ascii.news_feed import _posts, _read
from tg_ascii.news_settings import NewsActions, settings_json, change_request, news_interests, hidden_channels

from .store_restrictions import active, ignored_reasons, visible_news


def present(core, backend, rows):
    """Apply store policy before caching, displaying or translating, including in channel previews."""
    if active():
        rows = visible_news(rows, ignored_reasons(getattr(backend, '_capability_config', None) or {}))
    for row in rows:
        row.pop('restrictions', None)
        for key in ('text', 'channel', 'link_title', 'link_description', 'original'):
            if key in row:
                row[key] = core.text(row[key])
        preview = row.pop('thumbnail', None)
        if isinstance(preview, (bytes, bytearray)) and len(preview) <= 8192:
            row['preview'] = base64.b64encode(preview).decode('ascii')
    return rows


class Reader:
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

    def current(self):
        if self.core._news_backend(self.account) is not self.backend or self.backend.client is not self.client:
            raise PermissionError('News view changed')
        return self.core._push_generation, getattr(self.core, '_news_epoch', 0)

    def check(self, token):
        if token != self.current():
            raise PermissionError('News view changed')

    def accept(self, result, *, external=False):
        settings = settings_json(result)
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

    async def fetch(self, token):
        if not self.watching:
            self.client.add_event_handler(self.changed, events.Raw(types.UpdateForYouSettings))
            self.watching = True
        value = await _read(self.client, functions.feed.GetSettingsRequest())
        self.check(token)
        self.accept(value)

    async def settings(self, details):
        if type(details) is not bool:
            raise ValueError('Invalid news settings')
        token = self.current()
        async with self.lock:
            self.check(token)
            await self.fetch(token)
            answer = dict(self.snapshot)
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
        # The Telegram request uses only ids, never the contents of an unrelated conversation.
        for batch in batches(selected):
            self.check(token)
            posts = [types.InputFeedPost(await self.client.get_input_entity(r['peer']), r['id']) for r in batch]
            self.check(token)
            translations = await _read(self.client, functions.feed.TranslatePostsRequest(posts, settings['translate_to']),
                                       attempts=1)
            self.check(token)
            for row, translated in zip(batch, translations.result):
                if translated.text and not any(isinstance(e, types.MessageEntitySpoiler) for e in translated.entities):
                    value = self.core.text(translated.text)
                    if value and value != row['text']:
                        row['original'], row['text'] = row['text'], value
