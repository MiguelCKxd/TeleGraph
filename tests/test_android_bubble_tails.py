"""Grouping decisions for the Android bubble outline, with the original Kotlin model helpers."""
from pathlib import Path
import importlib.util
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / 'native/android/App'
spec = importlib.util.spec_from_file_location('native_clients', ROOT / 'tools/native_clients.py')
native = importlib.util.module_from_spec(spec)
spec.loader.exec_module(native)


class AndroidBubbleTails(unittest.TestCase):
    @unittest.skipUnless(native.kotlin_toolchain(), 'Requires Kotlin')
    def test_runs_and_visual_boundaries(self):
        java, compiler, libs = native.kotlin_toolchain()
        source = (APP / 'TGBubbleTail.kt').read_text('utf-8')
        source = source[source.index('internal enum class TGBubbleGroup'):source.index('internal val TGTheme.tails')]
        model = (APP / 'TGChatView.kt').read_text('utf-8')
        day = model[model.index('internal fun tgLocalDay('):model.index('/** 5.1: when a row is the first of its day')]
        program = '''
data class TGMessage(val id: Long, val date: Long?, val out: Boolean = false, val senderId: Long? = 27,
    val sender: String = "A", val service: Boolean = false, val round: Boolean = false, val kind: String = "text",
    val keyboard: List<String> = emptyList(), val forwarded: String? = null, val forwardFrom: String? = null)
data class TGChat(val out: Boolean, val previewAuthor: String?, val previewMedia: String, val date: Long?)
data class TGPending(val senderId: Long?, val created: Long?)
sealed interface TGChatLine {
    class Message(val message: TGMessage): TGChatLine
    class Pending(val pending: TGPending): TGChatLine
}
class TGChatLines(vararg lines: TGChatLine) {
    val items = lines.reversed()
    val size = items.size
    operator fun get(i: Int) = items[i]
    fun isPending(i: Int) = this[i] is TGChatLine.Pending
}
''' + day + source + '''
fun main() {
    java.util.TimeZone.setDefault(java.util.TimeZone.getTimeZone("GMT+02:00"))
    val first = TGMessage(1, 1704106800L)
    val next = first.copy(id = 2, date = first.date!! + 599)
    check(tgJoinMessages(first, next, false))
    check(!tgJoinMessages(first, next.copy(date = first.date + 600), false))
    check(!tgJoinMessages(first.copy(date = 79199), next.copy(date = 79200), false))
    check(!tgJoinMessages(first.copy(date = null), next, false))
    check(!tgJoinMessages(first.copy(senderId = 29), next, false))
    check(!tgJoinMessages(first.copy(out = true), next, false))
    check(!tgJoinMessages(first.copy(keyboard = listOf("link")), next, false))
    check(tgJoinMessages(first, next.copy(keyboard = listOf("link")), false))
    check(!tgJoinMessages(first.copy(forwardFrom = "A"), next.copy(forwardFrom = "B"), true))
    check(tgJoinMessages(first, next.copy(kind = "sticker"), false))
    for (other in listOf(next.copy(kind = "round"), next.copy(round = true), next.copy(service = true), next.copy(kind = "expired"))) {
        check(!tgJoinMessages(first, other, false) && !tgJoinMessages(other, first, false))
    }
    val lines = TGChatLines(TGChatLine.Message(first), TGChatLine.Message(next), TGChatLine.Message(next.copy(id = 3)))
    fun run(i: Int, unread: Long? = null) = lines.bubbleGroup(i, lines[i], false, unread, true)
    check(run(2) == TGBubbleGroup.First && run(1) == TGBubbleGroup.Middle && run(0) == TGBubbleGroup.Last)
    check(run(2, 2) == TGBubbleGroup.Alone && run(1, 2) == TGBubbleGroup.First)
    val pending = TGChatLines(TGChatLine.Message(first.copy(out = true)), TGChatLine.Pending(TGPending(27, next.date)))
    check(pending.bubbleGroup(1, pending[1], false, null, false) == TGBubbleGroup.Alone)
    check(pending.bubbleGroup(1, pending[1], false, null, true) == TGBubbleGroup.First)
    check(pending.bubbleGroup(0, pending[0], false, null, true) == TGBubbleGroup.Last)
    val a = TGChat(false, "X", "", first.date)
    check(tgPreviewJoin(a, a.copy(date = next.date)))
    check(!tgPreviewJoin(a, a.copy(previewAuthor = "Y")) && !tgPreviewJoin(a, a.copy(previewMedia = "round")))
}
'''
        with tempfile.TemporaryDirectory() as work:
            runner = Path(work) / 'Run.kt'
            runner.write_text(program, encoding='utf-8')
            subprocess.run([java, '-XX:ActiveProcessorCount=2', '-cp', compiler, 'org.jetbrains.kotlin.cli.jvm.K2JVMCompiler',
                            '-no-stdlib', '-no-reflect', '-classpath', libs, '-d', work, runner], check=True)
            subprocess.run([java, '-cp', f'{work}:{libs}', 'RunKt'], check=True)
