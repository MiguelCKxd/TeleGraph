"""4.3 point 18: a shared folder (a chat folder link) also lists the groups and channels you are not in, with
«Join», as Telegram does: the core's answer, the preview's and both apps' lists."""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase, TestCase
from unittest.mock import AsyncMock, Mock

from telethon import functions, types, utils
from tg_ascii_mobile.core import Core

from tests.test_folder_editor import (ANA, BRUNO, CLUB_GROUP, NEWS_CHANNEL, SHARED_FOLDER, WORK_FOLDER, FakeTelegram,
                                      peer)

ROOT = Path(__file__).resolve().parents[1]
NEW_CHANNEL = -1001000000303      # added to the folder by its owner after you joined it
GONE_GROUP = -1001000000304       # a group you were banned from
MEMBERS = 42


class SharedTelegram(FakeTelegram):
    """FakeTelegram with a shared folder of a joined channel, a group you are not in, one you were banned from
    and a person, and the owner's new channel waiting in the folder's updates."""

    def __init__(self):
        super().__init__()
        self.filters.append(types.DialogFilterChatlist(
            SHARED_FOLDER, types.TextWithEntities('Lectura', []), [peer(NEWS_CHANNEL)],
            [peer(CLUB_GROUP), peer(GONE_GROUP), peer(BRUNO)]))
        self._folder_update_period = 3600
        club = types.Channel(utils.resolve_id(CLUB_GROUP)[0], 'Club de lectura', None, None, megagroup=True,
                             participants_count=MEMBERS)
        gone = types.ChannelForbidden(utils.resolve_id(GONE_GROUP)[0], 0, 'Antiguo')
        entities = {CLUB_GROUP: club, GONE_GROUP: gone}
        self.client.get_entity = AsyncMock(side_effect=lambda item: entities[utils.get_peer_id(item)])
        self.updates = SimpleNamespace(missing_peers=[peer(NEW_CHANNEL)], users=[], chats=[
            types.Channel(utils.resolve_id(NEW_CHANNEL)[0], 'Novedades', None, None, broadcast=True)])

    async def answer(self, request):
        if isinstance(request, functions.chatlists.GetChatlistUpdatesRequest):
            return self.updates
        return await super().answer(request)


class FolderUnjoinedCore(IsolatedAsyncioTestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.core = Core(Path(temp.name), 'iOS')
        self.core.loop.close()
        self.core.loop = Mock()
        self.telegram = SharedTelegram()
        self.core.accounts = SimpleNamespace(current='first', services={'first': SimpleNamespace(backend=self.telegram)})
        self.core.chats = [SimpleNamespace(id=ANA, name='Ana García', kind='user', entity=None),
                           SimpleNamespace(id=NEWS_CHANNEL, name='Noticias', kind='channel', entity=None)]

    async def test_lists_the_chats_you_are_not_in(self):
        rows = await self.core.api_folder_unjoined(SHARED_FOLDER)
        # The owner's new channel first, then the folder's group; never a joined chat, a person or a lost group.
        self.assertEqual([row['id'] for row in rows], [NEW_CHANNEL, CLUB_GROUP])
        self.assertEqual(rows[0]['kind'], 'channel')
        self.assertEqual(rows[1], {'id': CLUB_GROUP, 'name': 'Club de lectura', 'kind': 'group', 'photo': None,
                                   'members': MEMBERS})

    async def test_a_folder_of_your_own_lists_nothing(self):
        self.assertEqual(await self.core.api_folder_unjoined(WORK_FOLDER), [])

    async def test_without_updates_the_folder_still_answers(self):
        self.telegram.client.side_effect = None

        async def failing(request):
            if isinstance(request, functions.chatlists.GetChatlistUpdatesRequest):
                raise ConnectionError('offline')
            return await SharedTelegram.answer(self.telegram, request)
        self.telegram.client.side_effect = failing
        rows = await self.core.api_folder_unjoined(SHARED_FOLDER)
        self.assertEqual([row['id'] for row in rows], [CLUB_GROUP])


class FolderUnjoinedApps(TestCase):
    def read(self, name):
        return (ROOT / name).read_text(encoding='utf-8')

    def test_iphone_lists_join_and_open(self):
        view = self.read('native/ios/App/TGFolderUnjoined.swift')
        self.assertIn('store.client.folderUnjoined(folder:', view)
        self.assertIn('store.client.bound(to: account).join(peer:', view)
        self.assertIn('await chats.refresh()', view)
        self.assertIn('Text(store.t("Chats you haven\'t joined"))', view)
        self.assertIn('ticket == request, matches(store, chats: chats)', view)
        for name in ('native/ios/App/TGModern.swift', 'native/ios/App/TGChatListView.swift'):
            source = self.read(name)
            self.assertIn('TGFolderUnjoined(store: store, chats: chats, model: unjoined', source)
            if name.endswith('TGModern.swift'):
                self.assertIn('TGFolderUnjoinedModel.Key(folder: chats.folder, revision: store.revision', source)
            else:
                self.assertIn('.task(id: archive ? nil : chats.folder)', source)
        self.assertIn("'TGFolderUnjoined.swift'", self.read('tools/configure_glass.py'))

    def test_android_lists_join_and_open(self):
        view = self.read('native/android/App/TGFolderUnjoined.kt')
        self.assertIn('store.client.api.folderUnjoined(folder = shared.id, account = account)', view)
        self.assertIn('store.client.api.join(peer = peer.id)', view)
        self.assertIn('store.chats.refresh()', view)
        self.assertIn('if (folder != shared.id || store.state.value.account != account) return', view)
        for name in ('native/android/App/TGModernChatList.kt', 'native/android/App/TGChatList.kt'):
            source = self.read(name)
            self.assertIn('val unjoined = rememberFolderUnjoined(store, chats, archive)', source)
            self.assertIn('tgFolderUnjoined(store, chats, unjoined', source)

    def test_the_header_is_translated(self):
        from tg_ascii_mobile import translations_mobile_43a as words
        self.assertEqual(set(words.UNJOINED), set(words.LABELS))
        self.assertEqual(words.UNJOINED['es'], 'Chats a los que no te has unido')
        for name in ('native/ios/App/TGStore.swift', 'native/android/App/TGStore.kt', 'src/tg_ascii_mobile/strings.py'):
            self.assertIn("Chats you haven't joined", self.read(name))
