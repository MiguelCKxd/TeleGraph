"""Private, local launcher integration exercised without a real launcher or accounts."""
import asyncio
import json
from types import SimpleNamespace as NS
from unittest import IsolatedAsyncioTestCase
from unittest.mock import Mock

from tg_ascii_mobile.core import Core
from tg_ascii_mobile.home_icons import HomeIcons, editor_language
from tg_ascii_mobile.home_icon_keys import ICON_KEYS


class HomeIconBridge(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        c = self.core = object.__new__(Core)
        c.loop = asyncio.get_running_loop()
        c.stage, c.locked, c.in_background = 'ready', False, False
        c.accounts = NS(current='first', entries={'first': {'user_id': 25}, 'second': {}, 'broken': {}},
                        identities={'first': 25, 'second': 26}, failures={}, labels={'first': 'Primary'})
        c.prefs = NS(values={'account_aliases': {'second': 'Alias'}, 'accent_color': '#56789a'})
        c.chats = [NS(unread=2), NS(unread=10), NS(unread=None)]
        c.lock_record = lambda: None
        c.native_take_notification_chat = Mock(return_value=None)
        on_main = lambda f: f()
        self.app = NS(core=c, _system='Android', on_main_thread=on_main, on_ui_thread=on_main,
                      main_window=NS(_impl=NS(native=object())))
        self.icons = c.home_icons = HomeIcons(self.app)
        self.icons.context = object()
        self.host = self.icons.host = Mock()
        self.host.takePending.return_value = None

    async def test_route_waits_for_unlock_foreground_and_account_list(self):
        self.host.takePending.side_effect = ['second', None, '__last__', 'broken', 'removed']
        for field, temp in [('locked', True), ('stage', 'starting'), ('in_background', True),
                            ('switching_account', True), ('accounts', None)]:
            old = getattr(self.core, field, False)
            setattr(self.core, field, temp)
            self.assertIsNone(self.icons.take())
            setattr(self.core, field, old)
        self.host.takePending.assert_not_called()
        self.assertEqual(await self.core.api_take_notification_chat(), {'home_icon': True, 'account': 'second'})
        self.core.native_take_notification_chat.assert_not_called()
        self.core.native_take_notification_chat.return_value = 'first:-123'
        self.assertEqual(await self.core.api_take_notification_chat(), {'peer': -123, 'account': 'first'})
        self.core.stage = 'choose_account'
        self.assertEqual(self.icons.take(), {'home_icon': True, 'account': 'first'})
        self.assertIsNone(self.icons.take())
        self.assertIsNone(self.icons.take())

    async def test_limited_payload_no_data_on_lock_and_batching(self):
        self.icons.sync()
        self.icons.event('settings')
        self.host.sync.assert_called_once()
        def accounts():
            return json.loads(self.host.sync.call_args.args[1])
        self.assertEqual(accounts(), [{'key': 'first', 'name': 'Primary', 'active': True, 'unread': 12},
                                      {'key': 'second', 'name': 'Alias', 'active': False, 'unread': 0}])
        self.icons.incoming('second')
        handle = self.icons.pending
        self.icons.event('chat_patch')
        self.assertIs(self.icons.pending, handle)
        self.icons.sync()
        self.assertTrue(handle.cancelled())
        self.assertEqual(accounts()[1]['unread'], 1)
        self.core.locked = True
        self.icons.event('lock')
        self.assertEqual(accounts(), [])
        self.assertTrue(self.host.sync.call_args.args[2])
        self.icons.forget('second')
        self.host.forget.assert_called_once_with(self.icons.context, 'second')
        self.assertNotIn('second', self.icons.counts)

    async def test_wipe_revokes_every_binding_and_count(self):
        self.icons.counts = {'first': 3, 'second': 4}
        self.icons.forget('')
        self.assertEqual(self.icons.counts, {})
        self.host.forget.assert_called_once_with(self.icons.context, '')

    async def test_open_checks_owner_again_on_presentation(self):
        self.host.openEditor.return_value = True
        self.assertTrue(await self.core.api_open_home_icons('first'))
        with self.assertRaises(ValueError):
            await self.core.api_open_home_icons('second')
        def change(f):
            self.core.accounts.current = 'second'
            f()
        self.app.on_ui_thread = change
        self.assertFalse(await self.icons.open('first'))
        self.host.openEditor.assert_called_once()
        self.core.locked = True
        self.assertFalse(await self.icons.open('second'))

    async def test_apple_native_owner_and_editor_lock(self):
        self.icons.apple = True
        self.core.native_interface_enabled = lambda: True
        self.core.visiting_web = False
        self.assertIsNone(self.icons.take())
        self.host.takeHomeIconAccount.assert_not_called()
        self.core.visiting_web = True
        self.host.takeHomeIconAccount.return_value = 'first'
        self.assertEqual(self.icons.take(), {'account':'first', 'home_icon':True})
        self.assertTrue(await self.icons.open('first'))
        args = self.host.showHomeIconsInWindow_accounts_language_.call_args.args
        self.assertEqual(json.loads(args[1])[1], {'label':'Alias', 'key':'second'})
        self.core.locked = True
        self.icons.event('lock')
        self.host.closeHomeIcons.assert_called_once()
        self.icons.forget('second')
        self.host.forgetHomeIconAccount_.assert_called_once_with('second')

    async def test_editor_labels(self):
        labels = json.loads(editor_language())['strings']
        self.assertEqual(set(labels), set(ICON_KEYS))
        self.assertTrue(all(v.strip() for v in labels.values()))
