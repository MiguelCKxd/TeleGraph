import asyncio
from datetime import datetime
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, Mock, patch

from telethon import errors, functions
from tg_ascii_mobile.core import Core


class APNSRegistrationReceiptTests(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.path = self.root / 'apns-registration.json'
        self.core = Core(self.root, 'iOS')
        self.core.loop.close()
        self.core.loop = asyncio.get_running_loop()
        self.core.schedule_push_check = Mock()
        self.clients = {name: AsyncMock(return_value=True) for name in ('private-one', 'private-two')}
        self.core.accounts = SimpleNamespace(
            services={key: SimpleNamespace(backend=SimpleNamespace(client=client)) for key, client in self.clients.items()},
            identities={'private-one': 987654321, 'private-two': 876543219},
        )
        self.core._push_token = (1, 'private-token', True)

    def receipt(self):
        data = self.path.read_text()
        for value in ('private', '987654321', '876543219'):
            self.assertNotIn(value, data)
        result = json.loads(data)
        self.assertEqual(set(result), {
            'environment', 'accepted_accounts', 'pending_accounts', 'failed_accounts', 'error_codes',
            'privacy_warning_accounts', 'privacy_warning_codes', 'cycle_started_at', 'updated_at',
        })
        self.assertLessEqual(datetime.fromisoformat(result['cycle_started_at']), datetime.fromisoformat(result['updated_at']))
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)
        return result

    async def test_partial_success_then_recovery_one_file_new_cycle(self):
        first, second = self.clients.values()
        entered, finish = asyncio.Event(), asyncio.Event()

        async def reject(request):
            entered.set()
            await finish.wait()
            raise errors.BadRequestError(request=request, message='TOKEN_INVALID')

        second.side_effect = reject
        registration = asyncio.create_task(self.core.sync_push_registration())
        await asyncio.wait_for(entered.wait(), 2)
        partial = self.receipt()
        self.assertEqual((partial['environment'], partial['accepted_accounts'], partial['pending_accounts'],
                          partial['failed_accounts'], partial['error_codes']), ('development', 1, 1, 0, []))
        finish.set()
        await registration
        failed = self.receipt()
        self.assertEqual((failed['accepted_accounts'], failed['pending_accounts'], failed['failed_accounts'],
                          failed['error_codes']), (1, 1, 1, ['TOKEN_INVALID']))
        self.assertEqual(failed['cycle_started_at'], partial['cycle_started_at'])
        for client, others in ((first, [876543219]), (second, [987654321])):
            request = client.await_args.args[0]
            self.assertIsInstance(request, functions.account.RegisterDeviceRequest)
            self.assertEqual((request.token_type, request.other_uids, request.app_sandbox, request.secret),
                             (1, others, True, b''))

        second.side_effect = None
        await self.core.sync_push_registration()
        recovered = self.receipt()
        self.assertNotEqual(failed['cycle_started_at'], recovered['cycle_started_at'])
        self.assertEqual((recovered['accepted_accounts'], recovered['pending_accounts'], recovered['failed_accounts'],
                          recovered['error_codes']), (2, 0, 0, []))
        await self.core.sync_push_registration()
        await self.core.api_notification_status()
        self.assertEqual(self.receipt(), recovered)
        self.assertEqual([entry.name for entry in self.root.iterdir()], [self.path.name])

    async def test_native_error_before_token_is_global_and_strictly_allowlisted(self):
        del self.core._push_token
        self.core.native_push_failed('APNs', 'APNs_987654321', False, True)
        result = self.receipt()
        self.assertEqual((result['environment'], result['failed_accounts'], result['error_codes']),
                         ('unknown', 0, ['registration_error']))
        self.core.native_push_failed('APNs', 'APNs_3000', False, True)
        self.assertEqual(self.receipt()['error_codes'], ['APNs_3000'])
        self.core.native_push_failed('APNs', 'permission_denied', False, True)
        self.assertEqual(self.receipt()['error_codes'], ['permission_denied'])

    async def test_late_result_cannot_close_a_rotated_token_cycle(self):
        entered, finish = asyncio.Event(), asyncio.Event()
        async def old(request):
            entered.set()
            await finish.wait()
            raise ValueError('private exception text')
        first, second = self.clients.values()
        first.side_effect = old
        task = asyncio.create_task(self.core.sync_push_registration())
        await asyncio.wait_for(entered.wait(), 2)
        self.core.register_push_token(1, 'private-replacement', False)
        await asyncio.sleep(0)
        fresh = self.receipt()
        self.assertEqual(fresh['environment'], 'production')
        finish.set()
        await task
        self.assertEqual(self.receipt(), fresh)
        self.assertEqual((await self.core.api_notification_status())['state'], 'registering')
        second.assert_not_awaited()

    async def test_optional_privacy_failure_keeps_accepted_account_and_distinct_warning(self):
        self.core.accounts.services.pop('private-two')
        self.core.prefs = SimpleNamespace(values={'notifications': True, 'notify_preview': True})
        self.core.lock_record = lambda: None
        self.clients['private-one'].side_effect = [OSError('private issue'), True]
        await self.core.sync_push_registration()
        result = self.receipt()
        self.assertEqual((result['accepted_accounts'], result['failed_accounts'], result['error_codes'],
                          result['privacy_warning_accounts'], result['privacy_warning_codes']),
                         (1, 0, [], 1, ['OSError']))

    async def test_failed_replace_preserves_previous_snapshot_and_registration(self):
        old = await self.core.api_notification_status()
        self.assertEqual(old['registered_accounts'], 0)
        initial = self.receipt()
        with patch.object(os, 'replace', side_effect=OSError('private path')):
            await self.core.sync_push_registration()
        self.assertEqual(self.receipt(), initial)
        self.assertEqual([entry.name for entry in self.root.iterdir()], [self.path.name])
        self.assertEqual((await self.core.api_notification_status())['registered_accounts'], 2)
        self.assertEqual(self.receipt()['accepted_accounts'], 2)

    async def test_android_never_creates_receipt(self):
        android = Core(self.root, 'Android')
        android.loop.close()
        android.loop = asyncio.get_running_loop()
        android.schedule_push_check = Mock()
        android.accounts = self.core.accounts
        android._push_token = (2, 'private-token', False)
        await android.sync_push_registration()
        await android.api_notification_status()
        self.assertFalse(self.path.exists())
