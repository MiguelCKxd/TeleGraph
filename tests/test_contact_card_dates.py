"""Card facts reach the active account's companions and remain individually optional."""
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace as NS
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, Mock, patch

from telethon import types
from tg_ascii_mobile.core import Core
from tg_ascii_mobile.tv import share_chat
from tools.native_preview import PreviewCore


class ContactDateTests(IsolatedAsyncioTestCase):
    async def test_preview_has_both_dates_either_date_and_neither(self):
        preview = PreviewCore('test')
        preview.stage, preview.account = 'ready', 'account'
        for peer, saved, message in ((201, True, True), (202, False, True), (203, True, False), (900, False, False)):
            with self.subTest(peer=peer):
                facts = await preview.call('contact_facts', {'account': 'account', 'peer': peer})
                self.assertEqual('saved_contact_at' in facts, saved)
                self.assertEqual('first_message_at' in facts, message)
        await preview.call('delete_contact', {'peer': 201})
        facts = await preview.call('contact_facts', {'account': 'account', 'peer': 201})
        self.assertNotIn('mutual_contact', facts)
        self.assertNotIn('saved_contact_at', facts)
        self.assertIn('first_message_at', facts)

    async def test_companion_rejects_stale_request_and_inflight_backend_change(self):
        with TemporaryDirectory() as folder:
            core = Core(Path(folder), 'iOS')
            self.addCleanup(core.loop.close)
            backend = NS(client=object())
            core.accounts = NS(current='a', services={'a': NS(backend=backend)})
            core.stage = 'ready'
            async def swap(*args):
                core.accounts.services['a'].backend = None
                return {'first_message_at': 123}
            with patch('tg_ascii.contact_facts.contact_facts', side_effect=swap) as lookup:
                for account in ('b', 'a'):
                    with self.assertRaisesRegex(ValueError, 'account changed'):
                        await core.watch_request({'op': 'contact_facts', 'account': account, 'peer': 7})
                lookup.assert_awaited_once()

    async def test_standalone_watch_scopes_facts_to_its_own_account(self):
        folder = str(Path(__file__).resolve().parents[1] / 'watch/python')
        with patch.object(sys, 'path', [folder, *sys.path]):
            import tgwatch
        client = NS(get_me=AsyncMock(return_value=types.InputPeerUser(55, 10)))
        expected = {'mutual_contact': False, 'first_message_at': 123}
        with patch.object(tgwatch, '_client', client), patch.object(tgwatch, '_ensure_client', AsyncMock(return_value=client)), \
                patch('tg_ascii.contact_facts.contact_facts', AsyncMock(return_value=expected)) as fetch:
            request = {'op': 'contact_facts', 'account': 'watch:55', 'peer': 7}
            self.assertEqual(await tgwatch._handle(request), expected)
            with self.assertRaises(PermissionError):
                await tgwatch._handle(dict(request, account='watch:88'))
            fetch.assert_awaited_once()

    async def test_tv_only_shares_the_card_when_selected_and_still_authorized(self):
        async def messages(*args, **kwargs):
            for message in []:
                yield message
        entity = types.User(7, first_name='Ana')
        backend = NS(client=NS(get_entity=AsyncMock(return_value=entity), iter_messages=messages))
        link = NS(connectionID=lambda: 'qa', share_connection_=Mock(return_value=True))
        look = dict(name='TV', bg='#000000', text='#ffffff', strong='#ffffff', font='', scale=1,
                    brand_logo={'variant': 'title-short', 'theme': 'dark', 'color': 'blue'})
        core = NS(stage='ready', account='a', locked=False, in_background=False, tv_link=link,
                  chats=[NS(id=7, name='Ana')], text=str, backend=backend, watch_appearance=lambda: look)
        with patch('tg_ascii.contact_facts.contact_facts', AsyncMock(return_value={'mutual_contact': False,
                   'first_message_at': 1643803200})) as fetch:
            await share_chat(core, 7, 'a')
            self.assertNotIn('contact_card', json.loads(link.share_connection_.call_args.args[0]))
            fetch.assert_not_awaited()
            await share_chat(core, 7, 'a', include_contact_card=True)
            card = json.loads(link.share_connection_.call_args.args[0])['contact_card']
            self.assertEqual(len(card['rows']), 2)
            fetch.return_value = {}
            await share_chat(core, 7, 'a', include_contact_card=True)
            self.assertNotIn('contact_card', json.loads(link.share_connection_.call_args.args[0]))
            async def lock(*args, **kwargs):
                core.locked = True
                return {}
            fetch.side_effect = lock
            with self.assertRaises(ValueError):
                await share_chat(core, 7, 'a', include_contact_card=True)
            self.assertEqual(link.share_connection_.call_count, 3)

    def test_wear_card_omits_missing_fields_and_ignores_response_after_navigation(self):
        from tg_ascii import i18n
        from tg_ascii_watch.app import TgAsciiWatch
        self.addCleanup(i18n.set_language, i18n.get_language())
        i18n.set_language('es')
        watch = NS(open_peer=7, navigation=3, open_name='Ana', active_account='a', screen='chat',
                   button=lambda text, *args, **kw: text, label=lambda text, *args: text, run=Mock(), page=Mock())
        TgAsciiWatch.show_contact_card(watch)
        self.assertEqual(watch.run.call_args.args, ('contact_facts',))
        draw = watch.run.call_args.kwargs['done']
        draw({'first_message_at': 1643803200, 'mutual_contact': False})
        self.assertEqual(watch.page.call_args.args, ('< Ana', 'Contactos', 'No te tiene en sus contactos',
                         'Primer mensaje conservado', '02/02/2022'))
        watch.screen = 'chats'
        draw({'saved_contact_at': 1609502400})
        self.assertEqual(watch.page.call_count, 2)

    async def test_opening_card_facts_preserves_the_kept_profile(self):
        with TemporaryDirectory() as folder:
            core = Core(Path(folder), 'Android')
            self.addCleanup(core.loop.close)
            core.forget_details = Mock()
            core.api_contact_facts = AsyncMock(return_value={})
            await core.call('contact_facts', {'account': 'a', 'peer': 7})
            core.forget_details.assert_not_called()
