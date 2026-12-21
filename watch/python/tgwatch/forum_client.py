"""The standalone watch uses the same forum permissions, pagination and read boundaries as the phone."""
from types import SimpleNamespace

from telethon import errors, events, functions, types, utils
from tg_ascii.community_management import CommunityManagement
from tg_ascii.forum_topics import ForumTopics, _allowed, _denied
from tg_ascii.peer_tools import PeerTools


class WatchForums(ForumTopics, PeerTools, CommunityManagement):
    def __init__(self, client):
        self.client = client
        self.names = {}
        # Keep only presence, never draft text, attachments or quoted content.
        self._draft_versions = {}
        self._drafts = set()

    @classmethod
    def for_client(cls, client):
        adapter = getattr(client, '_tgwatch_forums', None)
        if adapter is None:
            adapter = cls(client)
            client.add_event_handler(adapter.updated, events.Raw())
            client._tgwatch_forums = adapter
        return adapter

    async def updated(self, update):
        self.forum_update(update)
        if isinstance(update, types.UpdateDraftMessage) and update.top_msg_id and update.saved_peer_id is None:
            self.note_draft(utils.get_peer_id(update.peer), update.top_msg_id,
                            isinstance(update.draft, types.DraftMessage))

    def note_draft(self, peer, topic, present):
        key = peer, topic
        if key not in self._draft_versions and len(self._draft_versions) >= 1024:
            old = next(iter(self._draft_versions))
            del self._draft_versions[old]
            self._drafts.discard(old)
        self._draft_versions[key] = self._draft_versions.get(key, 0) + 1
        if present:
            self._drafts.add(key)
        else:
            self._drafts.discard(key)

    def topic_drafts(self, peer, topics, versions):
        # The shared adapter takes the version snapshot before the request.
        # An update delivered during that request has priority over the page.
        for item in topics:
            if not isinstance(item, types.ForumTopic) or utils.get_peer_id(item.peer) != peer:
                continue
            key = peer, item.id
            if (not item.short or item.draft is not None) and versions.get(key) == self._draft_versions.get(key):
                self.note_draft(peer, item.id, isinstance(item.draft, types.DraftMessage))

    async def forum_topics(self, peer, *args, **kwargs):
        page = await super().forum_topics(peer, *args, **kwargs)
        for row in page['topics']:
            row['has_draft'] = (peer, row['id']) in self._drafts
        return page

    def cache_name(self, peer, name):
        if name:
            self.names[peer] = name
            if len(self.names) > 1024:
                self.names.pop(next(iter(self.names)))

    async def resolve_missing_senders(self, rows):
        for peer in dict.fromkeys(row.sender_id for row in rows if row.sender_id):
            if peer not in self.names:
                try:
                    self.cache_name(peer, utils.get_display_name(await self.client.get_entity(peer)))
                except (ValueError, OSError, errors.RPCError):
                    pass

    @staticmethod
    def message(row):
        # The watch formats its own compact message once the shared core has
        # resolved this topic's outgoing read maximum and chronological order.
        return SimpleNamespace(id=row.id, outgoing=bool(row.out), raw=row)

    async def send_text(self, peer, topic, text):
        if not text.strip():
            raise ValueError('Empty message.')
        entity, reply = await self._forum_destination(peer, topic, None)
        if not _allowed(entity, 'send_plain'):
            raise _denied()
        await self.client(functions.messages.SendMessageRequest(entity, text, reply_to=reply))
        self._forum_changed(utils.get_peer_id(entity), topic)
