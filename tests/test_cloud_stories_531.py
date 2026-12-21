"""Exercise the Telegram album API with synthetic stories and no sessions."""
import unittest
from datetime import datetime, timezone
from types import SimpleNamespace

from telethon import functions as f, types as t, utils
from tg_ascii.cloud_panel import panel


def action(row, kind):
    return next(x for x in row['actions'] if x['page'] == kind)


class API:
    _self_id = 101

    def __init__(self):
        now = datetime.now(timezone.utc)
        self.albums = [t.StoryAlbum(i, 'Album ' + str(i)) for i in [3, 5, 6]]
        self.stories = {i: t.StoryItem(i, now, now, t.MessageMediaPhoto(), caption='Story ' + str(i),
                                      noforwards=True) for i in range(1, 202)}
        self.order = [14, 12, 3]
        self.channel = t.Channel(88, 'Club', t.ChatPhotoEmpty(), now, admin_rights=t.ChatAdminRights(edit_stories=True))
        self.peer = utils.get_peer_id(self.channel)
        self.calls, self.writes = [], []
        self.users = []
        self.after = None

    async def get_input_entity(self, peer):
        if peer == self._self_id:
            return t.InputPeerSelf()
        return t.InputPeerChannel(88, 123) if peer == self.peer else t.InputPeerUser(peer, 123)

    async def get_entity(self, target):
        return self.channel if isinstance(target, t.InputPeerChannel) else t.User(target.user_id, first_name='Demo')

    async def __call__(self, request):
        self.calls.append(request)
        if self.after:
            self.after(request)
        if isinstance(request, f.stories.GetAlbumsRequest):
            return t.stories.Albums(0, self.albums)
        if isinstance(request, f.stories.GetStoriesArchiveRequest):
            ids = [i for i in reversed(self.stories) if not request.offset_id or i < request.offset_id]
            return t.stories.Stories(len(self.stories), [self.stories[i] for i in ids[:request.limit]], [], self.users)
        if isinstance(request, f.stories.GetStoriesByIDRequest):
            stories = [self.stories[i] for i in request.id if i in self.stories]
            return t.stories.Stories(len(request.id), stories, [], self.users)
        if isinstance(request, f.stories.GetAlbumStoriesRequest):
            ids = self.order[request.offset:request.offset+request.limit]
            return t.stories.Stories(len(self.order), [self.stories[i] for i in ids], [], self.users)
        if isinstance(request, (f.stories.CreateAlbumRequest, f.stories.UpdateAlbumRequest,
                                f.stories.DeleteAlbumRequest, f.stories.ReorderAlbumsRequest)):
            self.writes.append(request)
            return True
        raise AssertionError(type(request).__name__)


class Albums(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.api = API()
        self.backend = SimpleNamespace(client=self.api)

    async def open(self, page, peer=0, **options):
        return await panel(self.backend, page, peer=peer, **options)

    async def follow(self, act, extra=None, **options):
        return await self.open(act['page'], args={**act['args'], **(extra or {})}, **options)

    async def album(self, peer=0, **options):
        view = await self.open('albums', peer=peer, **options)
        return await self.follow(view['rows'][0]['action'], peer=peer, **options)

    async def test_list_never_requests_archive_and_other_profiles_are_read_only(self):
        for peer, editable in [(0, True), (101, True), (207, False), (self.api.peer, True)]:
            view = await self.open('albums', peer=peer)
            self.assertEqual(bool(view['buttons']), editable)
            self.assertEqual(bool(view['rows'][0]['actions']), editable)
            album = await self.follow(view['rows'][0]['action'], peer=peer)
            self.assertEqual(bool(album['buttons']), editable)
            self.assertEqual(bool(album['rows'][0]['actions']), editable)
        for page in ['archive', 'album_create', 'story_edit', 'album_save', 'album_delete']:
            with self.assertRaises(PermissionError):
                await self.open(page, peer=207)
        self.assertFalse(any(isinstance(r, f.stories.GetStoriesArchiveRequest) for r in self.api.calls))
        self.assertFalse(self.api.writes)

    async def test_viewer_gets_the_checked_story_and_restrictions(self):
        view = await self.album(peer=207)
        first = view['rows'][0]['action']
        result = await self.follow(first, peer=207, story_row=lambda item, own: dict(id=item.id, protected=item.noforwards))
        self.assertEqual(result['open'], dict(peer=207, story=14, own=False, story_info=dict(id=14, protected=True)))
        self.assertEqual(self.api.calls[-1].id, [14])
        with self.assertRaises(ValueError):
            await self.follow(first, peer=208)
        with self.assertRaises(ValueError):
            await self.follow(first, peer=207, restricted=lambda item, e, p: getattr(item, 'id', None) == 14)
        del self.api.stories[14]
        with self.assertRaises(ValueError):
            await self.follow(first, peer=207)

    async def test_private_archive_paginates_by_id_and_honours_permission_loss(self):
        view = await self.open('archive', peer=self.api.peer)
        self.assertEqual(len(view['rows']), 40)
        more = await self.follow(view['more'], peer=self.api.peer)
        self.assertEqual(self.api.calls[-1].offset_id, 162)
        self.assertEqual(more['rows'][0]['detail'], 'Story 161')
        self.api.channel.admin_rights.edit_stories = False
        with self.assertRaises(ValueError):
            await self.follow(more['rows'][0]['action'], peer=self.api.peer)
        with self.assertRaises(PermissionError):
            await self.open('archive', peer=self.api.peer)
        self.assertFalse((await self.open('albums', peer=self.api.peer))['buttons'])
        with self.assertRaises(PermissionError):
            await self.open('stories', args={'compact': True})

    async def test_stripped_and_filtered_items_cannot_open_another_story(self):
        self.api.stories[14] = t.StoryItemDeleted(14)
        self.api.stories[12].fwd_from = t.StoryFwdHeader(from_=t.PeerUser(543))
        view = await self.album(restricted=lambda item, e, p: p == 543)
        self.assertEqual([x['detail'] for x in view['rows']], ['Story 3'])
        opened = await self.follow(view['rows'][0]['action'])
        self.assertEqual(opened['open'], dict(peer=101, story=3, own=True))
        with self.assertRaises(ValueError):
            await self.follow(action(view['rows'][0], 'album_cover'))
        self.assertFalse(self.api.writes)

    async def test_create_retries_after_invalid_input_and_prevents_replay(self):
        view = await self.open('album_create')
        submit = view['submit']
        self.assertTrue(submit['confirm'])
        with self.assertRaises(ValueError):
            await self.follow(submit, {'title': 'A', 's3': True})
        with self.assertRaises(ValueError):
            await self.follow(submit, {'title': ' ', 's201': True})
        result = await self.follow(submit, {'title': ' A ', 's201': True, 's198': True, 's200': 'true', 's3': True})
        self.assertTrue(result['done'])
        write, = self.api.writes
        self.assertIsInstance(write, f.stories.CreateAlbumRequest)
        self.assertEqual((write.title, write.stories), ('A', [201, 198]))
        with self.assertRaises(ValueError):
            await self.follow(submit, {'title': 'A', 's201': True})
        self.assertEqual(len(self.api.writes), 1)

    async def test_forwarded_content_rechecked_against_entities_returned_with_stories(self):
        self.api.stories[14].from_id = t.PeerUser(77)
        self.api.stories[201].from_id = t.PeerUser(77)
        viewer = (await self.album())['rows'][0]['action']
        save = (await self.open('album_create'))['submit']
        self.api.users = [t.User(77, restricted=True)]

        def hidden(raw, entity, peer):
            return bool(getattr(entity, 'restricted', False))

        self.assertEqual(len((await self.album(restricted=hidden))['rows']), 2)
        picker = await self.open('album_create', restricted=hidden)
        self.assertNotIn('s201', [field['key'] for field in picker['fields']])
        with self.assertRaises(ValueError):
            await self.follow(viewer, restricted=hidden)
        with self.assertRaises(ValueError):
            await self.follow(save, {'s201': True, 'title': 'Name'}, restricted=hidden)
        self.assertFalse(self.api.writes)

    async def test_add_and_remove_do_not_delete_or_publish_a_story(self):
        self.api.order.append(201)
        view = await self.album()
        picker = await self.follow(view['buttons'][0])
        await self.follow(picker['submit'], {'s200': True, 's201': True})
        remove = action(view['rows'][0], 'story_remove')
        self.assertTrue(remove['danger'] and remove['confirm'])
        await self.follow(remove)
        add, drop = self.api.writes
        self.assertEqual(add.add_stories, [200])
        self.assertEqual(drop.delete_stories, [14])
        for request in self.api.writes:
            self.assertIsInstance(request, f.stories.UpdateAlbumRequest)
            self.assertEqual(request.album_id, 3)

    async def test_full_snapshot_required_for_cover_not_a_single_page(self):
        self.api.order = list(range(1, 202))
        view = await self.album()
        first = view['rows'][0]['action']
        while view.get('more'):
            view = await self.follow(view['more'])
        self.assertEqual((await self.follow(first))['open']['story'], 1)
        await self.follow(action(view['rows'][0], 'album_cover'))
        write, = self.api.writes
        self.assertEqual(write.order, [201, *range(1, 201)])
        self.assertEqual([x.offset for x in self.api.calls if isinstance(x, f.stories.GetAlbumStoriesRequest)
                          and x.limit == 100], [0, 100, 200])

    async def test_move_story_and_reorder_albums(self):
        view = await self.open('stories')
        album = await self.follow(view['rows'][0]['action'])
        await self.follow(action(album['rows'][1], 'album_move'))
        await self.follow(action(view['rows'][1], 'album_order'))
        story, album = self.api.writes
        self.assertEqual(story.order, [12, 14, 3])
        self.assertEqual(album.order, [5, 3, 6])

    async def test_stale_selection_and_changed_admin_permissions_fail_closed(self):
        view = await self.open('stories', peer=self.api.peer)
        album = await self.follow(view['rows'][0]['action'], peer=self.api.peer)
        self.api.order.reverse()
        with self.assertRaises(ValueError):
            await self.follow(action(album['rows'][2], 'album_cover'), peer=self.api.peer)
        self.api.albums.reverse()
        with self.assertRaises(ValueError):
            await self.follow(action(view['rows'][0], 'album_order'), peer=self.api.peer)
        self.api.channel.admin_rights.edit_stories = False
        with self.assertRaises(PermissionError):
            await self.follow(action(view['rows'][0], 'album_delete'), peer=self.api.peer)
        self.assertFalse(self.api.writes)

    async def test_rename_and_delete_album_leave_the_story_archive_intact(self):
        view = await self.open('albums')
        rename = await self.follow(action(view['rows'][0], 'album_rename'))
        self.assertEqual(rename['fields'][0]['value'], 'Album 3')
        self.assertTrue(rename['submit']['confirm'])
        await self.follow(rename['submit'], {'title': 'New album'})
        remove = action(view['rows'][1], 'album_delete')
        self.assertTrue(remove['danger'] and remove['confirm'])
        await self.follow(remove)
        rename, delete = self.api.writes
        self.assertEqual((rename.album_id, rename.title), (3, 'New album'))
        self.assertIsInstance(delete, f.stories.DeleteAlbumRequest)
        self.assertEqual(delete.album_id, 5)
        self.assertFalse(any(isinstance(r, f.stories.GetStoriesArchiveRequest) for r in self.api.calls))

    async def test_limits_and_account_validation_before_submission(self):
        async def config():
            return t.JsonObject([t.JsonObjectValue('stories_album_stories_limit', t.JsonNumber(1))])
        self.backend.app_config = config
        view = await self.open('album_create')
        with self.assertRaises(ValueError):
            await self.follow(view['submit'], {'title': 'A', 's201': True, 's200': True})
        changed = False

        def validate():
            if changed:
                raise PermissionError('account')

        def check(request):
            nonlocal changed
            changed = isinstance(request, f.stories.GetStoriesByIDRequest)
        self.api.after = check
        with self.assertRaises(PermissionError):
            await self.follow(view['submit'], {'title': 'B', 's201': True}, validate=validate)
        self.assertFalse(self.api.writes)
