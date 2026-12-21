"""Authenticated, account-scoped access to cloud features."""
import asyncio


class AccountTools:
    async def api_telegram_panel(self, account, page, peer=0, topic_id=None, args=None):
        """Account-bound Telegram tools. Actions are never replayed automatically."""
        from .cloud_actions import show_panel
        return await show_panel(self, account, page, peer, topic_id, args)

    async def api_mentions(self, account, peer, action='next', ids=(), topic_id=None, window_peer=None,
                           include_message=False):
        """Navigate or acknowledge mentions in the visible chat or topic."""
        from .cloud_actions import mentions
        return await mentions(self, account, peer, action, ids, topic_id, window_peer, include_message)

    def _tools_context(self, account):
        backend = self.backend
        self.check_backend_context(account, backend)
        if backend is None or not account:
            raise ValueError('The active account changed.')
        return backend

    async def _account_tool(self, account, name, *args, **kwargs):
        from tg_ascii import account_tools
        backend = self._tools_context(account)
        result = await asyncio.wait_for(getattr(account_tools, name)(backend, *args, **kwargs), 45)
        self.check_backend_context(account, backend)
        return result

    async def api_birthdays(self, account):
        rows = await self._account_tool(account, 'birthdays')
        return [{**row, 'name': self.text(row['name'])} for row in rows]

    async def api_business_info(self, account):
        return await self._account_tool(account, 'business_info')

    async def api_business_location(self, account, address, lat=None, lon=None):
        return await self._account_tool(account, 'business_location', address, lat, lon)

    async def api_business_hours(self, account, timezone, hours):
        return await self._account_tool(account, 'business_hours', timezone, hours)

    async def api_tone_library(self, account):
        library = await self._account_tool(account, 'tone_library')
        return {**library, 'items': [{**r, 'title': self.text(r['title'])} for r in library['items']]}

    async def api_tone_preview(self, account, tone):
        from .notification_tones import playable
        data = await self._account_tool(account, 'tone_preview', tone)
        if self.system == 'iOS':
            backend = self.backend
            data = await asyncio.to_thread(playable, data)
            self.check_backend_context(account, backend)
        return data

    async def api_tone_change(self, account, action, tone='', peer=0, message_id=0, filename='', data=''):
        backend = self._tools_context(account)

        def allowed(message):
            self.check_backend_context(account, backend)
            entity = next((getattr(row, 'entity', None) for row in self.chats if row.id == int(peer)), None)
            return (message.id == int(message_id) and not getattr(entity, 'noforwards', False)
                    and self.restriction(message, getattr(message, 'chat', None), entity) is None)

        result = await self._account_tool(account, 'tone_change', action, tone, int(peer), int(message_id),
                                          filename, data, allowed,
                                          validate=lambda: self.check_backend_context(account, backend))
        if action == 'remove' and self.system == 'iOS':
            from .notification_tones import remove
            await remove(backend, account, tone)
        return result

    def _restricted_results(self, peers):
        # A search response can contain only a partial channel. Keep the
        # restrictions already known on the device even if it omits them.
        from . import store_restrictions
        if not store_restrictions.active():
            return {}
        wanted = set(peers)
        return {row.id: text for row in self.chats if row.id in wanted and
                (text := self.restriction(getattr(row, 'entity', None))) is not None}

    def _cloud_message(self, peer, message, blocked):
        if peer in blocked:
            from .store_restrictions import hide
            message = hide(message, blocked[peer])
        return self.message_json(message)

    async def api_global_page(self, account, query, offset='', kind='all', scope='all',
                              min_date=0, max_date=0, archived=False):
        from tg_ascii.account_tools import decode_cursor, encode_cursor
        backend = self._tools_context(account)
        query = str(query or '').strip()
        filters = (account, query, kind, scope, min_date, max_date, archived)
        cursor = await decode_cursor(backend, offset, filters)
        self.check_backend_context(account, backend)
        if not query and kind == 'all':
            return {'messages': [], 'chats': [], 'next': ''}
        async def public():
            if offset or len(query) < 2 or kind != 'all' or archived or min_date or max_date:
                return []
            rows = await self._global_chats(backend, query)
            allowed = {'users': ('user', 'bot'), 'groups': ('group', 'megagroup'), 'channels': ('channel',)}
            return [r for r in rows if scope == 'all' or r['kind'] in allowed.get(scope, ())]
        chats, (found, more) = await asyncio.gather(public(), asyncio.wait_for(backend.global_messages(
            query, cursor, kind, scope, min_date, max_date, archived), 35))
        self.check_backend_context(account, backend)
        token = encode_cursor(backend, more, filters)
        blocked = self._restricted_results(p for p, _, _ in found)
        return {'chats': chats, 'next': token if token != offset else '',
                'messages': [{'peer': p, 'name': self.text(name), 'message': self._cloud_message(p, msg, blocked)}
                             for p, name, msg in found]}
