"""Short watch pages of Telegram news. Shared by the phone, Wear and standalone watchOS."""
import asyncio
import base64
import time
from urllib.parse import urlsplit


class WatchNews:
    def __init__(self, visit, owner, client, section):
        self.visit, self.owner, self.client_id, self.section = visit, owner, id(client), section
        self.step, self.last = -1, {}
        self.seen, self.pending, self.ads = set(), [], []
        self.cursor, self.more, self.first = None, True, True
        self.displayed, self.next_ad_after, self.gap = 0, 0, 1
        self.ad_time, self.ad_delay = 0, 0
        self.lock = asyncio.Lock()
        self.viewed = set()

    def check_visit(self, host):
        if getattr(host, '_watch_news', None) is not self:
            raise ValueError('The news view changed.')

    async def page(self, host, client, step):
        from tg_ascii.news_feed import news_page

        async with self.lock:
            self.check_visit(host)
            if type(step) is not int or step < 0:
                raise ValueError('Invalid news page.')
            if self.step == step:
                return self.last
            if step != self.step + 1:
                raise ValueError('Invalid news page.')
            ready_ad = self.ads and self.displayed >= self.next_ad_after and time.monotonic() >= self.ad_time
            if not ready_ad and not self.pending and self.more:
                options = {'sponsored_timeout': .35} if self.first else {}
                page = await news_page(client, self.section, self.cursor, limit=6, first=self.first, **options)
                self.check_visit(host)
                if page['status'] != 'ok':
                    self.last = {'status': page['status'], 'account': self.owner, 'rows': [], 'more': False}
                    self.step = step
                    return self.last
                self.cursor, self.more = page['cursor'], page['more']
                if self.first:
                    self.ads = list(page['sponsored'])
                    policy = page['ad_policy']
                    self.next_ad_after = max(0, policy.get('first_after_posts') or 0)
                    self.gap = max(1, policy.get('posts_between') or 1)
                    self.ad_time = time.monotonic() + max(0, policy.get('start_delay') or 0)
                    self.ad_delay = max(0, policy.get('between_delay') or 0)
                    self.first = False
                from .store_restrictions import restriction
                for row in page['rows']:
                    key = (row['peer'], row['id'])
                    # App Store build: no posts that Telegram restricts on iOS.
                    if restriction(row) is not None:
                        continue
                    row.pop('restrictions', None)
                    if key not in self.seen:
                        self.seen.add(key)
                        self.pending.append({**row, 'text': row['text'][:220]})
                if self.section == 'for_you' and not self.pending:
                    self.more = False  # A repeat recommendation batch has no offset to advance.
            due = bool(self.ads and time.monotonic() >= self.ad_time)
            ad = None
            if due and self.displayed >= self.next_ad_after:
                # Give the sponsored item its own short page on the round screen.
                ad = self.ads.pop(0)
                self.next_ad_after = self.displayed + self.gap
                self.ad_time = time.monotonic() + self.ad_delay
                rows = []
            else:
                count = min(6, self.next_ad_after - self.displayed) if due else 6
                rows, self.pending = self.pending[:count], self.pending[count:]
                self.displayed += len(rows)
            more = bool(self.pending or self.more or (due and self.displayed >= self.next_ad_after))
            self.step = step
            self.last = {'status': 'ok', 'account': self.owner, 'rows': rows, 'ad': ad, 'more': more}
            return self.last

    async def source(self, host, client, peer, ident, thumbnail):
        from telethon import types, utils
        from tg_ascii.news_feed import _posts

        if type(peer) is not int or type(ident) is not int:
            raise ValueError('Invalid news source.')
        row = next((r for r in self.last.get('rows', []) if (peer, ident) == (r['peer'], r['id'])), None)
        if not row:
            raise ValueError('Invalid news source.')
        entity = await client.get_entity(peer)
        self.check_visit(host)
        if not isinstance(entity, types.Channel) or not entity.broadcast or utils.get_peer_id(entity) != peer:
            return {'status': 'unavailable'}
        message = await client.get_messages(entity, ids=ident)
        self.check_visit(host)
        if (not isinstance(message, types.Message) or message.id != ident
                or utils.get_peer_id(message.peer_id) != peer):
            return {'status': 'unavailable'}
        # Apply the same UTF-16 spoiler and protected-thumbnail rules to the refetched post.
        rows = _posts([message], {entity.id: entity})
        if not rows:
            return {'status': 'unavailable'}
        result = {**rows[0], 'status': 'ok', 'account': self.owner}
        if not thumbnail or not row.get('preview_safe') or not result['preview_safe']:
            return result
        media = message.media
        sizes = getattr(getattr(media, 'photo', None), 'sizes', ()) or getattr(getattr(media, 'document', None), 'thumbs', ()) or ()
        small = [s for s in sizes if type(getattr(s, 'size', None)) is int and 0 < s.size <= 24000]
        if small:
            try:
                data = await client.download_media(message, bytes, thumb=max(small, key=lambda s: s.size))
                if data and len(data) <= 24000 and data.startswith(b'\xff\xd8'):
                    result['image'] = base64.b64encode(data).decode('ascii')
            except Exception:
                pass  # The selected message remains readable if the thumbnail is unavailable.
        return result

    async def ad_event(self, host, client, body):
        from tg_ascii.news_feed import news_ad_event
        async with self.lock:
            self.check_visit(host)
            ad = self.last.get('ad')
            if not ad or ad['id'] != body.get('id'):
                raise ValueError('Invalid sponsored item.')
            clicked = body.get('clicked') is True
            if clicked or ad['id'] not in self.viewed:
                await news_ad_event(client, ad['id'], clicked=clicked)
                if not clicked:
                    self.viewed.add(ad['id'])
            url = ad['url']
            try:
                parsed = urlsplit(url)
                allowed = (parsed.scheme.lower() in ('https', 'http', 'tg') and parsed.hostname
                           and not any(ord(ch) < 32 for ch in url))
            except ValueError:
                allowed = False
            return {'url': url if clicked and allowed else ''}


async def watch_news_request(host, client, owner, body):
    """Keep the request bound to the account, connection, section and open screen."""
    op, visit = body['op'], body.get('visit')
    if not isinstance(visit, str) or not 1 <= len(visit) <= 64:
        raise ValueError('Invalid news view.')
    old = getattr(host, '_watch_news', None)
    if op == 'news_close':
        if old is not None and old.visit == visit:
            host._watch_news = None
        return {'ok': True}
    step = body.get('step', 0)
    if op == 'news' and type(step) is int and step == 0 and (old is None or old.visit != visit):
        section = body.get('section')
        if section not in ('added', 'for_you'):
            raise ValueError('Invalid news section.')
        host._watch_news = WatchNews(visit, owner, client, section)
    pager = getattr(host, '_watch_news', None)
    if not pager or (pager.visit, pager.owner, pager.client_id) != (visit, owner, id(client)):
        raise ValueError('The active account changed.')
    if op == 'news':
        if pager.section != body.get('section'):
            raise ValueError('Invalid news section.')
        result = await pager.page(host, client, step)
    elif op == 'news_source':
        prefs = getattr(host, 'prefs', None)
        thumbnail = body.get('thumbnail', True) is True and (not prefs or prefs.values.get('photo_previews', True))
        result = await pager.source(host, client, body.get('peer'), body.get('id'), thumbnail)
    elif op == 'news_ad':
        result = await pager.ad_event(host, client, body)
    else:
        raise ValueError('Invalid news operation.')
    pager.check_visit(host)
    return result


async def news_options(client, owner, body, valid, *, mobile=None):
    """Only account-bound controls. The paired watch uses the app's normal settings and cache invalidation."""
    from tg_ascii.news_settings import change_request, feed, news_interests, settings_json

    valid()
    if not owner or body.get('account', owner) != owner or feed is None:
        raise ValueError('The active account changed.')
    changes = body.get('changes')
    summary = body.get('summary') is True
    if changes is not None:
        if (summary or body.get('account') != owner or not isinstance(changes, dict) or len(changes) != 1
                or not set(changes) <= {'include_archived', 'expanded', 'section', 'selected'}):
            raise ValueError('Invalid news settings')
        request = change_request({'include_archived': True}, changes)  # validate before contacting Telegram
    if mobile:
        if changes:
            data = await mobile.api_news_update(owner, changes)
        else:
            data = await mobile.api_news_settings(owner, details=not summary)
    else:
        if changes:
            value = await asyncio.wait_for(client(request), 20)
            valid()
            if isinstance(request, feed.SetInterestCategoriesRequest):
                if value is not True:
                    raise ValueError('News unavailable')
                return dict(account=owner, selected=request.category_ids)
            data = settings_json(getattr(value, 'settings', value))
        else:
            data = settings_json(await asyncio.wait_for(client(feed.GetSettingsRequest()), 12))
            valid()
            if not summary:
                data.update(await asyncio.wait_for(news_interests(client), 15))
    valid()
    result = {k: data[k] for k in ('include_archived', 'expanded', 'section', 'selected') if k in data}
    if 'categories' in data:
        result['categories'] = [dict(id=c['id'], title=c['title'][:100]) for c in data['categories'][:80]]
    return dict(result, account=owner)
