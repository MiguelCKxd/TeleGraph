"""Cancellation can arrive before Android dispatches the first line of the export."""
from pathlib import Path
import subprocess
import tempfile
import unittest

from tools import native_clients as native


class ExportLifecycle(unittest.TestCase):
    @unittest.skipUnless(native.kotlin_toolchain(), 'Requires Kotlin')
    def test_cancel_before_dispatch_releases_outbox(self):
        java, compiler, libs = native.kotlin_toolchain()
        source = (Path(__file__).parents[1] / 'native/android/App/TGMediaExport.kt').read_text()
        # Exercise the production job lifecycle with a controlled dispatcher and no codec or Activity.
        job = source[source.index('class TGMediaExport'):source.index('        private fun dimensions')]
        job = job.replace('Dispatchers.Main', 'queue')
        program = '''
import kotlinx.coroutines.*
import kotlin.coroutines.CoroutineContext

object queue : CoroutineDispatcher() {
    val tasks = ArrayDeque<Runnable>()
    override fun dispatch(context: CoroutineContext, block: Runnable) { tasks.add(block) }
}
class Context { val applicationContext get() = this }
fun dimensions(source: String, limit: Int): Pair<Int, Int>? = error("Ran a cancelled job")
fun transfer(c: Context, s: String, t: String, size: Pair<Int, Int>) = Unit
''' + job + '''
    }
}
fun main() {
    val job = TGMediaExport.start(Context(), "in", "out", 720)
    job.cancel()
    while (queue.tasks.isNotEmpty()) queue.tasks.removeFirst().run()
    check(job.stateCode == -1) { "Outbox still waiting: " + job.stateCode }
}
'''
        with tempfile.TemporaryDirectory() as work:
            runner = Path(work) / 'Export.kt'
            runner.write_text(program)
            subprocess.run([java, '-cp', compiler, 'org.jetbrains.kotlin.cli.jvm.K2JVMCompiler',
                            '-no-stdlib', '-no-reflect', '-classpath', libs, '-d', work, str(runner)], check=True)
            subprocess.run([java, '-cp', work + ':' + libs, 'ExportKt'], check=True, timeout=15)
