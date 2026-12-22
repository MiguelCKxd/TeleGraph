"""4.0: the Swift and Kotlin clients against the real local server (server.py) and a synthetic core.

No account, no network beyond 127.0.0.1. Each client is built as a small command-line program
(tools/native_clients.py) that makes calls, provokes errors, reads one event and prints a JSON
report. Skipped where the compiler is missing."""
import asyncio
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from uuid import uuid4

from tg_ascii_mobile.server import Server

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('native_clients', ROOT / 'tools' / 'native_clients.py')
native = importlib.util.module_from_spec(spec)
spec.loader.exec_module(native)

EVENT = {'peer': -1001234567890123, 'text': 'hola ñ ✓'}
SWIFT_MAIN = r'''
import Foundation
let arguments = CommandLine.arguments
let port = Int(arguments[1])!
let client = TGClient(port: port, token: arguments[2])
var report: [String: JSONValue] = [:]
report["echo"] = try await client.call("echo", ["peer": 123456789012345, "text": "hola ñ ✓", "flag": true, "items": [1, nil]])
report["state"] = try await client.state(locale: "es")
do { _ = try await client.call("fail", [:]) } catch let error as TGClientError { report["fail"] = .string(error.errorDescription ?? "") }
do { _ = try await client.call("missing", [:]) } catch TGClientError.refused(let status) { report["missing"] = .number(Double(status)) }
do { _ = try await TGClient(port: port, token: "wrong").call("echo", [:]) } catch TGClientError.refused(let status) { report["bad_token"] = .number(Double(status)) }
let pending = Task { try await client.call("hold", [:]) }
_ = try await client.call("hold_started", [:])
pending.cancel()
do {
    _ = try await pending.value
    report["cancelled"] = false
} catch is CancellationError {
    report["cancelled"] = true
}
report["reconnecting_has_text"] = .bool(!(TGClientError.reconnecting.errorDescription ?? "").isEmpty)
Task { _ = try? await client.call("push", [:]) }
for await event in client.events() {
    report["event"] = ["type": .string(event.type), "data": event.data, "account": event.account.map { .string($0) } ?? .null]
    break
}
print(String(decoding: try JSONEncoder().encode(JSONValue.object(report)), as: UTF8.self))
exit(0)
'''
KOTLIN_MAIN = r'''
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.launch
import kotlinx.coroutines.runBlocking
import org.json.JSONObject
import org.tgas.nativeui.*

fun main(arguments: Array<String>): Unit = runBlocking {
    val port = arguments[0].toInt()
    val client = TGClient(port, arguments[1])
    val report = JSONObject()
    if (arguments.getOrNull(2) == "burst") {
        var count = 0
        var locked = false
        var unicode = false
        client.events().first { event ->
            if (event.type == "history") unicode = (event.data as JSONObject).optString("text") ==
                "A\u0085B\u2028C\u2029🥝\r\n" + "x".repeat(90_000)
            if (event.type == "message" && ++count == 1) delay(150)  // UI busy while the stream fills
            if (event.type == "lock") locked = event.data == true
            event.type == "reconnected"
        }
        println(JSONObject().put("count", count).put("locked", locked).put("unicode", unicode))
        System.out.flush()
        Runtime.getRuntime().halt(0)
    }
    report.put("echo", client.call("echo", params("peer" to 123456789012345L, "text" to "hola ñ ✓", "flag" to true,
        "items" to listOf(1, null), "skip" to Unset)))
    report.put("state", client.api.state(locale = "es"))
    try { client.call("fail", emptyMap()) } catch (error: TGClientError.Core) { report.put("fail", error.message) }
    try { client.call("missing", emptyMap()) } catch (error: TGClientError.Refused) { report.put("missing", error.status) }
    try { TGClient(port, "wrong").call("echo", emptyMap()) } catch (error: TGClientError.Refused) { report.put("bad_token", error.status) }
    val pusher = launch(Dispatchers.IO) { client.call("push", emptyMap()) }
    val event = client.events().first()
    report.put("event", JSONObject().put("type", event.type).put("data", event.data).put("account", event.account ?: JSONObject.NULL))
    pusher.join()
    println(report.toString())
    System.out.flush()
    Runtime.getRuntime().halt(0)  // the events flow's blocking read would keep runBlocking alive
}
'''


class SyntheticCore:
    def __init__(self):
        self.token = uuid4().hex
        self.account = 'qa'
        self.locked = False
        self.stage = 'ready'
        self.subscribers = set()
        self.holding = asyncio.Event()

    async def call(self, name, params):
        if name in ('echo', 'state'):
            return params
        if name == 'fail':
            raise ValueError('Mensaje no válido.')
        if name == 'hold':
            self.holding.set()
            await asyncio.sleep(10)
            return True
        if name == 'hold_started':
            await self.holding.wait()
            return True
        if name == 'push':
            while not self.subscribers:
                await asyncio.sleep(.02)
            for queue in tuple(self.subscribers):
                queue.put_nowait(json.dumps({'type': 'messages', 'data': EVENT, 'account': self.account}, ensure_ascii=False))
            return True
        raise LookupError(name)


class NativeClients(unittest.IsolatedAsyncioTestCase):
    async def run_client(self, command):
        core = SyntheticCore()
        server = Server(core)
        port = await server.start()
        try:
            process = await asyncio.create_subprocess_exec(*command(port, core.token), stdout=asyncio.subprocess.PIPE,
                                                           stderr=asyncio.subprocess.PIPE)
            out, err = await asyncio.wait_for(process.communicate(), 60)
        finally:
            server.server.close()
        self.assertEqual(process.returncode, 0, err.decode())
        return json.loads(out.decode().strip().splitlines()[-1])

    def check(self, report):
        self.assertEqual(report['echo'], {'peer': 123456789012345, 'text': 'hola ñ ✓', 'flag': True, 'items': [1, None]})
        self.assertEqual(report['state'], {'locale': 'es'})  # optional parameters left out are not sent
        self.assertEqual(report['fail'], 'Mensaje no válido.')
        self.assertEqual(report['missing'], 404)
        self.assertEqual(report['bad_token'], 403)
        self.assertEqual(report['event'], {'type': 'messages', 'data': EVENT, 'account': 'qa'})

    @unittest.skipUnless(native.swift_available(), 'swiftc not available')
    async def test_swift_client(self):
        with tempfile.TemporaryDirectory() as folder:
            main = Path(folder) / 'main.swift'
            main.write_text(SWIFT_MAIN, 'utf-8')
            program = await asyncio.to_thread(native.build_swift, Path(folder) / 'client', (main,))
            report = await self.run_client(lambda port, token: (str(program), str(port), token))
            self.check(report)
            self.assertIs(report['cancelled'], True)
            self.assertIs(report['reconnecting_has_text'], True)

    @unittest.skipUnless(native.kotlin_toolchain(), 'Kotlin compiler not in the Gradle cache')
    async def test_kotlin_client(self):
        with tempfile.TemporaryDirectory() as folder:
            main = Path(folder) / 'Main.kt'
            main.write_text(KOTLIN_MAIN, 'utf-8')
            classpath = await asyncio.to_thread(native.build_kotlin, Path(folder) / 'classes', (main,))
            java = native.kotlin_toolchain()[0]
            self.check(await self.run_client(lambda port, token: (java, '-cp', classpath, 'MainKt', str(port), token)))
            await self.check_android_burst(java, classpath)

    async def check_android_burst(self, java, classpath):
        """A stalled consumer must receive the lock after a burst, then resync after a dropped stream."""
        connections = []

        async def events(reader, writer):
            try:
                await reader.readuntil(b'\r\n\r\n')
                connections.append(asyncio.get_running_loop().time())
                writer.write(b'HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nConnection: close\r\n\r\n')
                if len(connections) == 1:
                    writer.write(b'data: {"type":"message","data":1}\n\n' * 180)
                    history = {'type':'history', 'data':{'text':'A\u0085B\u2028C\u2029🥝\r\n' + 'x'*90_000}}
                    writer.write(b'data: ' + json.dumps(history, ensure_ascii=False).encode() + b'\r\n\r\n')
                    writer.write(b'data: {"type":"lock","data":true}\r\n\r\n')
                await writer.drain()
            finally:
                writer.close()

        async with await asyncio.start_server(events, "127.0.0.1", 0) as server:
            port = server.sockets[0].getsockname()[1]
            process = await asyncio.create_subprocess_exec(java, '-cp', classpath, 'MainKt', str(port), 'qa', 'burst',
                                                            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
            try:
                out, err = await asyncio.wait_for(process.communicate(), 15)
            finally:
                if process.returncode is None:
                    process.kill()
                    await process.wait()
        self.assertEqual(process.returncode, 0, err.decode())
        self.assertEqual(json.loads(out), {"count": 180, "locked": True, "unicode": True})


if __name__ == '__main__':
    unittest.main()
