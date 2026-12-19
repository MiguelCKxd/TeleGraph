"""5.1: Apple Watch robustness (requests that never answer, refreshes with the wrist down, side-by-side
requests on the watch's own connection). Source checks for the SwiftUI app, behaviour checks for its Python."""
import asyncio
import os
from pathlib import Path
import sys
from unittest import IsolatedAsyncioTestCase, TestCase
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SWIFT = ROOT / 'watch' / 'TGASCIIWatch'
WATCH = ROOT / 'watch' / 'python'


def source(name):
    return (SWIFT / name).read_text('utf-8')


class WatchRequestsEnd(TestCase):
    def test_phone_requests_time_out_and_stop_with_their_screen(self):
        phone = source('Phone.swift')
        self.assertIn('timeout: TimeInterval = 40', phone)
        self.assertIn('withTaskCancellationHandler', phone)
        self.assertIn('final class OnceContinuation', phone)

    def test_voice_transfer_is_matched_by_its_own_key_and_does_not_wait_for_ever(self):
        phone = source('Phone.swift')
        self.assertIn('metadata: ["json": payload, "transfer": key]', phone)
        self.assertIn('fileTransfer.file.metadata?["transfer"]', phone)
        self.assertIn('waiter.resume(.success(false))', phone)
        self.assertIn('L("En cola", "Queued")', source('Views.swift'))

    def test_cancelled_requests_show_no_error(self):
        views = source('Views.swift')
        self.assertGreaterEqual(views.count('PhoneError.isCancellation(error)'), 3)


class WatchChatRefresh(TestCase):
    def test_chat_refresh_follows_the_current_scene_phase(self):
        views = source('Views.swift')
        # Read when the task starts, not from the copy captured when the chat opened.
        self.assertIn('.task(id: scenePhase == .active)', views)
        self.assertNotIn('guard scenePhase == .active else { continue }', views)

    def test_only_the_latest_request_writes_the_messages(self):
        views = source('Views.swift')
        self.assertIn('guard current == generation else { return }', views)
        self.assertIn('if merged != messages {', views)

    def test_sent_text_shows_at_once(self):
        views = source('Views.swift')
        self.assertIn('pending.append(item)', views)
        self.assertIn('L("Enviando...", "Sending...")', views)

    def test_account_change_closes_the_open_chats(self):
        self.assertIn('accountChanges += 1', source('Engine.swift'))
        self.assertIn('.onChange(of: engine.accountChanges) { _, _ in path.removeAll() }', source('TGASCIIWatchApp.swift'))

    def test_news_resumes_a_refresh_asked_for_with_the_wrist_down(self):
        self.assertIn('NewsLoad(revision: revision, active: phase == .active)', source('WatchNewsView.swift'))

    def test_text_size_and_language_reach_every_screen(self):
        app = source('TGASCIIWatchApp.swift')
        self.assertIn('@Environment(\\.dynamicTypeSize) private var textSize', app)
        self.assertIn('Theme.textScale = Theme.scale(for: textSize)', app)
        self.assertIn('.environment(\\.locale,', app)


class OwnConnectionRequestsSideBySide(IsolatedAsyncioTestCase):
    def setUp(self):
        patcher = patch.object(sys, 'path', [str(WATCH), *sys.path])
        patcher.start()
        self.addCleanup(patcher.stop)
        import tgwatch
        self.tgwatch = tgwatch
        for name in ('_client', '_secret_mgr', '_connect_lock'):
            previous = getattr(tgwatch, name)
            self.addCleanup(setattr, tgwatch, name, previous)
            setattr(tgwatch, name, None)

    async def test_one_connection_for_concurrent_requests(self):
        tgwatch = self.tgwatch
        running = []
        peak = []

        class Client:
            def is_connected(self):
                return True

        async def connect():
            running.append(1)
            peak.append(len(running))
            await asyncio.sleep(0.01)
            running.pop()
            if tgwatch._client is None:
                tgwatch._client, tgwatch._secret_mgr = Client(), False
            return tgwatch._client

        with patch.object(tgwatch, '_ensure_client_locked', connect):
            clients = await asyncio.gather(*(tgwatch._ensure_client() for _ in range(5)))
        self.assertEqual(max(peak), 1)
        self.assertEqual(len({id(client) for client in clients}), 1)

    async def test_a_connected_client_is_returned_without_connecting_again(self):
        tgwatch = self.tgwatch

        class Client:
            def is_connected(self):
                return True

        async def connect():
            raise AssertionError('connected again')

        tgwatch._client, tgwatch._secret_mgr = Client(), False  # no secret chats: still counts as ready
        with patch.object(tgwatch, '_ensure_client_locked', connect):
            self.assertIs(await tgwatch._ensure_client(), tgwatch._client)

    async def test_a_disconnected_or_unfinished_client_connects_again(self):
        tgwatch = self.tgwatch
        calls = []

        class Client:
            def __init__(self, connected):
                self.connected = connected

            def is_connected(self):
                return self.connected

        async def connect():
            calls.append(1)
            return tgwatch._client

        for client, secret in ((Client(False), False), (Client(True), None)):
            tgwatch._client, tgwatch._secret_mgr = client, secret
            with patch.object(tgwatch, '_ensure_client_locked', connect):
                await tgwatch._ensure_client()
        self.assertEqual(len(calls), 2)

    async def test_a_failed_connection_releases_the_lock(self):
        tgwatch = self.tgwatch

        async def fail():
            raise ConnectionError('offline')

        with patch.object(tgwatch, '_ensure_client_locked', fail):
            with self.assertRaises(ConnectionError):
                await tgwatch._ensure_client()
        self.assertFalse(tgwatch._connect_lock.locked())

    def test_own_messages_are_named_in_the_watch_language(self):
        with patch.dict(os.environ, {'TGWATCH_LANGUAGE': 'en'}):
            self.assertEqual(self.tgwatch._you(), 'You')
        with patch.dict(os.environ, {'TGWATCH_LANGUAGE': 'es'}):
            self.assertEqual(self.tgwatch._you(), 'Tú')

    def test_own_messages_without_or_with_an_unknown_language_are_in_english(self):
        for value in (None, '', 'ES', 'fr'):
            environment = {key: item for key, item in os.environ.items() if key != 'TGWATCH_LANGUAGE'}
            if value is not None:
                environment['TGWATCH_LANGUAGE'] = value
            with patch.dict(os.environ, environment, clear=True):
                self.assertEqual(self.tgwatch._you(), 'You', value)


class WatchTextScale(TestCase):
    def test_scale_boundaries(self):
        scale = source('TGASCIIWatchApp.swift')
        # Standard sizes keep the design; the largest accessibility size doubles the text, never more.
        self.assertIn('default: return 1', scale)
        self.assertIn('case .accessibility5: return 2', scale)
        self.assertNotIn('return 2.', scale)

    def test_logo_tolerates_a_truncated_drawing(self):
        logo = source('LogoView.swift')
        self.assertIn('stride(from: 0, to: coords.count - 3, by: 4)', logo)
        self.assertNotIn('palettes["default-dark"]!', logo)
