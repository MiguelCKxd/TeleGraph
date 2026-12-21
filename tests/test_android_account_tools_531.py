"""Business schedule, address validation and the Android client's transport."""
from pathlib import Path
import asyncio
import tempfile
import unittest

from tools import native_clients as native


class AndroidAccountToolsTests(unittest.IsolatedAsyncioTestCase):
    @unittest.skipUnless(native.kotlin_toolchain(), 'Requires Kotlin')
    async def test_business_over_midnight_and_location(self):
        java = native.kotlin_toolchain()[0]
        source = Path(__file__).parents[1] / 'native/android/App/TGAccountModels.kt'
        code = '''
package org.tgas.nativeui
import org.json.JSONArray
import kotlinx.coroutines.runBlocking

fun main(args: Array<String>) = runBlocking {
    val allDays = tgBusinessWeek(JSONArray("[[0,10080]]"))
    check(allDays.size == 7 && allDays.all { it.valid && it.start == 0 && it.end == 1440 })
    val week = tgBusinessWeek(JSONArray("[[540,1020],[10020,10140]]"))
    check(week == listOf(TGBusinessShift(0, 0, 60), TGBusinessShift(0, 540, 1020), TGBusinessShift(6, 1380, 1440)))
    check(tgBusinessRanges(listOf(TGBusinessShift(6, 1380, 120), week[1])).toString() == "[[540,1020],[10020,10200]]")
    check(tgBusinessRanges(emptyList()).length() == 0)
    check(runCatching { tgBusinessWeek(JSONArray("[[-1,1020]]")) }.isFailure)
    check(runCatching { tgBusinessWeek(JSONArray("[[360,11521]]")) }.isFailure)
    check(runCatching { tgBusinessRanges(listOf(TGBusinessShift(0, 30, 30))) }.isFailure)
    val noLocation = TGBusinessPlace("", "", "")
    check(noLocation.valid)
    val address = noLocation.copy(address = "Plaza Mayor")
    check(address.valid && !address.copy(latitude = "42").valid)
    val coordinates = address.copy(latitude = "40,2", longitude = "-2.25")
    check(coordinates.valid && coordinates.lat == 40.2 && coordinates.lon == -2.25)
    check(!coordinates.copy(address = " ").valid)
    check(!coordinates.copy(address = "x".repeat(97)).valid)
    val limit = coordinates.copy(address = "  " + "📍".repeat(96) + "  ")
    check(limit.valid && limit.addressLength == 96)
    check(!limit.copy(address = "📍".repeat(97)).valid)
    check(!coordinates.copy(latitude = "NaN").valid && !coordinates.copy(longitude = "Infinity").valid)
    check(!coordinates.copy(latitude = "-91").valid && !coordinates.copy(longitude = "181").valid)
    check(coordinates.copy(latitude = "90", longitude = "-180").valid)
    val client = TGClient(args.single().toInt(), "synthetic")
    for (name in listOf("tone_change", "poll_votes", "business_hours", "business_location")) {
        check(runCatching { client.call(name, emptyMap()) }.exceptionOrNull() is TGClientError.Reconnecting)
    }
}
'''
        with tempfile.TemporaryDirectory() as work:
            runner = Path(work) / 'AndroidAccount.kt'
            runner.write_text(code, encoding='utf-8')
            classes = await asyncio.to_thread(native.build_kotlin, Path(work) / 'classes', (source, runner))
            seen = []

            async def lost_reply(reader, writer):
                # The core accepted a complete request but restarted before replying.
                headers = await reader.readuntil(b'\r\n\r\n')
                await reader.readexactly(2)  # empty JSON object
                seen.append(headers.split()[1].decode().removeprefix('/api/'))
                writer.close()

            async with await asyncio.start_server(lost_reply, '127.0.0.1', 0) as server:
                port = str(server.sockets[0].getsockname()[1])
                process = await asyncio.create_subprocess_exec(java, '-cp', classes, 'org.tgas.nativeui.AndroidAccountKt', port)
                try:
                    self.assertEqual(await asyncio.wait_for(process.wait(), 12), 0)
                finally:
                    if process.returncode is None:
                        process.kill()
                        await process.wait()
            self.assertEqual(seen, ['tone_change', 'poll_votes', 'business_hours', 'business_location'])
