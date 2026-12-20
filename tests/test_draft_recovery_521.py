"""Losing the local bridge during close must preserve only a draft in its owning session."""
import asyncio
from pathlib import Path
import tempfile
import unittest

from tg_ascii_mobile.server import Server

try:
    from . import test_native_store_40 as fixture
except ImportError:  # unittest discover -s tests
    import test_native_store_40 as fixture


KOTLIN = r"""
import kotlinx.coroutines.*
import kotlinx.coroutines.flow.first
import org.tgas.nativeui.*

fun main(args: Array<String>) = runBlocking {
    val scope = CoroutineScope(coroutineContext + SupervisorJob())
    val client = TGClient(args[0].toInt(), "first")
    val store = TGStore(client, scope)
    val chat = store.conversation
    suspend fun open() {
        chat.open(201)
        chat.state.first { it.peer == 201L && !it.loading && it.messages.isNotEmpty() }
    }
    try {
        withTimeout(12_000) {
            store.start()
            store.state.first { it.started && it.account == "account" }
            open()
            chat.edited("Última versión 🚀")
            chat.close()
            client.call("await_draft", emptyMap())
            store.reconnect(args[1].toInt(), "second")
            store.state.first { it.version == "second" }
            client.call("release_draft", emptyMap())
            open()
            check(chat.state.value.composerText == "Última versión 🚀")
            chat.edited("")
            chat.close()
            open()
            check(chat.state.value.composerText.isEmpty())
            store.synchronize(reconnecting = true)
            chat.close()
            open()
            check(chat.state.value.composerText.isEmpty())
        }
    } finally { store.stop(); scope.cancel() }
}
"""


class DraftRecovery521(unittest.IsolatedAsyncioTestCase):
    @unittest.skipUnless(fixture.native.kotlin_toolchain(), 'Kotlin compiler not in the Gradle cache')
    async def test_close_switch_port_and_clear_without_sending(self):
        old, new = fixture.preview.PreviewCore('first'), fixture.preview.PreviewCore('second')
        old.command('ready')
        new.command('ready')
        writing, release = asyncio.Event(), asyncio.Event()
        previous, current = old.call, new.call
        recorded = []

        async def first(name, values):
            if name == 'draft':
                writing.set()
                await release.wait()
                return True  # Late answer from a server no longer in use.
            if name == 'await_draft':
                await writing.wait()
                return True
            return await previous(name, values)

        async def second(name, values):
            if name == 'release_draft':
                release.set()
                return True
            if name == 'state':
                return dict(await current(name, values), version='second')
            if name == 'draft' or name.startswith('send'):
                recorded.append((name, values.get('account'), values.get('peer'), values.get('text')))
            return await current(name, values)

        old.call, new.call = first, second
        servers = Server(old), Server(new)
        with tempfile.TemporaryDirectory() as folder:
            classpath = await fixture.AndroidStore().compile_store(Path(folder), KOTLIN)
            try:
                ports = [str(await server.start()) for server in servers]
                process = await asyncio.create_subprocess_exec(
                    fixture.native.kotlin_toolchain()[0], '-cp', classpath, 'MainKt', *ports,
                    stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
                _, errors = await asyncio.wait_for(process.communicate(), 22)
            finally:
                release.set()
                for server in servers:
                    server.server.close()
        self.assertEqual(process.returncode, 0, errors.decode())
        self.assertEqual(recorded, [('draft', 'account', 201, 'Última versión 🚀'), ('draft', 'account', 201, '')])
