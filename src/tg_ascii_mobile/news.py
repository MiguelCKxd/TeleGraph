"""One Telegram feed page at a time, scoped to the current mobile account."""
import asyncio
import json
import os
import time

from telethon import errors
from .news_controls import Reader, present
from .store_restrictions import active, ignored_reasons


class MobileNews:
    def invalidate_news(self):
        self._news_epoch = getattr(self, '_news_epoch', 0) + 1
        self._stop_news_prefetch()
        self._news_owner = None
        self._news_ads = {}

    def _stop_news_prefetch(self):
        prefetch = getattr(self, '_news_prefetch', None)
        if prefetch is not None and not prefetch.done():
            prefetch.cancel()
        self._news_prefetch = None
        # The account may already be detached or replaced when the window closes.
        for task in self.__dict__.pop('_news_settings_tasks', ()):
            if not task.done():
                task.cancel()

    # 4.1: the newest posts of each section stay on the device, with the account's data, so «Noticias» shows
    # them at once next time while Telegram answers. They go with the account (logout) and with the app's data.
    KEPT_NEWS = 20
    # 4.3: the posts are shown without waiting more than this for Telegram's sponsored posts of the first page
    # (they are a separate read that was often the slower one), and the first page of each section is read in
    # the background soon after connecting, so «Noticias» opens on recent posts.
    NEWS_ADS_GRACE = .35
    NEWS_PREFETCH_DELAY = 2
    NEWS_HANDOFF_AGE = 30
    NEWS_PREFETCH_AGE = 600

    def _news_kept(self, account, section):
        if not isinstance(account, str) or not account or '/' in account or section not in ('added', 'for_you'):
            raise ValueError('Invalid news page')
        return self.root / 'mobile' / f'news-{account}-{section}.json'

    def _news_policy(self):
        return sorted(ignored_reasons(getattr(self.backend, '_capability_config', None) or {}))

    # 5.0.1: the messages of the News pages served lately, so their pictures do not cost a Telegram request each
    # (news posts are never in `histories`). Bounded and short-lived: a file reference does not last forever.
    NEWS_MEDIA_LIMIT = 400
    NEWS_MEDIA_SECONDS = 30 * 60

    def remember_news_media(self, account, messages):
        from collections import OrderedDict
        from telethon import utils
        store = getattr(self, '_news_media', None)
        if store is None:
            store = self._news_media = OrderedDict()
        now = time.monotonic()
        for message in messages:
            try:
                key = (account, utils.get_peer_id(message.peer_id), message.id)
            except (TypeError, ValueError, AttributeError):
                continue
            store.pop(key, None)
            store[key] = (now, message)
        while len(store) > self.NEWS_MEDIA_LIMIT:
            store.popitem(last=False)

    def news_media(self, account, peer, ident):
        store = getattr(self, '_news_media', None)
        entry = store.get((account, peer, ident)) if store else None
        if entry is None:
            return None
        if time.monotonic() - entry[0] > self.NEWS_MEDIA_SECONDS:
            store.pop((account, peer, ident), None)
            return None
        return entry[1]

    def _keep_news(self, account, section, rows):
        path = self._news_kept(account, section)
        partial = path.with_name(path.name + '.partial')
        try:
            path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            kept = rows[:self.KEPT_NEWS]
            if active():
                kept = {'ios_policy': self._news_policy(), 'rows': kept}
            partial.write_text(json.dumps(kept, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
            os.replace(partial, path)
        except (OSError, TypeError, ValueError):
            try:
                partial.unlink(missing_ok=True)
            except OSError:
                pass  # A full or read-only cache must not break the network response.

    async def api_news_kept(self, account, section):
        """The posts kept from the last first page of a section, or none."""
        self._news_backend(account)
        path = self._news_kept(account, section)
        try:
            rows = json.loads(path.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            return {'rows': []}
        # A development build can have stored unfiltered rows. Never expose them in a store build.
        if active():
            if not isinstance(rows, dict) or rows.get('ios_policy') != self._news_policy():
                return {'rows': []}
            rows = rows.get('rows')
        reader = self._reader(account)
        if not isinstance(rows, list):
            return {'rows': []}
        kept = reader.allowed([r for r in rows[:self.KEPT_NEWS] if isinstance(r, dict)
                               and type(r.get('peer')) is int and type(r.get('id')) is int
                               and type(r.get('date', 0)) is int])
        reader.actions.register(section, kept, {})
        return {'rows': kept}

    def forget_news(self, account):
        for section in ('added', 'for_you'):
            try:
                self._news_kept(account, section).unlink(missing_ok=True)
            except (OSError, ValueError):
                pass

    def _news_backend(self, account):
        if (not account or account != self.account or self.locked or self.in_background
                or self.stage != 'ready' or self.backend is None):
            raise PermissionError('News unavailable')
        return self.backend

    def _reader(self, account):
        backend = self._news_backend(account)
        reader = getattr(backend, '_mobile_feed', None)
        if not isinstance(reader, Reader) or reader.account != account or reader.client is not backend.client:
            reader = backend._mobile_feed = Reader(self, account, backend)
        return reader

    async def api_news_page(self, account, section, cursor=None, limit=20, first=True, refresh=False, query=''):
        return await self._news_page(account, section, cursor, limit, first, refresh, query)

    async def _news_page(self, account, section, cursor, limit, first, refresh, query, *, prefetch=False):
        if (type(first) is not bool or section not in ('added', 'for_you') or type(refresh) is not bool
                or type(limit) is not int or not 1 <= limit <= 50
                or not isinstance(query, str) or len(query) > 512):
            raise ValueError('Invalid news page')
        reader = self._reader(account)
        token = reader.current()
        owner = (account, id(reader.backend), token[0])
        if getattr(self, '_news_owner', None) != owner:
            self._news_ads = {}
            self._news_owner = owner
        query = query.strip() if section == 'for_you' else ''
        # A second For You page has no cursor either. It must not replace the first page on disk.
        head = first and not query and cursor is None
        if head and refresh:
            reader.prepared.pop(section, None)
            reader.heads[section] = object()
        edition = reader.edition(section)
        key = (token, section, limit, edition)
        ads = None
        if first and not query and not prefetch:
            from tg_ascii.news_feed import _sponsored, functions
            feed = getattr(functions, 'feed', None)
            if feed is not None:
                ads = asyncio.create_task(reader.shared(('ads', token, section, edition),
                                                        lambda: _sponsored(reader.client, feed, section)))

        async def read():
            # Hand a just-prepared first page to the first real viewer, including
            # its cursor and interests. Searches, explicit refreshes and ads stay live.
            if head and not prefetch:
                ready = reader.prepared.pop(section, None)
                if ready and ready[0] == key and time.monotonic() - ready[1] < self.NEWS_HANDOFF_AGE:
                    reader.check_page(token, section, edition)
                    return ready[2]
            page = await self._read_news(reader, token, section, cursor, limit, refresh, query, head, edition)
            if prefetch and head and page.get('status') == 'ok' and page.get('rows'):
                reader.prepared[section] = (key, time.monotonic(), page)
            return page

        try:
            if head:
                try:
                    result = await reader.shared(key, read)
                    # A viewer can also have joined the prefetch while it was in flight.
                    if not prefetch and reader.prepared.get(section, (None,))[0] == key:
                        reader.prepared.pop(section, None)
                except PermissionError:
                    # Changed account, feed edition or visibility is never an offline hit.
                    raise
                except (OSError, errors.ServerError, errors.TimedOutError):
                    reader.check_page(token, section, edition)
                    if prefetch:
                        raise
                    kept = await self.api_news_kept(account, section)
                    reader.check_page(token, section, edition)
                    if not kept['rows']:
                        raise
                    result = dict(status='ok', rows=kept['rows'], cached=True, more=False, cursor=None)
            else:
                result = await read()
            reader.check(token)
            if ads is not None and result.get('status') == 'ok' and not result.get('cached'):
                done, _ = await asyncio.wait({ads}, timeout=self.NEWS_ADS_GRACE)
                reader.check(token)
                sponsored, policy = [], {}
                if done and not ads.cancelled() and ads.exception() is None:
                    sponsored, policy = ads.result()
                result = dict(result, sponsored=sponsored, ad_policy=policy)
        finally:
            if ads is not None:
                if not ads.done():
                    ads.cancel()
                await asyncio.gather(ads, return_exceptions=True)

        # Closing the ad request can suspend this coroutine too. Authorize nothing until it is done.
        reader.check_page(token, section, edition)
        if first:
            for ad in result.get('sponsored', ()):
                self._news_ads[(section, ad['id'])] = None
            while len(self._news_ads) > 256:
                self._news_ads.pop(next(iter(self._news_ads)))
        if result.get('rows') and (reader.hidden_peers or reader.dismissed):
            rows_before_ads = result['rows']
            visible = reader.allowed(rows_before_ads)
            if len(visible) != len(result['rows']):
                result = dict(result, rows=visible)
                if result.get('interests_at', -1) >= 0:
                    result['interests_at'] = len(reader.allowed(rows_before_ads[:result['interests_at']]))
        return result

    async def _read_news(self, reader, token, section, cursor, limit, refresh, query, head, edition):
        from tg_ascii.news_feed import news_page
        reader.check_page(token, section, edition)
        metadata = {}
        kept = []
        options = dict(embedded_previews=True, keep=kept)
        if section == 'for_you':
            options.update(query=query, refresh=refresh, metadata=metadata)

        # A page may contain only service messages, hidden channels or posts unavailable on this
        # platform. Follow at most two advancing cursors, without an unbounded scan or a new timeout.
        async with asyncio.timeout(45):
            for _ in range(3):
                try:
                    result = await news_page(reader.client, section, cursor, limit, False, **options)
                except (TimeoutError, errors.TimedOutError):
                    # On slow connections a full batch can exhaust all transport retries.
                    # Only reduce an initial, unfiltered batch. Never replay a refresh or a mutation.
                    if not head or refresh or limit <= 8 or cursor is not None:
                        raise
                    reader.check_page(token, section, edition)
                    kept.clear()
                    metadata.clear()
                    limit = 8
                    result = await news_page(reader.client, section, cursor, limit, False, **options)
                reader.check_page(token, section, edition)
                if result.get('status') != 'ok':
                    return result
                rows = result.get('rows', [])
                interests = result.get('interests_at', -1)
                before = {id(row) for row in rows[:interests]} if interests >= 0 else set()
                rows = reader.allowed(present(self, reader.backend, rows))
                next_cursor = result.get('cursor')
                if (rows or section != 'added' or not result.get('more')
                        or not next_cursor or next_cursor == cursor):
                    break
                cursor = next_cursor
        if section == 'for_you':
            try:
                await asyncio.wait_for(reader.translate(rows), 8)
            except (errors.RPCError, OSError, ValueError, ImportError):
                pass  # Use original posts if translation is unavailable.
        reader.check_page(token, section, edition)
        rows = reader.allowed(rows)
        result['rows'] = rows
        if interests >= 0:
            result['interests_at'] = sum(id(row) in before for row in rows)
        reader.actions.register(section, rows, metadata, query)
        self.remember_news_media(reader.account, kept)
        if head and (rows or not result.get('more')):
            self._keep_news(reader.account, section, rows)
        return result

    def prefetch_news_soon(self, account):
        """Read the first page of each section a little after connecting, unless it was kept recently."""
        if self.in_background or self.locked:
            return
        # A burst of foreground notifications must not multiply failed reads.
        if getattr(self, '_news_attempt', None) == (account, id(self.backend)) and (
                time.monotonic() - self._news_attempt_time < 60):
            return
        pending = getattr(self, '_news_prefetch', None)
        if pending is not None and not pending.done():
            if self._news_prefetch_account == account:
                return
            pending.cancel()
        self._news_prefetch_account = account
        self._news_prefetch = self.loop.create_task(self._prefetch_news(account))

    async def _prefetch_news(self, account):
        backend = self.backend
        await asyncio.sleep(self.NEWS_PREFETCH_DELAY)
        if (backend is None or self.backend is not backend or account != self.account or self.locked
                or self.in_background or self.stage != 'ready' or getattr(self, 'connection', 'online') != 'online'):
            return
        self._news_attempt = (account, id(backend))
        self._news_attempt_time = time.monotonic()

        async def prefetch(section):
            try:
                kept = self._news_kept(account, section).stat().st_mtime
            except (OSError, ValueError):
                kept = 0
            try:
                if (0 <= time.time() - kept < self.NEWS_PREFETCH_AGE
                        and (await self.api_news_kept(account, section))['rows']):
                    return
                await self._news_page(account, section, None, 20, True, False, '', prefetch=True)
            except (PermissionError, ValueError, OSError, errors.RPCError):
                return  # A failure of one section need not prevent loading the other.
            except Exception as exc:
                print('news prefetch:', type(exc).__name__)

        await asyncio.gather(prefetch('added'), prefetch('for_you'))

    async def api_news_ad_event(self, account, section, ad_id, clicked=False):
        from tg_ascii.news_feed import news_ad_event
        backend = self._news_backend(account)
        owner = (account, id(backend), self._push_generation)
        epoch = getattr(self, '_news_epoch', 0)
        if (type(clicked) is not bool or not isinstance(ad_id, str)
                or section not in ('added', 'for_you') or getattr(self, '_news_owner', None) != owner
                or (section, ad_id) not in self._news_ads):
            raise PermissionError('Sponsored message unavailable')
        await asyncio.wait_for(news_ad_event(backend.client, ad_id, clicked=clicked), 15)
        if (self._news_backend(account) is not backend or self._push_generation != owner[2]
                or self._news_owner != owner or getattr(self, '_news_epoch', 0) != epoch):
            raise PermissionError('News view changed')
        return True

    async def api_news_settings(self, account, details=False):
        """Read the account's news settings and optionally its interests and chat folders."""
        return await self._reader(account).settings(details)

    async def api_news_update(self, account, changes):
        """Change only the specified Telegram feed settings for the active account."""
        return await self._reader(account).update(changes)

    async def api_news_hidden(self, account, offset='', query=''):
        """One searchable page of channels hidden from recommendations."""
        return await self._reader(account).hidden(offset, query)

    async def api_news_action(self, account, section, action, peer=0, id=0):
        """Handle a rating, channel visibility change, mark-all-read or explicit post action."""
        return await self._reader(account).action(section, action, peer, id)

    async def api_news_preview(self, account, peer, id):
        """Show a short channel preview around this post without opening a conversation."""
        return await self._reader(account).preview(peer, id)
