import asyncio
"""4.2 point 3: the folder editor (Ajustes › Carpetas), through the shared core's FolderFeatures, against a fake
Telegram that keeps the dialog filters it is sent."""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase
from unittest.mock import patch, AsyncMock, Mock

from telethon import functions, types, utils
from tg_ascii.folder_features import FolderFeatures
from tg_ascii_mobile import folder_editor
from tg_ascii_mobile.core import Core

# The fake account's folders and chats, named for what they stand for.
WORK_FOLDER, FAMILY_FOLDER, NEW_FOLDER, SHARED_FOLDER = 2, 3, 4, 5
ANA, BRUNO, NEWS_CHANNEL, CLUB_GROUP = 201, 202, -1001000000301, -1001000000302
LINK = 'https://t.me/addlist/abcDEF123'
EMOJI_DOCUMENT, EMOJI_ALT = 5368324170671202286, '🥶'
JOINED_LINK = 'https://t.me/addlist/yaEstoy9'
TAG_GREEN, NO_COLOUR = 3, -1
WORK_ICON, UNKNOWN_ICON = '💼', '🦄'
TOO_LONG_TITLE = 'Trabajo y estudios'  # 18 characters, over Telegram's 12


def peer(ident):
    if ident < 0:
        return types.InputPeerChannel(utils.resolve_id(ident)[0], 0)
    return types.InputPeerUser(ident, 0)


class FakeTelegram(FolderFeatures):
    """FolderFeatures over a client that answers the folder requests from its own list."""

    def __init__(self):
        self.filters = [
            types.DialogFilterDefault(),
            types.DialogFilter(WORK_FOLDER, types.TextWithEntities('Trabajo', []), pinned_peers=[peer(ANA)],
                               include_peers=[peer(BRUNO)], exclude_peers=[], groups=True, emoticon=WORK_ICON,
                               color=TAG_GREEN),
            types.DialogFilter(FAMILY_FOLDER, types.TextWithEntities('Familia', []), pinned_peers=[],
                               include_peers=[peer(ANA)], exclude_peers=[], contacts=True),
        ]
        self.tags, self.invites, self.joined, self.left = False, [], [], []
        self.client = AsyncMock(side_effect=self.answer)
        self.client.get_input_entity = AsyncMock(side_effect=lambda ident: peer(int(ident)))

    async def answer(self, request):
        if isinstance(request, functions.messages.GetDialogFiltersRequest):
            return SimpleNamespace(filters=list(self.filters), tags_enabled=self.tags)
        if isinstance(request, functions.messages.UpdateDialogFilterRequest):
            self.filters = [item for item in self.filters if getattr(item, 'id', 0) != request.id]
            if request.filter is not None:
                self.filters.append(request.filter)
            return True
        if isinstance(request, functions.messages.UpdateDialogFiltersOrderRequest):
            by_id = {getattr(item, 'id', 0): item for item in self.filters}
            self.filters = [by_id[ident] for ident in request.order]
            return True
        if isinstance(request, functions.messages.ToggleDialogFilterTagsRequest):
            self.tags = request.enabled
            return True
        if isinstance(request, functions.chatlists.ExportChatlistInviteRequest):
            folder = self.folder(request.chatlist.filter_id)
            shared = types.DialogFilterChatlist(folder.id, folder.title, folder.pinned_peers, folder.include_peers)
            self.filters = [shared if getattr(item, 'id', 0) == folder.id else item for item in self.filters]
            self.invites.append(types.ExportedChatlistInvite(request.title, LINK, request.peers))
            return True
        if isinstance(request, functions.chatlists.GetExportedInvitesRequest):
            return SimpleNamespace(invites=list(self.invites), chats=[], users=[])
        if isinstance(request, functions.chatlists.DeleteExportedInviteRequest):
            self.invites = [item for item in self.invites if not item.url.endswith(request.slug)]
            return True
        if isinstance(request, functions.chatlists.CheckChatlistInviteRequest):
            club = types.Channel(utils.resolve_id(CLUB_GROUP)[0], 'Club de lectura', None, None, megagroup=True)
            if JOINED_LINK.endswith(request.slug):
                return types.chatlists.ChatlistInviteAlready(SHARED_FOLDER, [peer(CLUB_GROUP)], [], [club], [])
            return types.chatlists.ChatlistInvite(types.TextWithEntities('Lectura', []), [peer(CLUB_GROUP)], [club], [],
                                                  emoticon='📕')
        if isinstance(request, functions.chatlists.JoinChatlistInviteRequest):
            self.joined = [utils.get_peer_id(p) for p in request.peers]
            return True
        if isinstance(request, functions.chatlists.LeaveChatlistRequest):
            self.left = [utils.get_peer_id(p) for p in request.peers]
            self.filters = [item for item in self.filters if getattr(item, 'id', 0) != request.chatlist.filter_id]
            return True
        if isinstance(request, functions.messages.GetSuggestedDialogFiltersRequest):
            suggested = types.DialogFilter(0, types.TextWithEntities('Canales', []), pinned_peers=[],
                                           include_peers=[], exclude_peers=[], broadcasts=True, emoticon='📢')
            return [types.DialogFilterSuggested(suggested, 'Todos tus canales')]
        raise AssertionError(request)

    def folder(self, ident):
        return next(item for item in self.filters if getattr(item, 'id', 0) == ident)


class FolderEditorTests(IsolatedAsyncioTestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.core = Core(Path(temp.name), 'iOS')
        self.core.loop.close()
        self.core.loop = Mock()
        self.telegram = FakeTelegram()
        self.core.accounts = SimpleNamespace(current='first', services={'first': SimpleNamespace(backend=self.telegram)})
        self.core.chats = [SimpleNamespace(id=ANA, name='Ana García', kind='user', entity=None)]
        self.core.api_folders = AsyncMock(return_value=['folders'])

    async def test_details_of_a_folder(self):
        details = await self.core.api_folder_details(WORK_FOLDER)
        self.assertEqual(details['title'], 'Trabajo')
        self.assertEqual(details['icon'], WORK_ICON)
        self.assertEqual(details['color'], TAG_GREEN)
        self.assertTrue(details['rules']['groups'])
        self.assertFalse(details['rules']['contacts'])
        # Pinned chats first, then the others; a chat outside the list keeps its id as its name.
        self.assertEqual([item['id'] for item in details['include']], [ANA, BRUNO])
        self.assertEqual(details['include'][0]['name'], 'Ana García')
        self.assertEqual(details['include'][1]['name'], str(BRUNO))
        self.assertEqual(details['icons'], list(folder_editor.FOLDER_ICONS))

    async def test_details_of_a_new_folder(self):
        details = await self.core.api_folder_details()
        self.assertIsNone(details['id'])
        self.assertEqual(details['include'], [])
        self.assertFalse(any(details['rules'].values()))

    async def test_create_a_folder(self):
        result = await self.core.api_save_folder('Noticias', include=[NEWS_CHANNEL], exclude=[],
                                                 rules={'broadcasts': True, 'exclude_muted': True}, icon='📢')
        self.assertEqual(result, {'id': NEW_FOLDER, 'folders': ['folders']})
        saved = self.telegram.folder(NEW_FOLDER)
        self.assertEqual(saved.title.text, 'Noticias')
        self.assertTrue(saved.broadcasts and saved.exclude_muted)
        self.assertFalse(saved.groups)
        self.assertEqual(saved.emoticon, '📢')
        self.assertEqual([utils.get_peer_id(p) for p in saved.include_peers], [NEWS_CHANNEL])

    async def test_rename_keeps_pins_and_moves_a_chat_out(self):
        await self.core.api_save_folder('Oficina', include=[ANA], exclude=[BRUNO], rules={'groups': True},
                                        icon=WORK_ICON, color=NO_COLOUR, folder=WORK_FOLDER)
        saved = self.telegram.folder(WORK_FOLDER)
        self.assertEqual(saved.title.text, 'Oficina')
        self.assertEqual([utils.get_peer_id(p) for p in saved.pinned_peers], [ANA])
        self.assertEqual(saved.include_peers, [])
        self.assertEqual([utils.get_peer_id(p) for p in saved.exclude_peers], [BRUNO])
        self.assertEqual(saved.color, NO_COLOUR)

    async def test_wrong_values_are_refused_before_telegram(self):
        with self.assertRaises(ValueError):
            await self.core.api_save_folder(TOO_LONG_TITLE, rules={'groups': True})
        with self.assertRaises(ValueError):
            await self.core.api_save_folder('Cosas', rules={'groups': True}, icon=UNKNOWN_ICON)
        with self.assertRaises(ValueError):
            await self.core.api_save_folder('Cosas', rules={'everything': True})
        with self.assertRaises(ValueError):
            await self.core.api_save_folder('Cosas', include=range(folder_editor.PEER_LIMIT + 1))
        # Neither chats nor chat types: Telegram's own rule, from the shared core.
        with self.assertRaises(ValueError):
            await self.core.api_save_folder('Vacía')
        self.assertEqual(len(self.telegram.filters), 3)

    async def test_delete_a_folder(self):
        await self.core.api_delete_folder(FAMILY_FOLDER)
        self.assertNotIn(FAMILY_FOLDER, [getattr(item, 'id', 0) for item in self.telegram.filters])

    async def test_reorder_keeps_all_chats_in_place(self):
        await self.core.api_reorder_folders([FAMILY_FOLDER, WORK_FOLDER])
        self.assertEqual([getattr(item, 'id', 0) for item in self.telegram.filters],
                         [folder_editor.ALL_CHATS, FAMILY_FOLDER, WORK_FOLDER])
        with self.assertRaises(ValueError):
            await self.core.api_reorder_folders([WORK_FOLDER])

    async def test_suggested_folders(self):
        suggestions = await self.core.api_suggested_folders()
        self.assertEqual(len(suggestions), 1)
        self.assertEqual(suggestions[0]['title'], 'Canales')
        self.assertEqual(suggestions[0]['description'], 'Todos tus canales')
        self.assertTrue(suggestions[0]['rules']['broadcasts'])

    async def test_another_account_is_refused(self):
        with self.assertRaises(ValueError):
            await self.core.api_folder_details(WORK_FOLDER, account='second')

    async def test_overview(self):
        self.telegram.tags = True
        self.core.api_folders = AsyncMock(return_value=[{'id': WORK_FOLDER}, {'id': FAMILY_FOLDER}])
        overview = await self.core.api_folder_overview()
        self.assertEqual(overview['all_chats'], 0)
        self.assertTrue(overview['tags'])
        self.assertEqual(overview['suggested'][0]['title'], 'Canales')
        await self.core.api_set_folder_tags(False)
        self.assertFalse(self.telegram.tags)

    async def test_a_link_shares_the_folder(self):
        self.telegram.folder(WORK_FOLDER).include_peers.append(peer(NEWS_CHANNEL))
        links = await self.core.api_folder_links(WORK_FOLDER)
        self.assertEqual(links['links'], [])
        # People are never shared, only the folder's groups and channels.
        self.assertEqual([item['id'] for item in links['shareable']], [NEWS_CHANNEL])
        links = await self.core.api_save_folder_link(WORK_FOLDER, [NEWS_CHANNEL], title='Noticias')
        self.assertEqual(links['links'][0]['url'], LINK)
        self.assertEqual(links['links'][0]['peers'], [NEWS_CHANNEL])
        self.assertIsInstance(self.telegram.folder(WORK_FOLDER), types.DialogFilterChatlist)
        links = await self.core.api_delete_folder_link(WORK_FOLDER, LINK)
        self.assertEqual(links['links'], [])

    async def test_join_a_folder_from_its_link(self):
        preview = await self.core.api_folder_link_preview(LINK)
        self.assertIsNone(preview['folder'])
        self.assertEqual((preview['title'], preview['icon']), ('Lectura', '📕'))
        self.assertEqual(preview['peers'][0], {'id': CLUB_GROUP, 'name': 'Club de lectura', 'kind': 'group',
                                               'photo': None})
        await self.core.api_join_folder_link(LINK, [CLUB_GROUP])
        self.assertEqual(self.telegram.joined, [CLUB_GROUP])
        already = await self.core.api_folder_link_preview(JOINED_LINK)
        self.assertEqual(already['folder'], SHARED_FOLDER)

    async def test_leaving_a_shared_folder_leaves_the_chosen_chats(self):
        self.telegram.filters.append(types.DialogFilterChatlist(SHARED_FOLDER, types.TextWithEntities('Lectura', []),
                                                                [], [peer(CLUB_GROUP)]))
        await self.core.api_delete_folder(SHARED_FOLDER, leave=[CLUB_GROUP])
        self.assertEqual(self.telegram.left, [CLUB_GROUP])
        self.assertNotIn(SHARED_FOLDER, [getattr(item, 'id', 0) for item in self.telegram.filters])

    async def test_custom_emoji_in_the_name(self):
        name = 'Sin leer ' + EMOJI_ALT
        await self.core.api_save_folder(name, include=[ANA], emojis=[[EMOJI_DOCUMENT, EMOJI_ALT]], still=True)
        saved = self.telegram.filters[-1]
        self.assertEqual(saved.title.text, name)
        # Telegram counts the name in UTF-16: the emoji starts after the 9 characters before it.
        self.assertEqual([(e.offset, e.length, e.document_id) for e in saved.title.entities],
                         [(len('Sin leer '), len(EMOJI_ALT.encode('utf-16-le')) // 2, EMOJI_DOCUMENT)])
        self.assertTrue(saved.title_noanimate)
        with self.assertRaises(ValueError):
            await self.core.api_save_folder('Sin leer', include=[ANA], emojis=[[EMOJI_DOCUMENT, EMOJI_ALT]])

    async def test_a_change_in_another_app_reaches_the_app(self):
        self.core.emit = Mock()
        self.core.loop = asyncio.get_running_loop()
        with patch.object(folder_editor, 'FOLDER_SYNC_DELAY', 0):
            self.core.sync_folders_soon()
            await self.core._folder_sync
            self.core.emit.assert_called_once_with('folders', ['folders'])
            # The same folders again: nothing is sent.
            self.core.sync_folders_soon()
            await self.core._folder_sync
            self.assertEqual(self.core.emit.call_count, 1)
            # Reordered in another Telegram app: sent again, in the new order.
            self.telegram.filters.reverse()
            self.core.sync_folders_soon()
            await self.core._folder_sync
            self.assertEqual(self.core.emit.call_count, 2)
