"""Active stories in the mobile client. Telegram owns visibility and posting rights.

3.5 (11): stories are grouped by account with what is new first, and every action Telegram allows
on a story is available (story_actions). The same calls serve the watches through the phone."""
from . import story_actions as actions


class MobileStories:
    def story_backend(self, account):
        if self.locked or not self.feature('stories') or self.account != account or not self.backend:
            raise PermissionError('Stories unavailable')
        return self.backend

    async def story_call(self, account, operation):
        """Run one story request for `account` and refuse an answer that arrives for another one."""
        backend = self.story_backend(account)
        result = await operation(backend.client)
        if self.story_backend(account) is not backend:
            raise PermissionError('Account changed')
        return result

    async def api_stories(self, account, hidden=False):
        live = bool(getattr(self, 'native_group_call_manager', None)) and self.feature('calls')
        groups = await self.story_call(account, lambda client: actions.list_stories(client, hidden=bool(hidden), live=live))
        for group in groups:
            group['name'] = self.text(group['name'])
            for story in group['stories']:
                story['caption'] = self.text(story['caption'])
        return groups

    async def story_file(self, account, peer, ident, directory):
        from telethon import types
        backend = self.story_backend(account)
        try:
            item = await actions.story_item(backend.client, peer, ident)
        except LookupError:
            return None
        if isinstance(item.media, types.MessageMediaPhoto):
            suffix = '.jpg'
        elif isinstance(item.media, types.MessageMediaDocument):
            suffix = '.mp4'
        else:
            return None
        return await backend.download_media(item.media, directory / ('story' + suffix))

    async def api_story_read(self, account, peer, id):
        # A creator can replay their own story without registering a viewer or a read receipt, and
        # nothing is marked seen if the account changed while its identity was being read.
        backend = self.story_backend(account)
        own = await backend.client.get_peer_id('me')
        if self.story_backend(account) is not backend:
            raise PermissionError('Account changed')
        return await actions.mark_seen(backend.client, int(peer), int(id), me=own)

    async def api_story_react(self, account, peer, id, emoji=None):
        return await self.story_call(account, lambda client: actions.react(client, int(peer), int(id), emoji or None))

    async def api_story_reply(self, account, peer, id, text):
        return await self.story_call(account, lambda client: actions.reply(client, int(peer), int(id), str(text)))

    async def api_story_share(self, account, peer, id, target, caption=''):
        return await self.story_call(account, lambda client: actions.share(client, int(peer), int(id), int(target),
                                                                           str(caption or '')[:1024]))

    async def api_story_link(self, account, peer, id):
        return await self.story_call(account, lambda client: actions.link(client, int(peer), int(id)))

    async def api_story_hide(self, account, peer, hidden=True):
        return await self.story_call(account, lambda client: actions.set_hidden(client, int(peer), bool(hidden)))

    async def api_story_viewers(self, account, id, offset=''):
        result = await self.story_call(account, lambda client: actions.viewers(client, int(id), str(offset or '')))
        for row in result['rows']:
            row['name'] = self.text(row['name'])
        return result

    async def api_story_pin(self, account, id, pinned=True):
        return await self.story_call(account, lambda client: actions.set_pinned(client, int(id), bool(pinned)))

    async def api_story_delete(self, account, id):
        return await self.story_call(account, lambda client: actions.delete(client, int(id)))

    async def api_story_report(self, account, peer, id, option='', message=''):
        return await self.story_call(account, lambda client: actions.report(client, int(peer), int(id),
                                                                            str(option or ''), str(message or '')))

    async def api_story_options(self, account, peer=0):
        from .story_creator import story_options
        return await story_options(self, account, peer)

    async def api_story_live(self, account, action, options=None, token=None):
        from .story_live import live_action
        return await live_action(self, account, action, options, token)

    async def api_publish_story(self, account, key, caption='', audience='contacts', options=None):
        backend = self.story_backend(account)
        path = self.staged(key)
        if audience not in ('contacts', 'everyone', 'close', 'selected') or (audience == 'selected' and not options):
            raise ValueError('Invalid story audience')
        pending = self.__dict__.setdefault('_publishing_stories', set())
        if path in pending:
            raise ValueError('Upload in progress')
        pending.add(path)
        try:
            from .story_creator import publish
            await publish(self, backend, account, path, caption, audience, options)
            path.unlink(missing_ok=True)
        finally:
            pending.discard(path)
        return True
