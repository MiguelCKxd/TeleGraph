"""Simulate the worker and deliver its reply to the desktop in a separate turn."""
import asyncio
from tempfile import TemporaryDirectory
from types import SimpleNamespace as NS
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, Mock

from tg_ascii.accounts import Accounts, AccountsView
from tg_ascii.backend import Chat, Message
from tg_ascii.desktop import Desktop

A, B = 'account', 'b' * 32


class HandoffTests(IsolatedAsyncioTestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        accounts = self.accounts = Accounts(demo=True, root=temp.name)
        accounts.entries[B] = {}
        for key in (A, B):
            accounts.services[key] = NS(backend=NS(chat_previews={}, chat_fragments={}))
        app = self.app = object.__new__(Desktop)
        app.ui_account, app.service, app.stage = A, accounts, 'ready'
        app.busy = app.closed = app.closing = False
        app.root, app.popups = Mock(_context_menu=None), []
        app.account_states, app.account_unread = {}, {}
        app.chats = [Chat(7, 'Synthetic')]
        app.messages, app.folder_records, app.drafts = [], [], {}
        app.active, app.attachment = 7, None
        app.editor = Mock()
        app.editor.get.return_value = 'begin'
        app.cancel_qr, app.login_stage, app.show_error = Mock(), Mock(), Mock()
        app.update_account_picker = app.save_custom_draft = Mock()
        app.calls = []
        app.call = lambda operation, done, status, failed, **kw: app.calls.append((operation, done, failed))
        self.background = []
        app.worker = NS(submit=lambda coro, done, failed: self.background.append(coro))

    async def asyncTearDown(self):
        for coro in self.background:
            await coro

    async def test_old_chat_preview_never_lands_in_new_account_during_slow_profile_lookup(self):
        app = self.app
        started, resume = asyncio.Event(), asyncio.Event()
        async def profile(key):
            started.set()
            await resume.wait()
        self.accounts.register = profile
        app.switch_account(B)
        op, done, _ = app.calls.pop()
        task = asyncio.create_task(op)
        await asyncio.wait_for(started.wait(), 1)
        app.remember_chat_preview(7, Message(9, 'Fixture', 'A only', ''))
        resume.set()
        result = await task
        done(result)
        self.assertEqual(app.ui_account, B)
        self.assertEqual(self.accounts.services[B].backend.chat_previews, {})
        self.assertEqual(self.accounts.services[A].backend.chat_previews, {7: 'A only'})

    async def test_linked_selection_changes_only_with_its_tk_reply(self):
        app = self.app
        app.service = AccountsView(self.accounts)
        app.switch_account(B)
        op, done, _ = app.calls.pop()
        result = await op
        self.assertIs(app.service.backend, self.accounts.services[A].backend)
        done(result)
        self.assertEqual(app.ui_account, B)
        self.assertIs(app.service.backend, self.accounts.services[B].backend)
        self.assertEqual(self.accounts.current, A)

    async def test_after_grace_last_edit_is_kept_with_source(self):
        app = self.app
        app.switch_account(B)
        op, done, _ = app.calls.pop()
        app.editor.get.return_value = 'typed during slow switch'
        done(await op)
        self.assertEqual(app.account_states[A]['drafts'][7][0], 'typed during slow switch')
        self.assertFalse(app.drafts)

    async def test_interrupted_first_open_reloads_on_return(self):
        app = self.app
        app._history_loading, app._history_key = (A, 7), (A, 7)
        app._history_request_token = object()
        app.choose_chat = Mock()
        for key in (B, A):
            app.switch_account(key)
            op, done, _ = app.calls.pop()
            done(await op)
        app.choose_chat.assert_called_once_with(_resume_peer=7)
        self.assertIsNone(app.active)

    async def test_lost_connection_does_not_change_active_service(self):
        self.accounts.register = AsyncMock(side_effect=ConnectionError('fixture'))
        self.app.switch_account(B)
        op, _, failure = self.app.calls.pop()
        with self.assertRaises(ConnectionError) as raised:
            await op
        self.assertEqual(self.accounts.current, A)
        failure(raised.exception)
        self.assertEqual(self.app.ui_account, A)
        self.assertFalse(self.app._switching_account)

    async def test_new_login_does_not_replace_current_backend_early(self):
        self.accounts.factory = lambda **kwargs: NS(backend=None, connect=AsyncMock(return_value='phone'))
        self.app.switch_account()
        op, done, _ = self.app.calls.pop()
        result = await op
        self.assertEqual(self.accounts.current, A)
        done(result)
        self.assertNotEqual(self.accounts.current, A)
        self.assertEqual(self.app.ui_account, self.accounts.current)
        self.app.login_stage.assert_called_once_with('phone')
