"""Mobile saved sessions and deferred work with synthetic, account-bound data."""
import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, Mock

from tg_ascii import offline_store
from tg_ascii.backend import Chat, Message
from tg_ascii_mobile.core import Core


class StartTests(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        core = self.core = Core(Path(self.enterContext(TemporaryDirectory())), 'iOS')
        core.loop.close()
        core.loop = asyncio.get_running_loop()
        core.prefs = SimpleNamespace(values={'offline_copy': True})
        core.appearance = Mock(return_value={})
        core.settings_snapshot = Mock(return_value={})
        core.siri_vocabulary.sync = Mock()
        core.make_accounts()
        core.accounts.identities['account'] = 123
        core.accounts.credentials = (12345, 'a' * 32)
        self.service = core.accounts.service('account')
        offline_store.write(core.root, 'account', [Chat(1, 'Local')], [], {1: [Message(1, 'Ana', 'Hola', '10:00')]})
        core.load_snapshot()
        self.entered, self.release = asyncio.Event(), asyncio.Event()

        async def hold():
            self.entered.set()
            await self.release.wait()

        self.client = Mock(session=SimpleNamespace(auth_key=SimpleNamespace(key=b'x' * 256)),
                           connect=AsyncMock(side_effect=hold), disconnect=AsyncMock(),
                           is_user_authorized=AsyncMock(return_value=False))
        self.service.client_factory = lambda *a, **k: self.client
        self.addAsyncCleanup(self.service.close)

    async def start_loading(self):
        task = asyncio.create_task(self.core.connect())
        await asyncio.wait_for(self.entered.wait(), 2)
        return task

    async def test_saved_list_is_read_only_until_authorization_and_rejected_session_returns_to_login(self):
        core = self.core
        queue = asyncio.Queue()
        core.subscribers.add(queue)
        task = await self.start_loading()
        self.assertEqual(core.stage, 'loading')
        self.assertTrue(core.state_snapshot()['cached_chats'])
        self.assertTrue(any('"cached_chats": true' in queue.get_nowait() for _ in range(queue.qsize())))
        self.assertNotIn('cached_chats', core.state_snapshot(window_account='different'))
        self.assertEqual([r['id'] for r in await core.call('chats', {})], [1])
        self.assertIsNone(core.backend)
        core.locked = True
        self.assertNotIn('cached_chats', core.state_snapshot())
        with self.assertRaises(PermissionError):
            await core.call('chats', {})
        core.locked = False
        self.release.set()
        await task
        self.assertEqual(core.stage, 'phone')
        self.assertNotIn('cached_chats', core.state_snapshot())
        self.assertIsNone(self.service.on_saved_session)

    async def test_unknown_identity_disabled_cache_wrong_owner_and_no_key(self):
        core = self.core
        task = await self.start_loading()
        core.accounts.identities.clear()
        self.assertNotIn('cached_chats', core.state_snapshot())
        core.accounts.identities['account'] = 123
        core.prefs.values['offline_copy'] = False
        self.assertNotIn('cached_chats', core.state_snapshot())
        core.prefs.values['offline_copy'] = True
        core._snapshot_owner = 'other'
        self.assertNotIn('cached_chats', core.state_snapshot())
        self.release.set()
        await task
        self.release.clear()
        self.entered.clear()
        self.client.session.auth_key = None
        core.load_snapshot()
        task = await self.start_loading()
        self.assertNotIn('cached_chats', core.state_snapshot())
        self.release.set()
        await task

    async def test_hidden_burst_waits_for_visible_unlocked_account(self):
        core = self.core
        core.stage = 'ready'
        core.refresh_chats = AsyncMock()
        core.sync_folders_soon = Mock()
        core.keep_connected = core.publish_wear_appearance = core.sync_incoming_call_notification = Mock()
        await core.api_app_hidden()
        for _ in range(10):
            core.on_change('account', 'dialogs', None)
            await asyncio.sleep(0)
        core.refresh_chats.assert_not_awaited()
        core.sync_folders_soon.assert_not_called()
        core.locked = True
        await core.api_app_visible()
        await asyncio.sleep(0)
        core.refresh_chats.assert_not_awaited()
        core.unlocked()
        await core.api_app_visible()
        await asyncio.sleep(0)
        core.refresh_chats.assert_awaited_once()
        core.sync_folders_soon.assert_called_once()

    async def test_background_stops_speculative_reads_and_drops_stale_list_invalidations(self):
        core = self.core
        core.stage = 'ready'
        core.refresh_chats = AsyncMock()
        core.sync_folders_soon = Mock()
        core.keep_connected = core.publish_wear_appearance = core.sync_incoming_call_notification = Mock()
        core.prefetch_news_soon(core.account)
        prefetch = core._news_prefetch
        await core.api_app_hidden()
        core.on_change('account', 'dialogs', None)
        self.service.backend = object()
        await core.api_app_visible()
        await asyncio.sleep(0)
        self.service.backend = None
        self.assertTrue(prefetch.cancelled())
        core.refresh_chats.assert_not_awaited()
        core.sync_folders_soon.assert_not_called()

    async def test_startup_cleans_private_media_without_following_symlinks(self):
        core = self.core
        folder = core.media_folder()
        folder.mkdir(parents=True)
        other = core.root / 'other'
        other.mkdir()
        (folder.parent / 'link').symlink_to(other)
        for directory in (folder, other):
            (directory / '-2000000000001-4.jpg').touch()
            (directory / '-1000000000001-4.jpg').touch()
        core.purge_secret_previews()
        self.assertEqual([p.name for p in folder.iterdir()], ['-1000000000001-4.jpg'])
        self.assertEqual(len(list(other.iterdir())), 2)

    async def resume_online(self, *, probes=(), updates_error=None, recent=False):
        from tg_ascii.recovery import Recovery
        core, service = self.core, self.service
        core.stage, core.connection = 'ready', 'online'
        core.server = SimpleNamespace(ensure=AsyncMock(return_value=1234))
        core.emit, core.outbox, core.refresh_chats = Mock(), Mock(), AsyncMock()
        client = service.client = AsyncMock(is_connected=Mock(return_value=True), _updates_error=updates_error)
        client.side_effect = probes or None
        recovery = service.recovery = Recovery(service)
        if recent:
            recovery.last_check = core.loop.time()
        await core.resume()
        await asyncio.gather(*core._resume_tasks.values())
        return client

    async def test_return_preserves_live_transport_and_receives_updates(self):
        client = await self.resume_online()
        client.assert_awaited_once()
        client.disconnect.assert_not_awaited()
        client.connect.assert_not_awaited()
        client.catch_up.assert_awaited_once()
        self.core.outbox.kick.assert_called_once()
        self.core.refresh_chats.assert_awaited_once()

    async def test_brief_return_reuses_recent_probe(self):
        client = await self.resume_online(recent=True)
        client.assert_not_awaited()
        client.disconnect.assert_not_awaited()
        client.catch_up.assert_awaited_once()

    async def test_broken_socket_is_repaired_once(self):
        client = await self.resume_online(probes=[ConnectionError(), True])
        self.assertEqual(client.await_count, 2)
        client.disconnect.assert_awaited_once()
        client.connect.assert_awaited_once()
        client.catch_up.assert_awaited_once()
        self.core.outbox.kick.assert_called_once()

    async def test_invalid_key_does_not_reuse_recent_probe(self):
        from telethon.errors import AuthKeyUnregisteredError
        client = await self.resume_online(recent=True, updates_error=AuthKeyUnregisteredError(None))
        self.assertTrue(self.service.recovery.auth_required)
        client.catch_up.assert_not_awaited()
        self.core.outbox.kick.assert_not_called()

    async def test_unverified_open_never_reads_or_clears_notifications(self):
        core = self.core
        core.chats[0].unread = 5
        core.clear_notifications = Mock()
        task = await self.start_loading()
        for method, params in [('open', {'peer': 1}), ('open', {'peer': 1, 'read': False}), ('archived', {}),
                               ('read', {'peer': 1}), ('send', {'peer': 1, 'text': 'pending'})]:
            with self.assertRaises(PermissionError):
                await core.call(method, params)
        self.assertIsNone(core.open_peer)
        self.assertEqual(core.chats[0].unread, 5)
        core.clear_notifications.assert_not_called()
        for identity in (None, 456):
            core.accounts.identities['account'] = identity
            self.assertNotIn('cached_chats', core.state_snapshot())
            self.assertEqual(await core.call('chats', {}), [])
        self.release.set()
        await task
        self.assertEqual(await core.call('chats', {}), [])

    async def test_late_rejection_does_not_change_the_active_account(self):
        core = self.core
        task = await self.start_loading()
        core.accounts.current = key = 'b' * 32
        core.accounts.identities[key] = 456
        offline_store.write(core.root, key, [Chat(1, 'Other')], [], {})
        core.load_snapshot()
        core.set_stage('ready')
        self.release.set()
        await task
        self.assertEqual((core.account, core.stage, core.chats[0].name), (key, 'ready', 'Other'))

    async def test_reauthentication_with_another_identity_does_not_publish_cached_chats(self):
        core = self.core
        task = await self.start_loading()
        self.release.set()
        await task
        self.client.get_me = AsyncMock(return_value=SimpleNamespace(id=456, first_name='New', last_name='User'))
        self.service.verify_code = AsyncMock(return_value='ready')
        core.accounts._remember_photo = Mock()
        core.emit = Mock()
        for method in ('cache_account_portrait', '_sync_background', 'refresh_account_themes',
                       'enable_call_manager', 'refresh_chats'):
            setattr(core, method, AsyncMock())
        for method in ('schedule_draft_sync', 'apply_notification_permission', 'keep_connected',
                       'publish_wear_appearance', 'load_drafts'):
            setattr(core, method, Mock())
        core.outbox = SimpleNamespace(kick=Mock(), items=[], pending=Mock(return_value=[]))
        await core.api_login_code('fake')
        self.assertEqual(core.stage, 'ready')
        self.assertEqual([event.args[1] for event in core.emit.call_args_list if event.args[0] == 'chats'], [[]])
        core.load_snapshot()
        self.assertEqual((core.chats, core.histories), ([], {}))

    async def test_duplicate_account_reports_the_error_after_register_removes_service(self):
        self.core.accounts.identities['b' * 32] = 123
        self.service.ready = lambda: 'ready'
        self.client.is_user_authorized.return_value = True
        self.client.get_me = AsyncMock(return_value=SimpleNamespace(id=123, first_name='A', last_name='B'))
        task = await self.start_loading()
        self.release.set()
        await task
        self.assertNotIn('account', self.core.accounts.services)
        self.assertEqual(self.core.stage, 'error')
        self.assertTrue(self.core.error)

    async def test_restart_after_identity_changed_but_before_login_completed(self):
        core = self.core
        core.previews = {1: {'text': 'Private'}}
        await core.save_snapshot()
        core.accounts.identities['account'] = 456
        await core.save_snapshot()  # A shutdown during register must not relabel old data.
        core.load_snapshot()
        self.assertEqual((core.chats, core.histories, core.previews), ([], {}, {}))
        core.chats = [Chat(1, 'Other')]
        await core.save_snapshot()
        core.load_snapshot()
        self.assertEqual([chat.name for chat in core.chats], ['Other'])
        self.assertEqual(core.previews, {})
        offline_store.purge(core.root, 'account')
        self.assertFalse(offline_store.path(core.root, 'account').with_suffix('.owner').exists())
