"""Only synthetic stories and call engines. Never opens media devices or a network."""
import asyncio
from datetime import datetime, timezone, timedelta
import tkinter as tk
from tkinter import ttk
from types import SimpleNamespace as NS
from unittest import TestCase, IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, Mock, patch

from telethon import functions as f, types as t

from tg_ascii import story_actions as actions
from tg_ascii.desktop_calls import CallWindow, DesktopCalls
from tg_ascii.desktop_stories import StoriesTab
from tg_ascii.desktop_story_shelf import StoryShelf, story_index
from tg_ascii.i18n import tr


def live():
    now = datetime.now(timezone.utc)
    return t.StoryItem(6, now, now + timedelta(hours=1),
                       t.MessageMediaVideoStream(t.InputGroupCall(112, 321)), caption='Example')


def fixture():
    manager = NS(snapshot={'state': 'idle'}, start=AsyncMock(return_value={'token': 17}), hangup=AsyncMock())
    item = live()
    client = AsyncMock(return_value=NS(stories=[item]))
    backend = NS(group_call_manager=manager, client=client)
    service = NS(backend=backend, services={'a': NS(backend=backend, client=client)}, labels={'a': 'Test'})
    app = NS(demo=False, ui_account='a', preferences={'advanced_features': {'calls': True, 'stories': True}},
             service=service, closing=False, worker=Mock(), show_error=Mock())
    return app, manager, item


class StoryWatch(IsolatedAsyncioTestCase):
    async def test_indices_hide_unsupported_streams_and_never_serialize_handles(self):
        item = live()
        batch = t.PeerStories(t.PeerUser(7), [item], 1)
        client = AsyncMock(return_value=t.stories.AllStories(1, 'state', [batch], [],
                                                               [t.User(7, first_name='Synthetic')], None))
        client.get_peer_id = AsyncMock(return_value=12)
        for index in (story_index, actions.list_stories):
            self.assertEqual(await index(client), [])
            listing = await index(client, live=True)
            self.assertEqual(listing[0]['stories'][0]['kind'], 'live')
            self.assertNotIn('access_hash', str(listing))
            self.assertNotIn('InputGroupCall', str(listing))
        item.media.call = t.InputGroupCallSlug('opaque')
        self.assertEqual(await story_index(client, live=True), [])
        self.assertEqual(await actions.list_stories(client, live=True), [])
        self.assertTrue(all(isinstance(call.args[0], f.stories.GetAllStoriesRequest)
                            for call in client.await_args_list))

    @patch('tg_ascii.calls.engine_available', return_value=True)
    async def test_one_explicit_join_refetches_only_the_story_silently(self, available):
        app, manager, item = fixture()
        DesktopCalls.start_group_call(app, peer=7, live_story_id=6, view_only=True)
        await app.worker.submit.call_args.args[0]
        client = app.service.backend.client
        self.assertEqual(client.await_count, 1)
        request = client.await_args.args[0]
        self.assertIsInstance(request, f.stories.GetStoriesByIDRequest)
        self.assertEqual(request.id, [6])
        manager.start.assert_awaited_once_with(7, video=False, view_only=True, live_call=item.media.call)

    @patch('tg_ascii.calls.engine_available', return_value=True)
    async def test_switch_ends_only_live_and_invalidates_previous_start_requests(self, available):
        from tg_ascii.desktop_story_session import suspend_live
        app, manager, _ = fixture()
        DesktopCalls.start_group_call(app, peer=7, live_story_id=6, view_only=True)
        request = app.worker.submit.call_args.args[0]
        suspend_live(app)
        await request
        manager.start.assert_not_awaited()
        manager.snapshot = {'state': 'active', 'token': 17}
        manager.live_peer = 7
        manager.view_only = True
        suspend_live(app)
        cleanup = app.worker.submit.call_args.args[0]
        manager.snapshot['token'] = 19
        await cleanup
        manager.hangup.assert_not_awaited()
        suspend_live(app, all_accounts=True)
        await app.worker.submit.call_args.args[0]
        manager.hangup.assert_awaited_once_with(token=19)
        app.worker.submit.reset_mock()
        manager.live_peer = None
        suspend_live(app, all_accounts=True)
        app.worker.submit.assert_not_called()

    @patch('tg_ascii.calls.engine_available', return_value=True)
    async def test_expired_story_never_falls_back_to_profile_group_call(self, available):
        app, manager, item = fixture()
        item.media = t.MessageMediaPhoto()
        DesktopCalls.start_group_call(app, peer=7, live_story_id=6, view_only=True)
        with self.assertRaises(ValueError):
            await app.worker.submit.call_args.args[0]
        manager.start.assert_not_awaited()

    @patch('tg_ascii.calls.engine_available', return_value=True)
    async def test_no_capture_overrides_or_invites_even_from_accidental_combination(self, available):
        app, manager, _ = fixture()
        for invalid in [dict(view_only=False), dict(video=True), dict(invite=(4,)), dict(create=True),
                        dict(link_call=t.InputGroupCall(9, 0)), dict(conference=True),
                        dict(peer=True), dict(live_story_id=0), dict(live_story_id='7')]:
            options = dict(peer=7, live_story_id=6, view_only=True)
            DesktopCalls.start_group_call(app, **{**options, **invalid})
        available.return_value = False
        DesktopCalls.start_group_call(app, peer=7, live_story_id=6, view_only=True)
        app.worker.submit.assert_not_called()
        manager.start.assert_not_awaited()

    @patch('tg_ascii.calls.engine_available', return_value=True)
    async def test_account_revalidated_before_and_after_join_and_no_parallel_calls(self, available):
        app, manager, item = fixture()
        backend = app.service.backend
        backend.call_manager = NS(snapshot={'state': 'active'})
        def begin():
            DesktopCalls.start_group_call(app, peer=7, live_story_id=6, view_only=True)
            return app.worker.submit.call_args.args[0]
        with self.assertRaises(ValueError):
            await begin()
        backend.client.assert_not_awaited()
        backend.call_manager = None
        def switch(*args):
            app.ui_account = 'other'
            return NS(stories=[item])
        backend.client.side_effect = switch
        await begin()
        manager.start.assert_not_awaited()
        app.ui_account = 'a'
        backend.client.side_effect = None
        def lock(*args, **kwargs):
            app._app_locked = True
            return {'token': 121}
        manager.start.side_effect = lock
        await begin()
        manager.hangup.assert_awaited_once_with(token=121)


class StoryInteractions(TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(str(exc))
        self.root.withdraw()
        self.addCleanup(self.root.destroy)
        self.app, self.manager, self.item = fixture()
        self.app.new_story, self.app.status, self.app.start_group_call = Mock(), Mock(), Mock()
        self.tab = StoriesTab(self.app, ttk.Frame(self.root))
        self.group = dict(peer=7, name='Synthetic', kind='user', username='', own=False, hidden=False,
                          stories=[actions.story_row(self.item, False)], read_max=0, unread=True)

    @patch('tg_ascii.calls.engine_available', return_value=True)
    def test_selecting_and_expanding_never_join_only_the_explicit_button(self, available):
        tab = self.tab
        tab.show([self.group])
        self.assertIn(tr('Live'), tab.tree.item('g7', 'text'))
        self.assertIn(tr('Live'), tab.tree.item('s7:6', 'text'))
        tab.tree.selection_set('g7')
        with patch.object(tab.tree, 'identify_row', return_value='g7'):
            tab.double_click(NS(y=0))
        tab.tree.selection_set('s7:6')
        tab.update_actions()
        self.app.start_group_call.assert_not_called()
        self.assertEqual(tab.buttons['view'].cget('text'), tr('Join call'))
        tab.buttons['view'].invoke()
        self.app.start_group_call.assert_called_once_with(peer=7, live_story_id=6, view_only=True)
        self.app.ui_account = 'other'
        tab.buttons['view'].invoke()
        self.assertEqual(self.app.start_group_call.call_count, 1)
        available.return_value = False
        self.assertFalse(tab.update_actions()['view'])
        tab.show([self.group])
        self.assertFalse(tab.tree.exists('g7'))

    @patch('tg_ascii.calls.engine_available', return_value=True)
    def test_avatar_or_unknown_story_requires_confirmation_and_preserves_account(self, available):
        self.app.call = lambda request, done, status: done(asyncio.run(request))
        self.app.media_dialog = Mock()
        with patch('tg_ascii.desktop_stories.messagebox.askyesno', return_value=False) as prompt:
            self.tab.view_item(self.group, {'id': 6})
            prompt.assert_called_once()
            self.app.media_dialog.assert_not_called()
            self.app.start_group_call.assert_not_called()
            def switch(*args, **kwargs):
                self.app.ui_account = 'other'
                return True
            prompt.side_effect = switch
            self.tab.view_item(self.group, self.group['stories'][0])
            self.app.start_group_call.assert_not_called()

    def test_live_badge_targets_broadcast_even_when_an_older_photo_is_unread(self):
        self.app.busy = False
        self.app.stories_tab = self.tab
        row = self.group['stories'][0]
        self.group['stories'].insert(0, dict(id=1, kind='photo'))
        shelf = NS(groups={7: self.group}, valid=lambda: True, app=self.app)
        with patch.object(self.tab, 'view_item') as view:
            StoryShelf.open(shelf, 7)
            view.assert_called_once()
            self.assertIs(view.call_args.args[1], row)
            self.assertNotIn('explicit', view.call_args.kwargs)

    def test_watch_window_has_no_publish_controls_or_capture(self):
        view = CallWindow.__new__(CallWindow)
        view.owner, view.account = self.app, 'a'
        view.window, view.status, view.picture = Mock(), Mock(), Mock()
        view.controls, view.fingerprint, view.heading = Mock(), Mock(), Mock()
        view.manager = NS(live_peer=7, can_manage=False, set_camera=Mock())
        view.buttons = {key: Mock() for key in ('mute', 'camera', 'screen', 'hangup', 'devices', 'invite', 'end_all')}
        view.snapshot, view.pending, view.timer = {}, False, 'timer'
        view.update({'state': 'active', 'peer': -987654, 'view_only': True, 'token': 'viewer'})
        for key in ('mute', 'camera', 'screen', 'devices', 'invite', 'end_all'):
            self.assertTrue(view.buttons[key].flow_hidden)
        self.assertFalse(view.buttons['hangup'].flow_hidden)
        self.assertNotIn('-987654', view.heading.configure.call_args.kwargs['text'])
        view.alive = lambda: True
        view.perform('set_camera', True)
        view.share_screen()
        view.manager.set_camera.assert_not_called()
        self.app.worker.submit.assert_not_called()
