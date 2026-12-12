"""3.6: voice messages recorded on the Apple Watch (synthetic Opus, no microphone, no Telegram)."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace as NS
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, patch

from tg_ascii_mobile import opus_mux
from tg_ascii_mobile.core import Core

WATCH = Path(__file__).resolve().parents[1] / 'watch' / 'python'
PACKETS = [bytes.fromhex('f8fffe')] * 100  # 2 s of Opus


class PhoneReceivesWatchVoice(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.core = Core(Path(folder.name), 'iOS')
        self.addCleanup(self.core.loop.close)
        self.core.accounts = NS(current='b', services={'b': NS(backend=NS())})
        self.core.stage = 'ready'
        self.core.api_send_voice = AsyncMock(return_value={'key': 'queued'})

    def recording(self, packets=PACKETS):
        path = Path(str(self.core.staging_path('watch-voice')) + '.caf')
        path.write_bytes(opus_mux.write_caf(packets))
        return path

    async def test_opus_recording_becomes_a_voice_message_in_the_outbox(self):
        path = self.recording()
        request = {'op': 'voice', 'peer': 42, 'account': 'b', 'duration': 2.0}
        self.assertEqual(await self.core.watch_voice(path, request), {'key': 'queued'})
        args, kwargs = self.core.api_send_voice.await_args
        self.assertEqual(args[0], 42)
        self.assertTrue(args[1].endswith('.ogg'))
        self.assertTrue(self.core.staged(args[1]).is_file())
        self.assertFalse(path.exists())
        self.assertEqual(kwargs['account'], 'b')

    async def test_locked_phone_other_account_secret_or_short_sends_nothing_and_keeps_no_file(self):
        cases = [({'locked': True}, {'peer': 42, 'account': 'b'}),
                 ({}, {'peer': 42, 'account': 'a'}),
                 ({}, {'peer': -2_000_000_000_001, 'account': 'b'}),
                 ({}, {'peer': 42, 'account': 'b', 'packets': PACKETS[:10]})]
        for state, request in cases:
            with self.subTest(state=state, request=request):
                self.core.locked = state.get('locked', False)
                path = self.recording(request.pop('packets', PACKETS))
                with self.assertRaises(Exception):
                    await self.core.watch_voice(path, {'op': 'voice', **request})
                self.assertFalse(path.exists())
                self.assertFalse(path.with_suffix('.ogg').exists())
        self.core.api_send_voice.assert_not_awaited()

    async def test_voice_check_refuses_secret_chats(self):
        self.core.check_active_account = lambda account: None
        self.assertEqual(await self.core.watch_request({'op': 'voice_check', 'peer': 42, 'account': 'b'}), {'ok': True})
        with self.assertRaises(ValueError):
            await self.core.watch_request({'op': 'voice_check', 'peer': -2_000_000_000_001, 'account': 'b'})


class OwnConnectionSendsWatchVoice(IsolatedAsyncioTestCase):
    async def test_watch_python_sends_ogg_voice_and_removes_the_files(self):
        with patch.object(sys, 'path', [str(WATCH), *sys.path]), \
                patch.dict(sys.modules, {'tgwatch.opus_mux': opus_mux}):
            import tgwatch
            client = NS(send_file=AsyncMock())
            with TemporaryDirectory() as folder:
                source = Path(folder) / 'voice-1.caf'
                source.write_bytes(opus_mux.write_caf(PACKETS))
                result = await tgwatch._send_voice(client, {'path': str(source), 'peer': 42, 'topic_id': 7})
                self.assertEqual(result, {'ok': True})
                args, kwargs = client.send_file.await_args
                self.assertEqual(args[0], 42)
                self.assertTrue(args[1].endswith('voice-1.ogg'))
                self.assertEqual(kwargs, {'voice_note': True, 'reply_to': 7})
                self.assertEqual(list(Path(folder).iterdir()), [])
                for body in ({'path': str(Path(folder) / 'other.caf'), 'peer': 42},
                             {'path': str(source), 'peer': -2_000_000_000_001}):
                    Path(body['path']).write_bytes(opus_mux.write_caf(PACKETS))
                    with self.assertRaises(ValueError):
                        await tgwatch._send_voice(client, body)
                self.assertEqual(client.send_file.await_count, 1)


class BridgeCopiesTheTransferredFile(IsolatedAsyncioTestCase):
    async def test_file_from_the_watch_is_copied_before_the_system_deletes_it(self):
        import asyncio
        from tg_ascii_mobile.app import TgAsciiMobile
        received = []

        class NSObject:
            @classmethod
            def alloc(cls):
                return cls()

            def init(self):
                return self

        class Session:
            def activateSession(self):
                pass
        session = Session()
        classes = {'WCSession': NS(isSupported=True, defaultSession=session), 'NSDictionary': NS()}
        objc = NS(NSObject=NSObject, ObjCClass=classes.__getitem__, objc_method=lambda fn: fn,
                  objc_id=object, ObjCBlock=lambda callback, *signature: callback)
        runtime = NS(load_library=lambda name: None)
        with TemporaryDirectory() as folder:
            core = Core(Path(folder), 'iOS')
            core.loop.close()
            core.loop = asyncio.get_running_loop()

            async def watch_voice(path, request):
                received.append((Path(path).read_bytes(), Path(path).suffix, request))
            core.watch_voice = watch_voice
            with patch.dict(sys.modules, {'rubicon.objc': objc, 'rubicon.objc.runtime': runtime}):
                TgAsciiMobile.install_watch_bridge(NS(core=core))
            source = Path(folder) / 'from-watch.caf'
            source.write_bytes(b'opus')
            metadata = {'json': json.dumps({'op': 'voice', 'peer': 42, 'account': 'b'})}
            transfer = NS(metadata=NS(objectForKey_=metadata.__getitem__), fileURL=NS(path=str(source)))
            await asyncio.to_thread(session.delegate.session_didReceiveFile_, session, transfer)
            source.unlink()  # WatchConnectivity removes it when the method returns
            for _ in range(5):
                await asyncio.sleep(0)
            self.assertEqual(received, [(b'opus', '.caf', {'op': 'voice', 'peer': 42, 'account': 'b'})])
