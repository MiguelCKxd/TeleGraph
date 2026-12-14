"""One Telegram feed page at a time, scoped to the current mobile account."""
import asyncio
import json
import os

from telethon import errors
from .news_controls import Reader, present


class MobileNews:
    def invalidate_news(self):
        self._news_epoch = getattr(self, '_news_epoch', 0) + 1
        self._news_owner = None
        self._news_ads = {}

    # 4.1: the newest posts of each section stay on the device, with the account's data, so «Noticias» shows
    # them at once next time while Telegram answers. They go with the account (logout) and with the app's data.
    KEPT_NEWS = 20
    # 4.3: the posts are shown without waiting more than this for Telegram's sponsored posts of the first page
    # (they are a separate read that was often the slower one), and the first page of each section is read in
    # the background soon after connecting, so «Noticias» opens on recent posts.
    NEWS_ADS_GRACE = 1.5
    NEWS_PREFETCH_DELAY = 8
    NEWS_PREFETCH_AGE = 600

    def _news_kept(self, account, section):
        if not isinstance(account, str) or not account or '/' in account or section not in ('added', 'for_you'):
            raise ValueError('Invalid news page')
        return self.root / 'mobile' / f'news-{account}-{section}.json'

    def _keep_news(self, account, section, rows):
        path = self._news_kept(account, section)
        partial = path.with_name(path.name + '.partial')
        try:
            path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            partial.write_text(json.dumps(list(rows)[:self.KEPT_NEWS]), encoding='utf-8')
            os.replace(partial, path)
        except (OSError, TypeError, ValueError):
            partial.unlink(missing_ok=True)

    async def api_news_kept(self, account, section):
        """The posts kept from the last first page of a section, or none."""
        self._news_backend(account)
        path = self._news_kept(account, section)
        try:
            rows = json.loads(path.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            return {'rows': []}
        reader = self._reader(account)
        kept = reader.allowed([row for row in rows if isinstance(row, dict)]) if isinstance(rows, list) else []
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
        from tg_ascii.news_feed import news_page
        if (type(first) is not bool or section not in ('added', 'for_you') or type(refresh) is not bool
                or not isinstance(query, str) or len(query) > 512):
            raise ValueError('Invalid news page')
        backend = self._news_backend(account)
        generation, epoch = self._push_generation, getattr(self, '_news_epoch', 0)
        owner = (account, id(backend), generation)
        if getattr(self, '_news_owner', None) != owner:
            self._news_ads = {}
            self._news_owner = owner
        # 4.1: each post brings its blurred preview (a tiny JPEG Telegram already sends), so the feed shows
        # its pictures at once instead of waiting for one download per post.
        reader = self._reader(account)
        revision = reader.revision
        query = query.strip() if section == 'for_you' else ''
        metadata = {}
        options = dict(embedded_previews=True)
        if section == 'for_you':
            options.update(query=query, refresh=refresh, metadata=metadata)
        ads = None
        if first and not query:
            from tg_ascii.news_feed import _sponsored, functions
            feed = getattr(functions, 'feed', None)
            if feed is not None:
                ads = asyncio.ensure_future(_sponsored(backend.client, feed, section))
        try:
            result = await asyncio.wait_for(news_page(backend.client, section, cursor, limit, False,
                                                      **options), 45)
            if ads is not None and result.get('status') == 'ok':
                done, _ = await asyncio.wait({ads}, timeout=self.NEWS_ADS_GRACE)
                result['sponsored'], result['ad_policy'] = [], {}
                if done and ads.exception() is None:  # Sponsored posts never hide the feed (as news_page).
                    result['sponsored'], result['ad_policy'] = ads.result()
        finally:
            if ads is not None and not ads.done():
                ads.cancel()
        if (self._news_backend(account) is not backend or self._push_generation != generation
                or getattr(self, '_news_epoch', 0) != epoch):
            raise PermissionError('News view changed')
        if first:
            for ad in result.get('sponsored', ()):
                self._news_ads[(section, ad['id'])] = None
            while len(self._news_ads) > 256:
                self._news_ads.pop(next(iter(self._news_ads)))
        if result.get('status') == 'ok':
            rows = result.get('rows', [])
            interests = result.get('interests_at', -1)
            before = {id(row) for row in rows[:interests]} if interests >= 0 else set()
            rows = reader.allowed(present(self, backend, rows))
            reader.actions.register(section, rows, metadata, query)
            if section == 'for_you':
                try:
                    await asyncio.wait_for(reader.translate(rows), 8)
                except (errors.RPCError, OSError, ValueError, ImportError):
                    pass  # The original posts are usable when translation is unavailable.
            reader.check((generation, epoch))
            rows = reader.allowed(rows)
            result['rows'] = rows
            if interests >= 0:
                result['interests_at'] = sum(id(row) in before for row in rows)
            if cursor is None and not query and revision == reader.revision:
                self._keep_news(account, section, rows)
        return result

    def prefetch_news_soon(self, account):
        """Read the first page of each section a little after connecting, unless it was kept recently."""
        if getattr(self, '_news_prefetch', None) is not None and not self._news_prefetch.done():
            return
        self._news_prefetch = self.loop.create_task(self._prefetch_news(account))

    async def _prefetch_news(self, account):
        import time
        await asyncio.sleep(self.NEWS_PREFETCH_DELAY)
        for section in ('added', 'for_you'):
            try:
                kept = self._news_kept(account, section).stat().st_mtime
            except (OSError, ValueError):
                kept = 0
            if time.time() - kept < self.NEWS_PREFETCH_AGE:
                continue
            try:
                await self.api_news_page(account, section, first=False)
            except (PermissionError, ValueError, ConnectionError, OSError, asyncio.TimeoutError):
                return  # Another account, locked, in the background or offline: the window reads it when opened.
            except Exception as exc:  # Telegram refused the feed (not available for this account): leave it.
                print('news prefetch:', type(exc).__name__)
                return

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
