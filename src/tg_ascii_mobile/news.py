"""One Telegram feed page at a time, scoped to the current mobile account."""
import asyncio


class MobileNews:
    def invalidate_news(self):
        self._news_epoch = getattr(self, '_news_epoch', 0) + 1
        self._news_owner = None
        self._news_ads = {}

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
        result = await asyncio.wait_for(news_page(backend.client, section, cursor, limit, first), 45)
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
