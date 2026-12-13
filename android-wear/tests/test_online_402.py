"""4.0.2: mobile chat-list presence. No account or network is needed."""
from datetime import datetime, timezone
import os
import tempfile
import time
from types import SimpleNamespace as NS
from unittest import TestCase
from unittest.mock import Mock, patch

from telethon import types
from tg_ascii.backend import Chat
from tg_ascii.preferences import Preferences
from tg_ascii_mobile.core import Core


def online(seconds=60):
    return types.UserStatusOnline(datetime.fromtimestamp(time.time() + seconds, timezone.utc))


class OnlineIndicator(TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        env = patch.dict(os.environ)
        env.start()
        self.addCleanup(env.stop)
        self.core = core = Core(folder.name, 'Android')
        self.addCleanup(core.loop.close)
        self.backend = NS(client=NS(_self_id=99, iter_dialogs=None), _presence={})
        core.accounts = NS(current='a', services={'a': NS(backend=self.backend)})
        core.emit = Mock()
        core.schedule_save = Mock()
        self.chat = Chat(123, 'Ana', entity=types.User(123, status=online()))
        core.chats = [self.chat]

    def test_native_look_uses_mobile_setting_even_with_desktop_defaults(self):
        core = self.core
        core.prefs = Preferences(core.root)
        def enabled():
            return core.loop.run_until_complete(core.api_native_look())['list_activity']
        self.assertFalse(core.prefs.values['advanced_features']['chat_list_activity'])
        self.assertTrue(enabled())
        core.prefs.save({'mobile_features': {'chat_list_activity': False}})
        self.assertFalse(enabled())
        core.prefs.save({'mobile_features': {'chat_list_activity': True}})
        self.assertTrue(enabled())

    def test_only_live_user_status_counts(self):
        def shown():
            return self.core.visible_chat_rows()[0]['online']
        self.assertTrue(shown())
        for status in (None, online(-1), types.UserStatusRecently(), types.UserStatusEmpty(),
                       types.UserStatusOffline(datetime.now(timezone.utc))):
            self.chat.entity.status = status
            self.assertFalse(shown(), status)
        self.chat.entity.status = online()
        for kind in ('group', 'channel', 'bot', 'secret'):
            self.chat.kind = kind
            self.assertFalse(shown(), kind)
        self.chat.kind = 'user'
        self.backend.client._self_id = 123
        self.assertFalse(shown())

    def test_presence_goes_to_unopened_and_archived_rows_without_reordering(self):
        core = self.core
        self.chat.archived = True
        self.backend._presence[123] = types.UserStatusRecently()
        core.on_change('b', 'activity', (123, None))
        core.emit.assert_not_called()
        for status, expected in [(types.UserStatusRecently(), False), (online(), True),
                                 (types.UserStatusEmpty(), False)]:
            self.backend._presence[123] = status
            core.on_change('a', 'activity', (123, None))
            kind, row = core.emit.call_args.args
            self.assertEqual((kind, row['id'], row['online'], row['archived']), ('chat_patch', 123, expected, True))
            self.assertEqual(core.visible_chat_rows(archived=True)[0]['online'], expected)
        core.on_change('a', 'activity', (123, 'typing'))
        self.assertEqual(core.emit.call_args.args[0], 'typing')
        self.assertFalse(core.visible_chat_rows(archived=True)[0]['online'])

    def test_refresh_replaces_stale_cache_but_keeps_new_events_and_expires_renewal(self):
        core, backend = self.core, self.backend
        backend._presence[123] = types.UserStatusRecently()
        async def dialogs():
            backend._presence[124] = types.UserStatusRecently()
            return [self.chat, Chat(124, 'Bruno', entity=types.User(124, status=online()))]
        backend.chats = dialogs
        core.loop.run_until_complete(core._refresh_chats())
        self.assertEqual([row['online'] for row in core.visible_chat_rows()], [True, False])
        timer = core._online_timers[123]
        backend._presence[123] = online(0.05)
        core.on_change('a', 'activity', (123, None))
        self.assertTrue(timer.cancelled())
        core.emit.reset_mock()
        done = core.loop.create_future()
        core.emit.side_effect = lambda kind, row: done.set_result((kind, row['online']))
        import asyncio
        result = core.loop.run_until_complete(asyncio.wait_for(done, 2))
        self.assertEqual(result, ('chat_patch', False))
        self.assertFalse(core._online_timers)
