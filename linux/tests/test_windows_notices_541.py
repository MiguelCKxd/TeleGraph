"""Focus, concurrent account state and Windows notification policy without native delivery."""
from collections import OrderedDict
import sys
from types import SimpleNamespace as NS
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, Mock, patch

from tg_ascii import notifications
from tg_ascii.desktop_plus import DesktopPlus
from tg_ascii.notification_delivery import DeliveryLedger


class WindowsNotices(IsolatedAsyncioTestCase):
    def setUp(self):
        self.tasks = []
        self.root = NS(state=lambda: 'zoomed', after=Mock())
        self.root.focus_displayof = lambda: self.root
        self.backend = NS(notification_policy=AsyncMock(return_value=dict(enabled=True, preview=True, sound=False)),
                          presence=AsyncMock())
        service = NS(entries={'a': {}, 'b': {}}, services={'a': NS(backend=self.backend)}, labels={'a': 'Demo'})
        service.service = service.services.get
        self.app = NS(root=self.root, stage='ready', demo=False, closed=False, closing=False,
                      worker=NS(submit=lambda *task: self.tasks.append(task)), service=service,
                      ui_account='a', active=9, notify_seen=set(), presence_last={},
                      preferences=NS(values=dict(notifications=True, notify_active=False,
                                                  notify_preview=True, notify_sound=False)),
                      notification_ledger=DeliveryLedger(), notification_open_callback=Mock(),
                      notification_reply_callback=Mock(), inline_notice=Mock(),
                      chat_visible=lambda: True, notification_center=Mock())
        self.app.presence_tick = Mock()
        self.message = NS(id=5, outgoing=False, sender='Demo', text='fixture')
        self.record = self.enterContext(patch('tg_ascii.desktop_plus.record_notice'))

    async def drain(self):
        while self.tasks:
            coro, done, failed = self.tasks.pop(0)
            done(await coro)

    async def test_maximized_foreground_has_presence_and_no_active_chat_banner(self):
        DesktopPlus.presence_tick(self.app)
        DesktopPlus.notify_message(self.app, 'a', 9, self.message)
        await self.drain()
        self.backend.presence.assert_awaited_once_with(True)
        self.app.notification_center.show.assert_not_called()
        self.app.inline_notice.show.assert_not_called()
        self.root.focus_displayof = lambda: None
        self.assertIsNone(notifications.foreground_view(self.app))

    async def test_maximized_other_chat_stays_inline(self):
        DesktopPlus.notify_message(self.app, 'a', 8, self.message)
        await self.drain()
        self.app.inline_notice.show.assert_called_once()
        self.app.notification_center.show.assert_not_called()

    async def test_backend_changed_during_policy_drops_stale_preview_and_releases(self):
        self.root.state = lambda: 'iconic'
        DesktopPlus.notify_message(self.app, 'a', 8, self.message)
        self.app.service.services['a'].backend = object()
        await self.drain()
        self.app.notification_center.show.assert_not_called()
        self.assertNotIn(('a', 8, 5), self.app.notify_seen)
        self.assertIsNotNone(self.app.notification_ledger.claim('a', 8, 5))

    async def test_removed_service_is_not_recreated_after_slow_policy(self):
        self.root.state = lambda: 'withdrawn'
        DesktopPlus.notify_message(self.app, 'a', 8, self.message)
        self.app.service.services.pop('a')
        self.app.service.service = Mock(return_value=NS(backend=None))
        await self.drain()
        self.app.service.service.assert_not_called()
        self.app.notification_center.show.assert_not_called()
        self.assertNotIn(('a', 8, 5), self.app.notify_seen)

    async def test_logout_during_policy_does_not_show_preview(self):
        self.root.state = lambda: 'withdrawn'
        DesktopPlus.notify_message(self.app, 'a', 8, self.message)
        self.app._logging_out_accounts = {'a'}
        await self.drain()
        self.app.notification_center.show.assert_not_called()

    async def test_disabled_native_delivery_has_no_action_target_or_submitted_history(self):
        self.root.state = lambda: 'withdrawn'
        center = self.app.notification_center = notifications.NotificationCenter(Mock())
        adapter = center.adapter = notifications.WindowsCenter.__new__(notifications.WindowsCenter)
        adapter.notifier, adapter.retained, adapter.targets = Mock(setting=2), OrderedDict(), Mock()
        adapter.privacy_locked = False
        reply = Mock()
        reply.target = ('a', 8, 5)
        self.app.notification_reply_callback.return_value = reply
        with patch.dict(sys.modules, {'winrt.windows.data.xml.dom': NS(XmlDocument=Mock()),
                        'winrt.windows.ui.notifications': NS(ToastNotification=Mock(),
                                                            NotificationSetting=NS(ENABLED=1))}):
            DesktopPlus.notify_message(self.app, 'a', 8, self.message)
            await self.drain()
        adapter.notifier.show.assert_not_called()
        self.assertNotIn('submitted', [call.args[1] for call in self.record.call_args_list])
        adapter.targets.put.assert_not_called()
        self.assertFalse(adapter.retained or adapter.actions)
        self.assertNotIn(('a', 8, 5), self.app.notify_seen)

    async def test_closed_thread_only_suppresses_its_own_account(self):
        self.root.state = lambda: 'withdrawn'
        from tg_ascii.interface_windows import LinkedChatWindow
        self.app.service.services['b'] = NS(backend=self.backend)
        view = NS(app=self.app, thread=True, thread_id=2, account='b', peer=8, closed=False,
                  job=Mock(), draft_job=Mock(), pending=set(), draft_store=None, history=Mock())
        with patch('tg_ascii.interface_windows.clear_text_actions'):
            LinkedChatWindow.close(view, destroy=False, discard_draft=True)
        DesktopPlus.notify_message(self.app, 'b', 8, self.message)
        DesktopPlus.notify_message(self.app, 'a', 8, self.message)
        await self.drain()
        self.app.notification_center.show.assert_called_once()
