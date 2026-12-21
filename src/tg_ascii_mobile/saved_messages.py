"""Saved Messages 2.0. All origins belong to the authenticated user's self chat."""
import asyncio

from tg_ascii.preferences import read_json, write_json


class SavedMessages:
    def _saved_context(self, account):
        backend = self.backend
        self.check_backend_context(account, backend)
        if backend is None or not account:
            raise ValueError('The active account changed.')
        return backend

    async def api_saved_view(self, account, chats=None):
        """Only the menu changes the next opening mode. Tapping the title is transient."""
        self._saved_context(account)
        # Registry slots can be reused after logout. Bind the mode to the actual Telegram identity.
        owner = str(getattr(self.accounts, 'identities', {}).get(account) or account)
        path = self.root / 'mobile' / 'saved-views.json'
        views = read_json(path, {})
        if not isinstance(views, dict):
            views = {}
        if chats is not None:
            if type(chats) is not bool:
                raise ValueError('Invalid view')
            if chats:
                views[owner] = True
            else:
                views.pop(owner, None)
            write_json(path, views)
            return chats
        return views.get(owner) is True

    async def _saved_request(self, account, operation, **options):
        from tg_ascii import saved_dialogs
        backend = self._saved_context(account)
        result = await asyncio.wait_for(getattr(saved_dialogs, operation)(backend, **options), 35)
        self.check_backend_context(account, backend)
        return result

    async def api_saved_dialogs(self, account, offset=''):
        page = await self._saved_request(account, 'saved_dialogs', offset=offset)
        return {**page, 'dialogs': [{**d, 'name': self.text(d['name']), 'preview': self.text(d['preview'])}
                                    for d in page['dialogs']]}

    async def api_saved_history(self, account, peer=None, offset=0, query='', tags=()):
        page = await self._saved_request(account, 'saved_history', peer=peer, offset=offset, query=query, tags=tags)
        rows = []
        for entry in page['messages']:
            row = self.message_json(entry['message'])
            if row:
                # Store builds may replace a message with an availability notice.
                # Never reattach raw tags or reactions removed during that conversion.
                if not getattr(entry['message'], '_uneditable', False):
                    row.update(saved_tags=entry['saved_tags'], legacy_reactions=entry['legacy_reactions'])
                rows.append(row)
        return {**page, 'messages': rows}

    async def api_saved_pin(self, account, peer, pinned):
        return await self._saved_request(account, 'saved_pin', peer=peer, pinned=pinned)

    async def api_saved_order(self, account, peers):
        return await self._saved_request(account, 'saved_order', peers=peers)

    async def api_saved_tags(self, account, peer=None):
        return await self._saved_request(account, 'saved_tags', peer=peer)

    async def api_saved_tag(self, account, id, value, enabled):
        return await self._saved_request(account, 'saved_tag', id=id, value=value, enabled=enabled)

    async def api_saved_tag_title(self, account, value, title=''):
        return await self._saved_request(account, 'saved_tag_title', value=value, title=title)
