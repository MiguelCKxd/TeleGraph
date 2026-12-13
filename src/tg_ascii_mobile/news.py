"""One Telegram feed page at a time, scoped to the current mobile account."""
import asyncio
import base64
import json
import os


class MobileNews:
    def invalidate_news(self):
        self._news_epoch = getattr(self, '_news_epoch', 0) + 1
        self._news_owner = None
        self._news_ads = {}

    # 4.1: the newest posts of each section stay on the device, with the account's data, so «Noticias» shows
    # them at once next time while Telegram answers. They go with the account (logout) and with the app's data.
    KEPT_NEWS = 20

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
        return {'rows': [row for row in rows if isinstance(row, dict)] if isinstance(rows, list) else []}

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

    async def api_news_page(self, account, section, cursor=None, limit=20, first=True):
        from tg_ascii.news_feed import news_page
        if type(first) is not bool or section not in ('added', 'for_you'):
            raise ValueError('Invalid news page')
        backend = self._news_backend(account)
        generation, epoch = self._push_generation, getattr(self, '_news_epoch', 0)
        owner = (account, id(backend), generation)
        if getattr(self, '_news_owner', None) != owner:
            self._news_ads = {}
            self._news_owner = owner
        # 4.1: each post brings its blurred preview (a tiny JPEG Telegram already sends), so the feed shows
        # its pictures at once instead of waiting for one download per post.
        result = await asyncio.wait_for(news_page(backend.client, section, cursor, limit, first,
                                                  embedded_previews=True), 45)
        if (self._news_backend(account) is not backend or self._push_generation != generation
                or getattr(self, '_news_epoch', 0) != epoch):
            raise PermissionError('News view changed')
        if first:
            for ad in result.get('sponsored', ()):
                self._news_ads[(section, ad['id'])] = None
            while len(self._news_ads) > 256:
                self._news_ads.pop(next(iter(self._news_ads)))
        from .store_restrictions import active, ignored_reasons, visible_news
        if active():
            # App Store build: no posts that Telegram restricts on iOS.
            result['rows'] = visible_news(result.get('rows', ()), ignored_reasons(
                getattr(backend, '_capability_config', None) or {}))
        for row in result.get('rows', ()):
            row.pop('restrictions', None)
            row['text'] = self.text(row['text'])
            row['channel'] = self.text(row['channel'])
            preview = row.pop('thumbnail', None)
            if isinstance(preview, (bytes, bytearray)) and len(preview) <= 8192:
                row['preview'] = base64.b64encode(preview).decode('ascii')
        if first and cursor is None and result.get('status') == 'ok':
            self._keep_news(account, section, result.get('rows', ()))
        return result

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
