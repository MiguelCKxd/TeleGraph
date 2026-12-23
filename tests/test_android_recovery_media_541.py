"""Ejecuta fragmentos Kotlin del cliente. El códec, el selector y Compose se sustituyen por dobles."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from tools import native_clients as native

APP = Path(__file__).resolve().parents[1] / "native/android/App"


def part(src, start, end):
    return src[src.index(start):src.index(end, src.index(start))]


class AndroidRecoveryMedia(unittest.TestCase):
    @unittest.skipUnless(native.kotlin_toolchain(), "Kotlin not in Gradle cache")
    def test_story_and_image_boundaries(self):
        image = (APP / "TGImageCache.kt").read_text()
        media = (APP / "TGStoryMedia.kt").read_text()
        creator = (APP / "TGStoryCreator.kt").read_text()
        views = (APP / "TGStoriesViews.kt").read_text()
        # Copy the exact dispatcher transition used by the picker and its output helper.
        io = part(creator, "val item = ", "\n            s.receive(context, item)")
        output = part(media, "internal suspend fun tgStoryOutput", "internal fun Context.storyTemp") if "fun tgStoryOutput" in media else ""
        sample = part(image, "var sample = 1", "val decoded = BitmapFactory")
        reply = part(views[views.index("private fun TGStoryReply("):], "val send: () -> Unit", "// 5.1: the keyboard")
        code = r"""
import kotlinx.coroutines.*
import java.io.File
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit

data class Bounds(val outWidth: Int, val outHeight: Int)
data class TGStorySource(val file: File)
class MockStory(val id: Long)
class Stories {
    val state get() = this
    val value get() = this
    val currentStory = MockStory(71)
    val currentGroup get() = this
    val peer = 13L
    val viewing = true
    val closing = false
    val hit = CompletableDeferred<Unit>()
    val finish = CompletableDeferred<Boolean>()
    suspend fun reply(text: String): Boolean { hit.complete(Unit); return finish.await() }
}
class Focus { var clears = 0; fun clearFocus() { clears++ } }
val ready = CompletableDeferred<Unit>()
val release = CountDownLatch(1)
fun tgStoryImport(context: File, uri: String): TGStorySource {
    context.writeText("fake")
    ready.complete(Unit)
    check(release.await(5, TimeUnit.SECONDS))
    return TGStorySource(context)
}
""" + output + r"""
fun decoded(bounds: Bounds, maxSide: Int): Long? = runCatching {
    """ + sample + r"""
    ((bounds.outWidth.toLong()+sample-1)/sample) * ((bounds.outHeight.toLong()+sample-1)/sample)
}.getOrThrow()

fun main(args: Array<String>) = runBlocking {
    val context = File(args[0], "synthetic.jpg")
    val uri = "fixture"
    val job = launch {
        """ + io + r"""
        error("result delivered after cancellation")
    }
    ready.await()
    job.cancel()
    release.countDown()
    job.join()
    val clean = !context.exists()
    println("temporary-clean=$clean")
    val story = 71L
    val stories = Stories()
    val store = this
    val focus = Focus()
    var reply = "sent"
    var sending = false
    """ + reply + r"""
    send()
    stories.hit.await()
    reply = "next"
    stories.finish.complete(true)
    yield()
    val kept = !sending && reply == "next" && focus.clears == 0
    println("kept-reply=$kept")
    val pixels = decoded(Bounds(5119,5119),2560)!!
    println("pixels=$pixels argb8888=" + pixels * 4)
    check(decoded(Bounds(0,512),2560) == null)
    check(decoded(Bounds(96,96),96) == 9216L)
    check(decoded(Bounds(1280,720),1280) == 921600L)
    var over = 0
    val sizes = listOf(1,63,96,256,720,1280,1920,2048,2560,4095,5119,5120,9999,65535,Int.MAX_VALUE)
    for (w in sizes) for (h in sizes) for (side in listOf(96, 480, 1280, 2048, 2560)) {
        if (decoded(Bounds(w,h),side)!! > 8388608) over++
    }
    println("grid=1125 above-limit=$over")
    check(clean && kept && over == 0 && pixels <= 8388608)
}
"""
        java, compiler, libs = native.kotlin_toolchain()
        with tempfile.TemporaryDirectory() as work:
            runner = Path(work) / "Probe.kt"
            runner.write_text(code)
            subprocess.run([java, "-XX:ActiveProcessorCount=2", "-cp", compiler,
                            "org.jetbrains.kotlin.cli.jvm.K2JVMCompiler", "-no-stdlib", "-no-reflect",
                            "-classpath", libs, "-d", work, str(runner)], check=True)
            subprocess.run([java, "-cp", work + os.pathsep + libs, "ProbeKt", work], check=True, timeout=15)

    def test_story_viewer_and_folder_effects(self):
        images = (APP / "TGImageCache.kt").read_text()
        viewer = (APP / "TGStoriesViews.kt").read_text()
        tabs = (APP / "TGChatList.kt").read_text()
        self.assertIn("TGStoryPictures.cache", images)
        self.assertIn("maxSide = 2560, fit = true", viewer)
        self.assertIn("key(story.id, LocalTGResourceKey.current)", viewer)
        self.assertIn("it.locked || it.verifying || it.stage != TGStage.READY", viewer)
        self.assertIn("if (!resumed()) continue", viewer)
        self.assertIn("LaunchedEffect(player, stopped)", viewer)
        self.assertIn("lifecycle?.removeObserver(observer)", viewer)
        self.assertIn("LaunchedEffect(page, target, theme.reduceMotion)", tabs)
        self.assertIn("if (theme.reduceMotion) scroll.scrollTo(target)", tabs)
