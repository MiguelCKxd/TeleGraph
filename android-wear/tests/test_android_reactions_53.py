"""Run the actual Android visibility filter with a synthetic reverse-layout viewport."""
from pathlib import Path
import subprocess
import tempfile
import unittest

from tools import native_clients as native


class ReactionVisibilityTests(unittest.TestCase):
    @unittest.skipUnless(native.kotlin_toolchain(), 'Requires Kotlin')
    def test_reverse_layout_and_album_reactions(self):
        java, compiler, libs = native.kotlin_toolchain()
        source = (Path(__file__).parents[1] / 'native/android/App/TGUnreadReactions.kt').read_text()
        checks = source[source.index('internal fun tgReactionVisible'):source.index('/** The button')]
        code = '''
class TGMessage(val id: Long, val unseenReaction: Boolean = true, val albumItems: List<TGMessage> = emptyList())
sealed interface TGChatLine { class Message(val message: TGMessage): TGChatLine }
class TGChatLines(val rows: List<TGMessage>) {
    val size = rows.size
    fun key(index: Int) = "m" + rows[index].id
    operator fun get(index: Int): TGChatLine = TGChatLine.Message(rows[index])
}
class Item(val index: Int, val key: String, val offset: Int, val size: Int)
class Layout(val visibleItemsInfo: List<Item>, val viewportStartOffset: Int = 0, val viewportEndOffset: Int = 360)
class LazyListState(val layoutInfo: Layout, var isScrollInProgress: Boolean = false)
''' + checks + '''
fun main() {
    check(!tgUnreadNeedsRow(213, 400, 90))
    check(!tgUnreadNeedsRow(213, 213, 0))
    check(tgUnreadNeedsRow(213, 212, 0))
    check(tgUnreadNeedsRow(213, 250, 70))
    check(tgUnreadNeedsRow(99, 65, 0))
    val list = LazyListState(Layout(listOf(Item(0,"m1",-20,60), Item(1,"m2",40,50), Item(2,"m3",90,130),
        Item(3,"m6",220,40), Item(4,"m7",260,90), Item(5,"m8",350,90))))
    val rows = TGChatLines(listOf(TGMessage(1), TGMessage(2), TGMessage(3, false,
        listOf(TGMessage(3, false),TGMessage(4),TGMessage(5))),TGMessage(6,false),TGMessage(7),TGMessage(8)))
    check(visiblePending(list, rows, 56, 70) == listOf(2L,4L,5L))
    check(visiblePending(list, rows, 56, 0) == listOf(2L,4L,5L,7L))
    check(visiblePending(list, rows, 56, 0, 5) == listOf(5L))
    check(visiblePending(list, rows, 56, 0, 1).isEmpty())
    check(visiblePending(list, TGChatLines(listOf(TGMessage(9),TGMessage(10))), 56, 0).isEmpty())
    list.isScrollInProgress = true
    check(visiblePending(list, rows, 56, 0).isEmpty())
}
'''
        with tempfile.TemporaryDirectory() as work:
            runner = Path(work) / 'Visibility.kt'
            runner.write_text(code)
            subprocess.run([java, '-cp', compiler, 'org.jetbrains.kotlin.cli.jvm.K2JVMCompiler',
                            '-no-stdlib', '-no-reflect', '-classpath', libs, '-d', work, str(runner)], check=True)
            subprocess.run([java, '-cp', work + ':' + libs, 'VisibilityKt'], check=True)
