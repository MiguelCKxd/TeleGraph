"""Loopback only. The first request reaches the fake queue but its reply never arrives."""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

from tools import native_clients as native


@unittest.skipUnless(native.kotlin_toolchain(), 'Requires Kotlin')
class AndroidDelivery(unittest.TestCase):
    def test_ambiguous_post_is_not_sent_twice_and_read_can_retry(self):
        java, compiler, libs = native.kotlin_toolchain()
        android = Path(__file__).resolve().parents[1] / 'native/android'
        program = r'''
package org.tgas.nativeui
import com.sun.net.httpserver.HttpServer
import java.net.InetSocketAddress
import java.util.concurrent.ConcurrentHashMap
import kotlinx.coroutines.runBlocking

fun main() = runBlocking {
    val accepted = ConcurrentHashMap<String, Int>()
    val server = HttpServer.create(InetSocketAddress("127.0.0.1", 0), 0)
    server.createContext("/api/") { exchange ->
        try {
            val method = exchange.requestURI.path.substringAfterLast("/")
            check(exchange.requestBody.readBytes().isNotEmpty())
            if (accepted.merge(method, 1, Int::plus) != 1) {
                val ok = """{"ok":true,"result":true}""".toByteArray()
                exchange.sendResponseHeaders(200, ok.size.toLong())
                exchange.responseBody.use { it.write(ok) }
            }
        } finally { exchange.close() }
    }
    server.start()
    try {
        val client = TGClient(server.address.port, "fixture")
        val methods = listOf("send", "forward", "forward_many", "window_send", "story_reply",
            "send_article", "send_checklist", "send_contact", "send_files", "send_poll",
            "send_sticker", "send_video_note", "send_voice", "note_reminder", "report_peer",
            "react", "call_action", "group_call_action", "bot_button", "secret_start", "open", "close",
            "forum_open", "sticker_create", "delete_chat")
        val failed = methods.filter { method ->
            try {
                if (method == "send") client.api.send(peer = 7, text = "sample", account = "one")
                else client.call(method, emptyMap())
                false
            } catch (_: TGClientError.Reconnecting) { true }
        }
        check(client.call("chats", emptyMap()) == true && accepted["chats"] == 2)
        check(failed == methods && methods.all { accepted[it] == 1 }) { accepted.toSortedMap() }
    } finally { server.stop(0) }
}
'''
        with TemporaryDirectory() as work:
            runner = Path(work) / 'Delivery.kt'
            runner.write_text(program)
            subprocess.run([java, '-XX:ActiveProcessorCount=2', '-Xmx384m', '-cp', compiler,
                            'org.jetbrains.kotlin.cli.jvm.K2JVMCompiler', '-no-stdlib', '-no-reflect',
                            '-classpath', libs, '-d', work, str(android / 'TGClient.kt'),
                            str(android / 'generated/TGApi.kt'), str(runner)], check=True, timeout=100)
            subprocess.run([java, '-cp', work + os.pathsep + libs, 'org.tgas.nativeui.DeliveryKt'],
                           check=True, timeout=35)
