"""Call history and invitations, with synthetic RPCs only."""
import asyncio
from datetime import datetime, timedelta, timezone
import gc
import tkinter as tk
from tkinter import ttk
from types import SimpleNamespace as NS
import unittest
from unittest.mock import AsyncMock, Mock, call, patch

from telethon import functions as f, types as t
from tg_ascii import desktop_call_history as history
from tg_ascii.call_links import create_link, revoke_link
from tg_ascii.desktop_calls import DesktopCalls
from tg_ascii.i18n import tr
from tg_ascii.preferences import Preferences


def record(n, peer=7, missed=False, **extra):
    return dict(id=n, peer=peer, date=datetime(2026, 12, 21, 12, tzinfo=timezone.utc),
                name=f'Contact {peer}', outgoing=bool(n % 2), missed=missed,
                video=False, duration=75, **extra)


class SyntheticRequests(unittest.IsolatedAsyncioTestCase):
    async def test_delete_uses_only_selected_peer_ids_or_explicit_everyone(self):
        backend = NS(delete_selected_messages=AsyncMock(), client=AsyncMock())
        await history.delete_calls(backend, [record(7), record(6), record(4, 8)], False)
        self.assertEqual(backend.delete_selected_messages.await_args_list,
                         [call(7, [7, 6], False), call(8, [4], False)])
        backend.client.assert_not_awaited()
        backend.client.side_effect = [NS(offset=3), NS(offset=0)]
        await history.delete_calls(backend, None, True)
        requests = [item.args[0] for item in backend.client.await_args_list]
        self.assertEqual(len(requests), 2)
        for request in requests:
            self.assertIsInstance(request, f.messages.DeletePhoneCallHistoryRequest)
            self.assertTrue(request.revoke)

    async def test_service_message_policy_checks_peer_before_revoke(self):
        from tg_ascii.telegram_actions import TelegramActions
        backend = TelegramActions()
        backend.client = AsyncMock()
        backend.client.get_entity.return_value = t.User(7)
        backend.client.get_messages.return_value = [t.MessageService(
            id=n, peer_id=t.PeerUser(7), action=t.MessageActionPhoneCall(n)) for n in (3, 5)]
        await history.delete_calls(backend, [record(3), record(5)], True)
        backend.client.delete_messages.assert_awaited_once_with(7, [3, 5], revoke=True)
        backend.client.get_messages.return_value[0].peer_id = t.PeerUser(8)
        with self.assertRaises(ValueError):
            await history.delete_calls(backend, [record(3), record(5)], True)
        self.assertEqual(backend.client.delete_messages.await_count, 1)

    async def test_link_does_not_join_or_invite_and_only_exact_official_host(self):
        invite = t.GroupCall(1, 2, 0, 0, 1, creator=True, conference=True, invite_link='https://t.me/call/test1')
        client = AsyncMock(return_value=NS(updates=[t.UpdateGroupCall(invite)]))
        link, handle = await create_link(client)
        self.assertEqual(link, invite.invite_link)
        self.assertFalse(client.await_args.args[0].join)
        self.assertEqual(handle.id, 1)
        await revoke_link(client, handle)
        self.assertIsInstance(client.await_args.args[0], f.phone.DiscardGroupCallRequest)
        invite.creator = False
        with self.assertRaises(ValueError):
            await create_link(client)
        invite.creator = True
        invite.invite_link = 'https://t.me/call/test?other'
        with self.assertRaises(ValueError):
            await create_link(client)

    async def test_conference_order_token_account_and_opening_link_without_invites(self):
        manager = NS(start=AsyncMock(return_value={'token': 13}), invite=AsyncMock())
        backend = NS(group_call_manager=manager)
        service = NS(backend=backend, services={'a': NS(backend=backend)})
        app = NS(demo=False, ui_account='a', preferences={'advanced_features': {'calls': True}},
                 service=service, closing=False, worker=Mock(), show_error=Mock())
        DesktopCalls.start_group_call(app, peer=7, conference=True, video=True, invite=(8, 8, 9))
        await app.worker.submit.call_args.args[0]
        self.assertEqual(manager.invite.await_args_list, [call(8, token=13), call(9, token=13)])
        handle = t.InputGroupCall(5, 6)
        DesktopCalls.start_group_call(app, peer='me', conference=True, link_call=handle)
        await app.worker.submit.call_args.args[0]
        manager.start.assert_awaited_with('me', conference=True, video=False, link_call=handle)
        self.assertEqual(manager.invite.await_count, 2)
        DesktopCalls.start_group_call(app, peer=7, conference=True, invite=(8,))
        app.ui_account = 'b'
        await app.worker.submit.call_args.args[0]
        self.assertEqual(manager.start.await_count, 2)


class Widgets(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError:
            self.skipTest('no display')
        self.root.geometry('440x580')
        self.root.attributes('-alpha', 0.0)
        self.dialogs = []
        def dialog(title, size='440x520'):
            popup = tk.Toplevel(self.root)
            popup.attributes('-alpha', 0.0)
            popup.geometry(size)
            wrapper = ttk.Frame(popup)
            wrapper.pack(fill='both', expand=True)
            self.dialogs.append(popup)
            return popup, wrapper
        self.backend = NS(_capability_entities={}, contacts=AsyncMock(), call_history=AsyncMock(),
                          _capability_full={}, account_profile=NS(user_id=99), delete_selected_messages=AsyncMock())
        self.book = ttk.Notebook(self.root)
        self.book.pack(fill='both', expand=True)
        self.page = ttk.Frame(self.book)
        self.book.add(self.page, text='History')
        self.root.update()
        values = {'advanced_features': {'call_history': True, 'calls': True},
                  'title_color': '#778899', 'missed_call_color': '#aabbcc'}
        self.app = NS(demo=False, ui_account='a', service=NS(backend=self.backend,
                      services={'a': NS(backend=self.backend)}), preferences=NS(values=values),
                      worker=Mock(), closing=False, busy=False, notebook=self.book, avatar_images={},
                      dialog=dialog, request_avatars=Mock(), chat_avatar_px=lambda: 32, chats=[],
                      start_group_call=Mock(), start_call=Mock())
        self.app.worker.submit.return_value = Mock()

    def tearDown(self):
        for job in self.root.tk.call('after', 'info'):
            self.root.after_cancel(job)
        self.root.destroy()
        gc.collect()

    def complete(self):
        job, done, _ = self.app.worker.submit.call_args.args
        done(asyncio.run(job))
        self.root.update()

    def find(self, typ, label=''):
        def walk(parent):
            for child in parent.winfo_children():
                if isinstance(child, typ) and (not label or str(child.cget('text')) == label):
                    yield child
                yield from walk(child)
        return next(walk(self.dialogs[-1]))

    def test_grouping_order_day_missed_and_conference(self):
        a = record(10)
        yesterday = dict(a, date=a['date'] - timedelta(days=1))
        rows = [a, record(9), record(8, missed=True), record(7), record(6, conference=True),
                record(5), yesterday, record(3, 10)]
        self.assertEqual([len(g) for g in history.group_calls(rows)], [2, 1, 1, 1, 1, 1, 1])
        self.assertIn('1:15', history.kind(a, True))
        self.assertEqual(Preferences.validated({'missed_call_color': 'bad'})['missed_call_color'], '')

    def test_history_tab_filters_details_visible_controls_and_deletion_confirmation(self):
        self.backend.call_history.return_value = dict(items=[record(5), record(4), record(3, missed=True)],
                                                       next=None, more=False)
        tab = history.CallHistory(self.app, self.page)
        tab.fetch()
        self.complete()
        self.assertEqual(len(tab.groups), 2)
        self.assertEqual(str(tab.listing.tag_configure('answered', 'foreground')), '#778899')
        self.assertEqual(str(tab.listing.tag_configure('missed', 'foreground')), '#aabbcc')
        self.assertFalse(tab.clear.winfo_ismapped())
        tab.listing.selection_set('7.5')
        tab.inspect()
        self.assertTrue(self.find(ttk.Button, tr('Ver perfil')))
        tab.toggle()
        tab.listing.selection_set('7.5')
        self.root.update()
        self.assertTrue(tab.clear.winfo_ismapped())
        self.assertFalse(tab.chat.winfo_ismapped())
        tab.remove()
        self.backend.delete_selected_messages.assert_not_awaited()
        self.find(ttk.Button, tr('Delete for me')).invoke()
        self.complete()
        self.backend.delete_selected_messages.assert_awaited_once_with(7, [5, 4], False)
        self.complete()
        self.assertFalse(tab.editing)
        tab.missed.set(True)
        tab.filter()
        tab.missed.set(False)
        tab.filter()
        self.complete()
        self.assertFalse(tab.groups)
        self.complete()
        self.assertEqual(len(tab.groups), 2)

    @patch('tg_ascii.calls.engine_available', return_value=True)
    def test_link_opens_in_app_and_qr_is_local(self, available):
        from tg_ascii.desktop_community import Panel
        panel = Panel(self.app, 'New call')
        handle = t.InputGroupCall(7, 8)
        history.show_link(panel, 'https://t.me/call/test1', handle)
        self.find(ttk.Button, tr('Get QR code')).invoke()
        self.find(ttk.Button, tr('Open call')).invoke()
        self.app.start_group_call.assert_called_once_with(peer='me', conference=True, video=False, link_call=handle)
        self.app.ui_account = 'other'
        self.find(ttk.Button, tr('Open call')).invoke()
        self.assertEqual(self.app.start_group_call.call_count, 1)

    @patch('tg_ascii.calls.engine_available', return_value=True)
    def test_picker_toggles_multiple_contacts_and_camera(self, available):
        self.backend.contacts.return_value = [t.User(7, first_name='A'), t.User(8, first_name='B'),
                                              t.User(9, bot=True), t.User(99, is_self=True)]
        history.new_call(self.app)
        self.complete()
        tree = self.find(ttk.Treeview)
        self.assertEqual(tree.get_children(), ('7', '8'))
        for peer in ('7', '8'):
            box = tree.bbox(peer)
            tree.event_generate('<Button-1>', x=12, y=box[1]+4)
        self.find(ttk.Checkbutton).invoke()
        self.find(ttk.Button, tr('Call') + ' (2)').invoke()
        self.app.start_group_call.assert_called_once_with(peer=7, conference=True, video=True, invite=(8,))
        self.app.start_call.assert_not_called()


def tearDownModule():
    gc.collect()
