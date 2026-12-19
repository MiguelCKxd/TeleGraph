from pathlib import Path
import plistlib
import sys
import tempfile
from types import SimpleNamespace as NS
from unittest import IsolatedAsyncioTestCase, TestCase
from unittest.mock import AsyncMock, Mock

from tg_ascii_mobile.siri import identifier, perform

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from configure_siri import configure_siri  # noqa: E402

MESSAGING = ['INSearchForMessagesIntent', 'INSendMessageIntent', 'INSetMessageAttributeIntent']


class SiriProjectTests(TestCase):
    def configure(self, info):
        with tempfile.TemporaryDirectory() as folder:
            xcode = Path(folder)
            phone = xcode / 'TeleGraph'
            phone.mkdir()
            (phone / 'main.m').write_text('int main(void) { return 0; }\n')
            (phone / 'TeleGraph-Info.plist').write_bytes(plistlib.dumps(info))
            (xcode / 'TeleGraphPush.entitlements').write_bytes(plistlib.dumps({}))
            configure_siri(xcode)
            configure_siri(xcode)  # A rebuild of the same project must not duplicate anything.
            return plistlib.loads((phone / 'TeleGraph-Info.plist').read_bytes())

    def test_messaging_intents_need_an_unlocked_iphone(self):
        info = self.configure({})
        self.assertEqual(info['INIntentsSupported'], MESSAGING)
        self.assertEqual(info['INIntentsRestrictedWhileLocked'], MESSAGING)

    def test_existing_intents_are_kept(self):
        info = self.configure({'INIntentsSupported': ['INStartCallIntent'],
                               'INIntentsRestrictedWhileLocked': ['INStartCallIntent']})
        self.assertEqual(info['INIntentsSupported'], sorted(MESSAGING + ['INStartCallIntent']))
        self.assertEqual(info['INIntentsRestrictedWhileLocked'], sorted(MESSAGING + ['INStartCallIntent']))


class SiriMessagingTests(IsolatedAsyncioTestCase):
    def setUp(self):
        self.available = Mock(return_value=True)
        self.backend = NS(send=AsyncMock(), mark_read=AsyncMock())
        self.core = NS(locked=False, account='active', stage='ready', backend=self.backend,
                       chats=[NS(id=17, name='Ana'), NS(id=18, name='Ana')])

    async def test_resolution_disambiguates_and_sending_requires_active_recipient(self):
        results = await perform(self.core, {'op': 'resolve', 'name': 'ana'}, self.available)
        self.assertEqual([item['id'] for item in results], [identifier('active', 17), identifier('active', 18)])
        for account in ['previous', 'active']:
            request = {'op': 'send', 'conversation': identifier(account, 17), 'text': 'hello'}
            if account == 'previous':
                with self.assertRaises(ValueError):
                    await perform(self.core, request, self.available)
            else:
                await perform(self.core, request, self.available)
        self.backend.send.assert_awaited_once_with(17, 'hello')

    async def test_mark_read_is_bounded_and_lock_prevents_sending_and_reading(self):
        request = {'op': 'read', 'ids': [identifier('active', 18, i) for i in (5, 3)]}
        await perform(self.core, request, self.available)
        self.backend.mark_read.assert_awaited_once_with(18, 5)
        self.core.locked = True
        for op in ('send', 'search', 'read', 'resolve'):
            with self.assertRaises(PermissionError):
                await perform(self.core, {'op': op}, self.available)

    async def test_no_resolution_search_or_mutation_with_unavailable_protected_data(self):
        self.available.return_value = False
        for op in ('resolve', 'search', 'read', 'send'):
            with self.assertRaises(PermissionError):
                await perform(self.core, {'op': op}, self.available)

    async def test_protection_is_rechecked_before_mutating_telegram(self):
        for request in ({'op': 'send', 'conversation': identifier('active', 17), 'text': 'example'},
                        {'op': 'read', 'ids': [identifier('active', 17, 12)]}):
            self.available.side_effect = [True, False]
            with self.assertRaises(PermissionError):
                await perform(self.core, request, self.available)
        self.backend.send.assert_not_awaited()
        self.backend.mark_read.assert_not_awaited()
