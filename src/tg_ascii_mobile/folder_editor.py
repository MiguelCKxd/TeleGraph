"""4.2: Telegram's folder editor (Settings › Chat folders), point 3 of PLAN-4.2.md.

Create a folder, rename it (its custom emoji kept), give it an icon and a tag colour, choose the chats and the
kinds of chat it shows and the ones it leaves out, order the folders and delete them, all saved to Telegram
(messages.updateDialogFilter / updateDialogFiltersOrder) through the shared core's FolderFeatures, which keeps
what Telegram owns (pinned chats, a shared folder's links). Telegram's recommended folders are offered too.
"""
import asyncio

from telethon import types, utils

# The kinds of chat a folder includes (Telegram's «Chat types»), then the ones it leaves out.
INCLUDE_RULES = ('contacts', 'non_contacts', 'groups', 'broadcasts', 'bots')
EXCLUDE_RULES = ('exclude_muted', 'exclude_read', 'exclude_archived')
RULES = INCLUDE_RULES + EXCLUDE_RULES

# The icons Telegram offers for a folder (DialogFilter.emoticon), in the order of its picker.
FOLDER_ICONS = ('💬', '✅', '👤', '👥', '📢', '🤖', '⭐', '📁', '💼', '🏠', '❤', '🎮', '🎵', '🎨', '✈', '⚽',
                '🎓', '💰', '📈', '💡', '👑', '🌹', '🎭', '🍸', '🐱', '📕', '👌', '🔔')

# Telegram's limits: a title of 1-12 characters, up to 100 chosen chats on each side.
TITLE_LIMIT = 12
PEER_LIMIT = 100
# The folder Telegram shows first and that cannot be moved or deleted without Premium: «All chats».
ALL_CHATS = 0
TIMEOUT = 30
# 4.3: how many of a shared folder's chats you are not in are looked up at once.
UNJOINED_LIMIT = 50
# Seconds a burst of Telegram's chat list updates is waited out before the folders are read again.
FOLDER_SYNC_DELAY = 1.0


def title_with_emoji(title, emojis):
    """A folder name as Telegram keeps it: the text with its custom emoji where their alt text is, in order."""
    entities, position = [], 0
    for item in emojis or ():
        ident, alt = int(item[0]), str(item[1])
        at = title.find(alt, position) if alt else -1
        if at < 0:
            raise ValueError('Custom emoji changed. Insert it again.')
        offset = len(title[:at].encode('utf-16-le')) // 2
        entities.append(types.MessageEntityCustomEmoji(offset, len(alt.encode('utf-16-le')) // 2, ident))
        position = at + len(alt)
    return types.TextWithEntities(title, entities)


def _peers(values):
    """A list of chat ids from the app, at most PEER_LIMIT, each once, in order."""
    seen = []
    for value in values or ():
        ident = int(value)
        if ident not in seen:
            seen.append(ident)
    if len(seen) > PEER_LIMIT:
        raise ValueError('Too many chats')
    return seen


class FolderEditor:
    """Mixed into Core: the api_* calls of the folder editor."""

    def _folder_backend(self, account):
        self.check_active_account(account)
        backend = self.backend
        if backend is None or not hasattr(backend, 'save_folder'):
            raise ValueError('Not connected')
        return self.account, backend

    def _folder_peer(self, ident):
        """A chosen chat as the editor lists it: its name, kind and photo, from the chat list when it is there."""
        chat = next((item for item in self.chats if item.id == ident), None)
        if chat is None:
            return {'id': ident, 'name': str(ident), 'kind': 'user', 'photo': None}
        photo = self.photo_id(chat.id)
        return {'id': ident, 'name': self.text(chat.name), 'kind': chat.kind,
                'photo': str(photo) if photo is not None else None}

    async def api_folder_details(self, folder=None, account=None):
        """One folder as the editor shows it: name (and its emoji), icon, colour, chat types, chosen and excluded
        chats; ``folder`` None: a new, empty one. Also the icons Telegram offers."""
        owner, backend = self._folder_backend(account)
        record = None
        if folder is not None:
            records = await asyncio.wait_for(backend.folders(), TIMEOUT)
            self.check_backend_context(owner, backend)
            self.folder_records = records
            record = next((item for item in records if item.id == int(folder)), None)
            if record is None:
                raise ValueError('Folder no longer exists. Refresh and try again.')
        raw = getattr(record, 'title', '') if record is not None else ''
        title = str(getattr(raw, 'text', raw) or '')
        pinned = [utils.get_peer_id(p) for p in getattr(record, 'pinned_peers', ())]
        included = pinned + [utils.get_peer_id(p) for p in getattr(record, 'include_peers', ())
                             if utils.get_peer_id(p) not in pinned]
        excluded = [utils.get_peer_id(p) for p in getattr(record, 'exclude_peers', ())]
        return {
            'id': getattr(record, 'id', None),
            'title': self.text(title),
            'emojis': self.custom_title_emoji(title, getattr(raw, 'entities', None)),
            'still': bool(getattr(record, 'title_noanimate', False)) if record is not None else False,
            'icon': getattr(record, 'emoticon', None) or '',
            'color': getattr(record, 'color', None),
            'shared': isinstance(record, types.DialogFilterChatlist),
            'rules': {name: bool(getattr(record, name, False)) for name in RULES},
            'include': [self._folder_peer(ident) for ident in included],
            'exclude': [self._folder_peer(ident) for ident in excluded],
            'icons': list(FOLDER_ICONS),
            'title_limit': TITLE_LIMIT,
            'peer_limit': PEER_LIMIT,
        }

    def custom_title_emoji(self, title, entities):
        from .core import custom_emoji_spans
        return custom_emoji_spans(title, entities)

    async def api_save_folder(self, title, include=(), exclude=(), rules=None, icon='', color=None, folder=None,
                              emojis=(), still=False, account=None):
        """Create (``folder`` None) or change a folder in Telegram; the folders as ``folders`` returns them, and
        the saved folder's id. ``emojis``: the custom emoji of the name, [[document id, alt]] in order; ``still``:
        Telegram's «Disable animations» of those emoji."""
        owner, backend = self._folder_backend(account)
        title = str(title).strip()
        if not title or len(title.encode('utf-16-le')) // 2 > TITLE_LIMIT:
            raise ValueError('The folder name must have 1 to 12 characters.')
        named = title_with_emoji(title, emojis)
        rules = dict(rules or {})
        if set(rules) - set(RULES):
            raise ValueError('Unsupported folder option')
        icon = str(icon or '')
        if icon and icon not in FOLDER_ICONS:
            raise ValueError('Unsupported folder icon')
        if color is not None and int(color) not in range(-1, 7):
            raise ValueError('Invalid folder color')
        existing = None
        if folder is not None:
            records = await asyncio.wait_for(backend.folders(), TIMEOUT)
            self.check_backend_context(owner, backend)
            existing = next((item for item in records if item.id == int(folder)), None)
            if existing is None:
                raise ValueError('Folder no longer exists. Refresh and try again.')
        shared = isinstance(existing, types.DialogFilterChatlist)
        options = {} if shared else {name: bool(rules.get(name, False)) for name in RULES}
        options['emoticon'] = icon or None
        options['color'] = None if color is None else int(color)
        options['title_noanimate'] = bool(still) and bool(named.entities)
        saved = await asyncio.wait_for(
            backend.save_folder(named, _peers(include), existing, options, None if shared else _peers(exclude)),
            TIMEOUT)
        self.check_backend_context(owner, backend)
        return {'id': saved.id, 'folders': await self.api_folders(True, owner)}

    async def api_delete_folder(self, folder, leave=(), account=None):
        """Delete a folder in Telegram (its chats stay); a shared folder is left, and with it the chats in
        ``leave`` (Telegram's «Leave chats» of a chat folder link). The folders left."""
        owner, backend = self._folder_backend(account)
        record = await self._folder_record(owner, backend, folder)
        if isinstance(record, types.DialogFilterChatlist):
            await asyncio.wait_for(backend.leave_folder(record, _peers(leave)), TIMEOUT)
        else:
            await asyncio.wait_for(backend.delete_folder(int(folder)), TIMEOUT)
        self.check_backend_context(owner, backend)
        return await self.api_folders(True, owner)

    async def _folder_record(self, owner, backend, folder):
        records = await asyncio.wait_for(backend.folders(), TIMEOUT)
        self.check_backend_context(owner, backend)
        self.folder_records = records
        record = next((item for item in records if item.id == int(folder)), None)
        if record is None:
            raise ValueError('Folder no longer exists. Refresh and try again.')
        return record

    def sync_folders_soon(self):
        """After Telegram reports a change to the chat list, read the folders again (once for a burst of
        updates) and, if they changed, send them to the app as a ``folders`` event: so a folder made, renamed,
        deleted or moved in another Telegram app shows here at once, in Telegram's order."""
        if getattr(self, '_folder_sync', None) is not None and not self._folder_sync.done():
            return
        self._folder_sync = self.loop.create_task(self._sync_folders())

    async def _sync_folders(self):
        await asyncio.sleep(FOLDER_SYNC_DELAY)
        owner, backend = self.account, self.backend
        if backend is None or not hasattr(backend, 'folders') or getattr(backend, 'demo', False):
            return
        try:
            records = await asyncio.wait_for(backend.folders(), TIMEOUT)
        except Exception:
            return
        if self.account != owner or self.backend is not backend:
            return
        signature = (repr(records), repr(getattr(backend, 'folder_order', None)),
                     bool(getattr(backend, 'folder_tags_enabled', False)))
        if signature == getattr(self, '_folder_signature', None):
            return
        self._folder_signature = signature
        self.folder_records = records
        self.emit('folders', await self.api_folders(False, owner))

    async def api_folder_overview(self, account=None):
        """The «Chat folders» screen: the folders in Telegram's order with where «All chats» goes, whether
        Telegram shows folder tags, and the recommended folders."""
        owner, backend = self._folder_backend(account)
        # One read of Telegram's folders (with their order and tags); the list is then built from it.
        self.folder_records = await asyncio.wait_for(backend.folders(), TIMEOUT)
        self.check_backend_context(owner, backend)
        folders = await self.api_folders(False, owner)
        order = [ident for ident in (getattr(backend, 'folder_order', None) or [ALL_CHATS]) if ident == ALL_CHATS
                 or any(item['id'] == ident for item in folders)]
        try:
            suggestions = await self.api_suggested_folders(owner)
        except Exception:
            suggestions = []
        return {'folders': folders, 'all_chats': order.index(ALL_CHATS) if ALL_CHATS in order else 0,
                'tags': bool(getattr(backend, 'folder_tags_enabled', False)), 'suggested': suggestions}

    async def api_set_folder_tags(self, enabled, account=None):
        """Telegram Premium's «Show folder tags» on all the account's devices."""
        owner, backend = self._folder_backend(account)
        await asyncio.wait_for(backend.toggle_folder_tags(bool(enabled)), TIMEOUT)
        self.check_backend_context(owner, backend)
        backend.folder_tags_enabled = bool(enabled)
        return bool(enabled)

    # -- shared folders («chat folder links», Telegram's chatlists) ------------------------------------

    def _named_peers(self, result, peers):
        """Peers of a chatlist answer as the app lists them, named from the answer's own chats and users."""
        people = {}
        for entity in list(getattr(result, 'chats', ()) or ()) + list(getattr(result, 'users', ()) or ()):
            try:
                people[utils.get_peer_id(entity)] = entity
            except Exception:
                continue
        rows = []
        for item in peers or ():
            ident = utils.get_peer_id(item)
            entity = people.get(ident)
            if entity is None:
                rows.append(self._folder_peer(ident))
                continue
            name = getattr(entity, 'title', None) or ' '.join(
                part for part in (getattr(entity, 'first_name', ''), getattr(entity, 'last_name', '')) if part)
            kind = ('channel' if getattr(entity, 'broadcast', False) else 'group') if hasattr(entity, 'title') else 'user'
            rows.append({'id': ident, 'name': self.text(name or str(ident)), 'kind': kind,
                         'photo': self._folder_peer(ident)['photo']})
        return rows

    async def api_folder_links(self, folder, account=None):
        """A folder's invite links (each with its name and chats) and the chats that can go in one: the
        folder's groups and channels."""
        owner, backend = self._folder_backend(account)
        record = await self._folder_record(owner, backend, folder)
        result = await asyncio.wait_for(backend.folder_invites(record), TIMEOUT)
        self.check_backend_context(owner, backend)
        links = [{'url': invite.url, 'title': self.text(getattr(invite, 'title', '') or ''),
                  'peers': [utils.get_peer_id(p) for p in getattr(invite, 'peers', ())],
                  'revoked': bool(getattr(invite, 'revoked', False))} for invite in getattr(result, 'invites', ())]
        chosen = list(getattr(record, 'pinned_peers', ())) + list(getattr(record, 'include_peers', ()))
        shareable = [peer for peer in chosen if not isinstance(peer, (types.InputPeerUser, types.InputPeerSelf))]
        return {'links': links, 'shareable': [self._folder_peer(utils.get_peer_id(p)) for p in shareable]}

    async def api_save_folder_link(self, folder, peers, title='', url=None, account=None):
        """Create a folder's invite link for ``peers``, or change the link ``url`` (its name and chats); Telegram
        turns the folder into a shared one with the first link. The folder's links."""
        owner, backend = self._folder_backend(account)
        record = await self._folder_record(owner, backend, folder)
        await asyncio.wait_for(backend.export_folder_invite(record, str(title or '')[:TITLE_LIMIT * 2],
                                                            _peers(peers), url), TIMEOUT)
        self.check_backend_context(owner, backend)
        return await self.api_folder_links(folder, owner)

    async def api_delete_folder_link(self, folder, url, account=None):
        """Delete a folder's invite link; the links left."""
        owner, backend = self._folder_backend(account)
        record = await self._folder_record(owner, backend, folder)
        await asyncio.wait_for(backend.revoke_folder_invite(record, str(url)), TIMEOUT)
        self.check_backend_context(owner, backend)
        return await self.api_folder_links(folder, owner)

    async def api_folder_link_preview(self, url, account=None):
        """What a t.me/addlist link adds: its folder's name and chats, or for a folder already added, the chats
        new to it (``folder`` its id)."""
        owner, backend = self._folder_backend(account)
        result = await asyncio.wait_for(backend.check_folder_invite(str(url)), TIMEOUT)
        self.check_backend_context(owner, backend)
        if isinstance(result, types.chatlists.ChatlistInviteAlready):
            return {'folder': result.filter_id, 'title': '', 'icon': '',
                    'peers': self._named_peers(result, result.missing_peers),
                    'joined': self._named_peers(result, result.already_peers)}
        raw = getattr(result, 'title', '')
        return {'folder': None, 'title': self.text(str(getattr(raw, 'text', raw) or '')),
                'icon': getattr(result, 'emoticon', None) or '',
                'peers': self._named_peers(result, getattr(result, 'peers', ())), 'joined': []}

    async def api_join_folder_link(self, url, peers, account=None):
        """Add a shared folder (or its new chats) from its link, joining the chats in ``peers``; the folders."""
        owner, backend = self._folder_backend(account)
        await asyncio.wait_for(backend.join_folder_invite(str(url), _peers(peers)), TIMEOUT)
        self.check_backend_context(owner, backend)
        return await self.api_folders(True, owner)

    async def api_folder_updates(self, folder, account=None):
        """Chats the owner of a shared folder added since you joined it (Telegram's «New chats» banner)."""
        owner, backend = self._folder_backend(account)
        record = await self._folder_record(owner, backend, folder)
        if not isinstance(record, types.DialogFilterChatlist):
            return []
        result = await asyncio.wait_for(backend.folder_updates(record), TIMEOUT)
        self.check_backend_context(owner, backend)
        return self._named_peers(result, getattr(result, 'missing_peers', ()))

    async def api_folder_unjoined(self, folder, account=None):
        """4.3: a shared folder's groups and channels you are not in, as Telegram shows them at the foot of the
        folder with «Join»: the folder's own chats missing from your list and those its owner added since."""
        owner, backend = self._folder_backend(account)
        record = await self._folder_record(owner, backend, folder)
        if not isinstance(record, types.DialogFilterChatlist):
            return []
        mine = {chat.id for chat in self.chats}
        rows, seen = [], set(mine)
        try:
            updates = await asyncio.wait_for(backend.folder_updates(record), TIMEOUT)
        except Exception:
            updates = None
        self.check_backend_context(owner, backend)
        if updates is not None:
            for row in self._named_peers(updates, getattr(updates, 'missing_peers', ())):
                if row['id'] not in seen and row['kind'] != 'user':
                    seen.add(row['id'])
                    rows.append(row)
        chosen = list(getattr(record, 'pinned_peers', ())) + list(getattr(record, 'include_peers', ()))
        missing = [peer for peer in chosen
                   if not isinstance(peer, (types.InputPeerUser, types.InputPeerSelf))
                   and utils.get_peer_id(peer) not in seen][:UNJOINED_LIMIT]
        for peer in missing:
            ident = utils.get_peer_id(peer)
            try:
                entity = await asyncio.wait_for(backend.client.get_entity(peer), TIMEOUT)
            except Exception:
                continue
            self.check_backend_context(owner, backend)
            # A chat you were banned from, or one that is gone, is left out.
            if isinstance(entity, (types.ChannelForbidden, types.ChatForbidden)):
                continue
            seen.add(ident)
            kind = 'channel' if getattr(entity, 'broadcast', False) else 'group'
            rows.append({'id': ident, 'name': self.text(getattr(entity, 'title', '') or str(ident)), 'kind': kind,
                         'photo': None, 'members': getattr(entity, 'participants_count', None)})
        return rows

    async def api_answer_folder_updates(self, folder, peers=(), account=None):
        """Join the shared folder's new chats in ``peers``; none: hide the banner. The folders."""
        owner, backend = self._folder_backend(account)
        record = await self._folder_record(owner, backend, folder)
        chosen = _peers(peers)
        if chosen:
            await asyncio.wait_for(backend.accept_folder_updates(record, chosen), TIMEOUT)
        else:
            await asyncio.wait_for(backend.hide_folder_updates(record), TIMEOUT)
        self.check_backend_context(owner, backend)
        return await self.api_folders(True, owner)

    async def api_folder_leave_suggestions(self, folder, account=None):
        """The chats Telegram suggests leaving with a shared folder (those you joined through it)."""
        owner, backend = self._folder_backend(account)
        record = await self._folder_record(owner, backend, folder)
        if not isinstance(record, types.DialogFilterChatlist):
            return []
        result = await asyncio.wait_for(backend.folder_leave_suggestions(record), TIMEOUT)
        self.check_backend_context(owner, backend)
        return [self._folder_peer(utils.get_peer_id(peer)) for peer in result or ()]

    async def api_folder_bulk(self, folder, action, account):
        """Apply one confirmed action to the visible membership, never to a different account or a new chat."""
        from tg_ascii.telegram_features import compile_folder, in_chat_list
        if not account or type(folder) is not int or folder <= 0 or action not in ('read', 'mute', 'unmute'):
            raise ValueError('Invalid folder action.')
        owner, backend = self._folder_backend(account)
        before = next((f for f in self.folder_records if f.id == folder), None)
        if before is None:
            raise ValueError('Folder no longer exists. Refresh and try again.')
        def members(record):
            compiled = compile_folder(record)
            return {chat.id: chat for chat in self.chats if in_chat_list(chat, record, compiled)}
        visible = members(before)
        record = await self._folder_record(owner, backend, folder)
        current = members(record)
        if current.keys() != visible.keys() or (action != 'read' and len(current) > 200):
            raise ValueError('Folder changed. Refresh and try again.')
        done = failed = 0
        for peer, chat in current.items():
            self.check_backend_context(owner, backend)
            try:
                if action == 'read':
                    marked = bool(chat.unread_mark)
                    if not (marked or chat.unread):
                        continue
                    if chat.unread:
                        # Keep a bounded read receipt when the user has already seen a preview.
                        last = (self.previews.get(peer) or {}).get('id')
                        if type(last) is not int or last <= 0:
                            latest = await asyncio.wait_for(backend.client.get_messages(peer, limit=1), TIMEOUT)
                            self.check_backend_context(owner, backend)
                            last = latest[0].id if latest else None
                        if type(last) is not int or last <= 0:
                            failed += 1
                            continue
                        await asyncio.wait_for(backend.mark_read(peer, last), TIMEOUT)
                        self.check_backend_context(owner, backend)
                        current_id = (self.previews.get(peer) or {}).get('id')
                        if current_id is None or (type(current_id) is int and current_id <= last):
                            chat.unread = 0
                    if marked:
                        await asyncio.wait_for(backend.set_chat_unread(peer, False), TIMEOUT)
                        self.check_backend_context(owner, backend)
                        chat.unread_mark = False
                else:
                    mute = action == 'mute'
                    if bool(chat.muted) == mute:
                        continue
                    result = await asyncio.wait_for(backend.mute_chat(peer, mute), TIMEOUT)
                    self.check_backend_context(owner, backend)
                    if result is False:
                        failed += 1
                        continue
                    chat.muted = mute
                done += 1
            except Exception as exc:
                self.check_backend_context(owner, backend)
                failed += 1
                if isinstance(exc, (OSError, asyncio.TimeoutError)) or hasattr(exc, 'seconds'):
                    break
        self.check_backend_context(owner, backend)
        if done or failed:
            self.emit('chats', self.visible_chat_rows())
            self.schedule_save()
        folders = await self.api_folders(False, owner)
        self.emit('folders', folders)
        return {'done': done, 'failed': failed, 'folders': folders}

    async def api_reorder_folders(self, order, account=None):
        """Zero explicitly positions All chats. Older clients omit it to preserve the server position."""
        owner, backend = self._folder_backend(account)
        await asyncio.wait_for(backend.folders(), TIMEOUT)
        self.check_backend_context(owner, backend)
        current = list(getattr(backend, 'folder_order', []) or [])
        if ALL_CHATS not in current:
            current.insert(0, ALL_CHATS)
        if not isinstance(order, (list, tuple)) or any(type(ident) is not int for ident in order):
            raise ValueError('Folder changed. Refresh and try again.')
        full = list(order)
        if ALL_CHATS not in full:
            full.insert(current.index(ALL_CHATS), ALL_CHATS)
        if sorted(full) != sorted(current):
            raise ValueError('Folder changed. Refresh and try again.')
        if full.index(ALL_CHATS) != current.index(ALL_CHATS) and full.index(ALL_CHATS) != 0:
            if not await asyncio.wait_for(backend.premium_enabled(), TIMEOUT):
                raise ValueError('Telegram Premium')
            self.check_backend_context(owner, backend)
        if full != current:
            await asyncio.wait_for(backend.reorder_folders(full), TIMEOUT)
            self.check_backend_context(owner, backend)
        result = await self.api_folders(True, owner)
        self.emit('folders', result)
        return result

    async def api_suggested_folders(self, account=None):
        """Telegram's recommended folders, each ready for ``save_folder`` (name, icon, chat types, chats)."""
        owner, backend = self._folder_backend(account)
        result = await asyncio.wait_for(backend.suggested_folders(), TIMEOUT)
        self.check_backend_context(owner, backend)
        suggestions = []
        for item in result or ():
            record = getattr(item, 'filter', None)
            if not isinstance(record, types.DialogFilter):
                continue
            raw = getattr(record, 'title', '')
            suggestions.append({
                'title': self.text(str(getattr(raw, 'text', raw) or '')),
                'description': self.text(str(getattr(item, 'description', '') or '')),
                'icon': getattr(record, 'emoticon', None) or '',
                'rules': {name: bool(getattr(record, name, False)) for name in RULES},
                'include': [utils.get_peer_id(p) for p in getattr(record, 'include_peers', ())],
                'exclude': [utils.get_peer_id(p) for p in getattr(record, 'exclude_peers', ())],
            })
        return suggestions
