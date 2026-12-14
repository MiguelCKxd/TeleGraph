"""AI chat styles at delivery time, using the real mobile worker, queue and durable random IDs."""
import asyncio
import json
import sys
from pathlib import Path
import tempfile
from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase

from telethon import functions, types
from tg_ascii.outbox import Pending
from tg_ascii_mobile.core import _OutboxHost, _install_window_shim
from tg_ascii_mobile.video_notes import MobileOutbox

WINDOW_SHIM = 'tg_ascii.interface_windows'


def translation():
    return dict(enabled=True, tone='', language='af', emojify=False, proofread=False)


class LocalBackend:
    """Only Telegram's network boundary is fake. Construct and serialize the actual TL requests."""
    def __init__(self, path, *results):
        self.path = path
        self.client = self
        self.results = list(results)
        self.compositions = []
        self.started = asyncio.Event()
        self.sends = []
        self.at_send = []
        self.send_error = None

    async def __call__(self, request):
        bytes(request)
        if not isinstance(request, functions.messages.ComposeMessageWithAIRequest):
            raise AssertionError(type(request))
        self.compositions.append((request.text.text, request.translate_to_lang))
        self.started.set()
        result = self.results.pop(0)
        if isinstance(result, Exception):
            raise result
        if isinstance(result, asyncio.Future):
            result = await result
        return types.messages.ComposedMessageWithAI(types.TextWithEntities(result, []), None)

    async def send(self, peer, text):
        # The outbox injects the preallocated random ID when the backend constructs this request.
        request = functions.messages.SendMessageRequest(types.InputPeerUser(peer, -1234), text)
        bytes(request)
        self.sends.append((peer, request.message, request.random_id))
        self.at_send.append(json.loads(self.path.read_text(encoding='utf-8')))
        if self.send_error:
            raise self.send_error


class AIOutbox(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / 'outbox.json'
        # The apps ship a pruned core: delivery reaches `interface_windows` through the shim the mobile core installs.
        previous = sys.modules.get(WINDOW_SHIM)
        self.addCleanup(lambda: sys.modules.__setitem__(WINDOW_SHIM, previous) if previous is not None
                        else sys.modules.pop(WINDOW_SHIM, None))
        _install_window_shim(SimpleNamespace(local_message=lambda account, peer, message: None))
        self.open_queue()
        self.addAsyncCleanup(self.close_queue)

    def open_queue(self):
        # Both accounts start disconnected, and the foreground one need not own the pending message.
        self.services = {name: SimpleNamespace(backend=None) for name in ('one', 'two')}
        accounts = SimpleNamespace(current='two', root=self.path.parent, entries=self.services,
                                   services=self.services, service=self.services.__getitem__)
        core = SimpleNamespace(loop=asyncio.get_running_loop(), accounts=accounts)
        self.host = _OutboxHost(core)
        self.box = core.outbox = MobileOutbox(self.host)

    async def close_queue(self):
        self.host.closed = True
        if self.box.timer is not None:
            self.host.root.after_cancel(self.box.timer)
        await self.host.worker.close()

    async def restart(self):
        await self.close_queue()
        self.open_queue()

    def queue(self, text, style, account='one'):
        item = self.box.add(Pending(account, 42, text=text, ai_style=style))
        random_id, = item.random_ids
        return random_id

    async def drain(self):
        # Completion callbacks can immediately dispatch the next message in the same chat.
        async def idle():
            while self.host.worker.tasks:
                await asyncio.wait(tuple(self.host.worker.tasks))
        await asyncio.wait_for(idle(), 5)
        self.assertFalse(self.box.inflight)

    async def connect(self, backend, account='one'):
        self.services[account].backend = backend
        self.box.online(account)
        await self.drain()

    async def test_offline_restart_then_connection_loss_during_ai_preserves_chat_order(self):
        first = self.queue('Hola', translation())
        accepted = self.queue('Ya aceptado', {'applied': True})
        plain = self.queue('Sin estilo', None)
        self.assertFalse(self.box.inflight)
        self.assertTrue(self.path.is_file())
        await self.restart()
        self.assertEqual([it.random_ids for it in self.box.items], [[first], [accepted], [plain]])
        self.assertEqual([it.ai_style for it in self.box.items], [translation(), {'applied': True}, None])
        backend = LocalBackend(self.path, ConnectionError('offline'), 'Hallo')
        await self.connect(backend)
        self.assertEqual(backend.sends, [])
        self.assertEqual(backend.compositions, [('Hola', 'af')])
        self.assertEqual([(it.text, it.state, it.attempts) for it in self.box.items], [
            ('Hola', 'waiting', 1), ('Ya aceptado', 'waiting', 0), ('Sin estilo', 'waiting', 0)])
        self.assertEqual(self.box.items[0].ai_style, translation())
        self.box.online('one')
        await self.drain()
        self.assertEqual(backend.compositions, [('Hola', 'af'), ('Hola', 'af')])
        self.assertEqual(backend.sends, [(42, 'Hallo', first), (42, 'Ya aceptado', accepted), (42, 'Sin estilo', plain)])
        self.assertFalse(self.box.items)
        self.assertFalse(self.path.exists())

    async def test_send_timeout_and_restart_reuse_durable_rewrite_and_random_id(self):
        reserved = self.queue('Hola', translation())
        original = LocalBackend(self.path, 'Hallo 👋')
        original.send_error = TimeoutError()
        await self.connect(original)
        self.assertEqual(original.compositions, [('Hola', 'af')])
        self.assertEqual(original.sends, [(42, 'Hallo 👋', reserved)])
        # Check the on-disk checkpoint *before* the transport failure handler could have saved it.
        record, = original.at_send[0]
        self.assertEqual((record['text'], record['ai_style'], record['random_ids']),
                         ('Hallo 👋', {'applied': True}, [reserved]))
        await self.restart()
        pending, = self.box.items
        self.assertEqual((pending.state, pending.text, pending.ai_style), ('waiting', 'Hallo 👋', {'applied': True}))
        retry = LocalBackend(self.path)
        await self.connect(retry)
        self.assertFalse(retry.compositions)
        self.assertEqual(retry.sends, original.sends)
        self.assertFalse(self.box.items)

    async def test_invalid_result_never_posts_original_and_requires_manual_retry_after_restart(self):
        reserved = self.queue('Hola', translation())
        invalid = LocalBackend(self.path, '  ')
        await self.connect(invalid)
        self.assertEqual(invalid.compositions, [('Hola', 'af')])
        self.assertFalse(invalid.sends)
        await self.restart()
        failed, = self.box.items
        self.assertEqual((failed.state, failed.text, failed.ai_style), ('failed', 'Hola', translation()))
        self.assertTrue(failed.error)
        retry = LocalBackend(self.path, 'Hallo')
        await self.connect(retry)
        self.assertFalse(retry.compositions)
        self.assertFalse(retry.sends)
        self.box.retry(failed)
        await self.drain()
        self.assertEqual(retry.compositions, [('Hola', 'af')])
        self.assertEqual(retry.sends, [(42, 'Hallo', reserved)])
        self.assertFalse(self.box.items)

    async def test_backend_replaced_during_composition_discards_stale_result(self):
        reserved = self.queue('Hola', translation())
        response = asyncio.get_running_loop().create_future()
        old = LocalBackend(self.path, response)
        self.services['one'].backend = old
        self.box.online('one')
        await asyncio.wait_for(old.started.wait(), 5)
        self.assertEqual(self.box.items[0].state, 'sending')
        new = LocalBackend(self.path, 'Hallo')
        self.services['one'].backend = new
        response.set_result('Stale')
        await self.drain()
        self.assertFalse(old.sends)
        self.assertFalse(new.sends)
        pending, = self.box.items
        self.assertEqual((pending.state, pending.text, pending.ai_style), ('waiting', 'Hola', translation()))
        self.box.online('one')
        await self.drain()
        self.assertEqual(new.compositions, [('Hola', 'af')])
        self.assertEqual(new.sends, [(42, 'Hallo', reserved)])

    async def test_same_peer_on_another_account_uses_its_own_queue_and_transport(self):
        first = self.queue('Hola', translation())
        second = self.queue('Otro', None, account='two')
        active = LocalBackend(self.path)
        await self.connect(active, 'two')
        self.assertEqual(active.sends, [(42, 'Otro', second)])
        self.assertFalse(active.compositions)
        pending, = self.box.items
        self.assertEqual((pending.account, pending.random_ids), ('one', [first]))
        background = LocalBackend(self.path, 'Hallo')
        await self.connect(background)
        self.assertEqual(background.compositions, [('Hola', 'af')])
        self.assertEqual(background.sends, [(42, 'Hallo', first)])
        self.assertFalse(self.box.items)

    async def test_disk_full_blocks_delivery_until_the_rewrite_is_durable(self):
        reserved = self.queue('Hola', translation())
        backend = LocalBackend(self.path, 'Hallo')
        save = self.box.save

        def no_space(*, require_persistence=False):
            if require_persistence:
                raise OSError('disk full')

        self.box.save = no_space
        await self.connect(backend)
        self.assertFalse(backend.sends)
        self.assertEqual(self.box.items[0].state, 'waiting')
        self.box.online('one')
        await self.drain()
        self.assertFalse(backend.sends)
        self.box.save = save
        self.box.online('one')
        await self.drain()
        self.assertEqual(backend.compositions, [('Hola', 'af')])
        self.assertEqual(backend.sends, [(42, 'Hallo', reserved)])
        self.assertEqual(backend.at_send[0][0]['text'], 'Hallo')
