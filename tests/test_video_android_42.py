"""4.2: Android round-video timeline, interaction and delivery, without a camera or an account."""
import importlib.util
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / 'native/android/App'
spec = importlib.util.spec_from_file_location('native_clients', ROOT / 'tools/native_clients.py')
native = importlib.util.module_from_spec(spec)
spec.loader.exec_module(native)


class AndroidVideoNote(unittest.TestCase):
    def test_external_camera_asks_for_camera_only_and_handles_refusal(self):
        from types import SimpleNamespace
        from unittest.mock import Mock, patch
        from tg_ascii_mobile.app import TgAsciiMobile
        from tg_ascii_mobile import voice_native

        # The picker lives in the Python shell. No Android runtime or camera is used.
        app = SimpleNamespace(core=SimpleNamespace(locked=False),
                              loop=SimpleNamespace(call_soon_threadsafe=lambda fn: fn()))
        activity = Mock()
        modules = {name: Mock() for name in ('android', 'android.content', 'android.provider', 'java')}
        with patch.dict('sys.modules', modules):
            TgAsciiMobile.install_file_picker(app, activity)
            done = Mock()
            activity.checkSelfPermission.return_value = -1
            activity.hasWindowFocus.side_effect = [False, True]
            activity.shouldShowRequestPermissionRationale.return_value = True
            with patch.object(voice_native.threading, 'Thread', side_effect=lambda target, daemon: SimpleNamespace(start=target)), \
                    patch.object(voice_native.time, 'sleep'):
                app.core.native_picker('camera', done)
            activity.requestPermissions.assert_called_once_with(['android.permission.CAMERA'], 7303)
            done.assert_called_once_with([])
            activity.checkSelfPermission.return_value = 0
            allowed = Mock()
            voice_native.ask_android_permission(app, activity, 'android.permission.CAMERA', 7303, allowed)
            allowed.assert_called_once_with(True)
            self.assertEqual(activity.requestPermissions.call_count, 1)
            app.core.locked = True
            app.core.native_picker('video_camera', done)
            self.assertEqual(done.call_count, 2)

    @unittest.skipUnless(native.kotlin_toolchain(), 'Requires Kotlin')
    def test_camera_switch_trim_resume_and_clock_on_jvm(self):
        """Compare non-destructive clip offsets with cutting a flat sequence of milliseconds."""
        java, compiler, libs = native.kotlin_toolchain()
        with tempfile.TemporaryDirectory() as work:
            runner = Path(work) / 'VideoChecks.kt'
            runner.write_text(r'''
package org.tgas.nativeui
import java.io.File
import kotlin.random.Random

fun main() {
    val first = TGVideoClip(File("A"), true, 0, 3800)
    val next = TGVideoClip(File("B"), false, 0, 4200)
    val parts = listOf(first, next)
    check(parts.durationMs() == 8000L)
    val crop = parts.trimmed(1700, 4700)
    check(crop == listOf(first.copy(from = 1700), next.copy(until = 900)))
    check(crop.durationMs() == 3000L)
    check(crop.trimmed(2100, 3000) == listOf(next.copy(until = 900)))
    check(crop.trimmed(0, 2100) == listOf(first.copy(from = 1700)))
    check(crop.trimmed(2100, 2100).isEmpty())
    check((crop + next.copy(until = 60000)).trimmed(0, 63000).durationMs() == 60_000L)
    check(videoClock(3452) == "0:03,45" && videoClock(59999) == "0:59,99")
    check(videoClock(60000) == "1:00,00" && videoClock(61000, false) == "1:01")
    check(videoDrag(-80f, -3f) == TGVideoDrag.CANCEL)
    check(videoDrag(-5f, -75f) == TGVideoDrag.LOCK)
    check(videoDrag(-30f, -25f) == TGVideoDrag.HOLD)
    check(videoAngle(0f, -1f) == 0f && videoAngle(1f, 0f) == 0.25f)
    check(videoAngle(0f, 1f) == 0.5f && videoAngle(-1f, 0f) == 0.75f)

    val random = Random(42)
    var session = emptyList<TGVideoClip>()
    var expected = emptyList<Pair<Int, Long>>()
    repeat(200) { n ->
        val take = TGVideoClip(File("$n"), n % 2 == 0, 0, random.nextLong(300, 2400))
        val joined = session + take
        val plain = expected + (0 until take.length).map { n to it }
        val start = random.nextInt(plain.size - 299)
        val end = random.nextInt(start + 300, plain.size + 1)
        session = joined.trimmed(start.toLong(), end.toLong())
        expected = plain.subList(start, end)
        check(session.durationMs() == expected.size.toLong())
        val flattened = session.flatMap { clip ->
            val source = clip.file.name.toInt()
            check(clip.mirror == (source % 2 == 0))
            (clip.from until clip.until).map { source to it }
        }
        check(flattened == expected)
    }
}
''', encoding='utf-8')
            subprocess.run([java, '-cp', compiler, 'org.jetbrains.kotlin.cli.jvm.K2JVMCompiler',
                            '-no-stdlib', '-no-reflect', '-classpath', libs, '-d', work,
                            APP / 'TGVideoTimeline.kt', runner], check=True)
            subprocess.run([java, '-cp', f'{work}:{libs}', 'org.tgas.nativeui.VideoChecksKt'], check=True)

    def test_both_chat_screens_use_the_same_recorder_and_playback(self):
        for file in ('TGChatView.kt', 'TGModernChatView.kt'):
            view = (APP / file).read_text('utf-8')
            for symbol in ('TGVideoLayer(store, conversation)', 'TGVideoBar(store, chat)',
                           'TGVideoButton(store, conversation,', 'secret = chat.kind == "secret"',
                           'TGVideoNote(store, chat, message, menu, quickReact)', 'conversation.transcribe(message)',
                           'TGVoiceSheet(store, conversation,'):
                self.assertIn(symbol, view, file)
        playback = (APP / 'TGVideoPlayback.kt').read_text('utf-8')
        self.assertIn('audible = false, loop = true', playback)
        self.assertIn('audible = true, loop = false', playback)
        self.assertIn('TGVideoProgress(active)', playback)

    def test_camera_output_and_queue_contract(self):
        capture = (APP / 'TGVideoCapture.kt').read_text('utf-8')
        for piece in ('setDurationLimitMillis(remaining)', 'Presentation.LAYOUT_SCALE_TO_FIT_WITH_CROP',
                      'limitTrackEnds(encoded, temporary(), milliseconds)', 'MediaCodec.BUFFER_FLAG_END_OF_STREAM',
                      'MimeTypes.VIDEO_H264', 'setRemoveAudio(muted)', 'exportResult.width != VIDEO_NOTE_SIDE',
                      'exportResult.height != VIDEO_NOTE_SIDE', 'matches(store.conversation.state.value)',
                      'sendVideoNote(peer = origin.peer', 'threadRoot = origin.threadRoot',
                      'topicId = origin.topic?.id', 'replyTo = origin.replyTo', 'store.client.api.discardFiles'):
            self.assertIn(piece, capture)
        manifest = (APP.parent / 'Preview/AndroidManifest.xml').read_text('utf-8')
        for permission in ('CAMERA', 'RECORD_AUDIO'):
            self.assertIn(f'android.permission.{permission}', manifest)


if __name__ == '__main__':
    unittest.main()
