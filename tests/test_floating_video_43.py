"""4.3: move an active video to a floating surface, with no network, accounts or device."""
import importlib.util
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
IOS = ROOT / 'native/ios/App'
ANDROID = ROOT / 'native/android/App'
spec = importlib.util.spec_from_file_location('native_clients', ROOT / 'tools/native_clients.py')
native = importlib.util.module_from_spec(spec)
spec.loader.exec_module(native)


def section(source, start, end):
    first = source.index(start)
    return source[first:source.index(end, first)]


class FloatingVideo(unittest.TestCase):
    @unittest.skipUnless(native.swift_available(), 'Requires Swift')
    def test_swift_reuse_pause_resume_switch_and_dock(self):
        # The real conversation's playback state with a deterministic clock in place of AVFoundation.
        chat = (IOS / 'TGChatView.swift').read_text()
        video = (IOS / 'TGVideoPlayback.swift').read_text()
        recorder = (IOS / 'TGVideoNote.swift').read_text()
        source = '''
import Foundation
import CoreGraphics
import Observation
enum TGAudioRoute { static func chat(playing: Bool, round: Bool) {} }
struct CMTime {
    static let zero = CMTime(seconds: 0)
    var seconds: Double
    var preferredTimescale: Int = 1000
}
enum Status { case readyToPlay, failed, paused, playing, waitingToPlayAtSpecifiedRate }
final class AVPlayerItem {
    var duration = CMTime(seconds: 30)
    var forwardPlaybackEndTime = CMTime.zero
    var status = Status.readyToPlay
}
final class AVPlayer {
    var currentItem: AVPlayerItem? = AVPlayerItem()
    var rate: Float = 1
    var isMuted = true
    var status = Status.readyToPlay
    var timeControlStatus = Status.paused
    var time = CMTime(seconds: 0)
    init(url: URL) {}
    func seek(to: CMTime) { time = to }
    func seek(to: CMTime, toleranceBefore: CMTime, toleranceAfter: CMTime) { time = to }
    func play() { rate = 1 }
    func playImmediately(atRate: Float) { rate = atRate }
    func pause() { rate = 0 }
    func currentTime() -> CMTime { time }
}
''' + section(recorder, 'struct TGNoteTrimDrag {', '@available(iOS 17.0, *)') + '''
final class Review {
    enum Phase { case reviewing, sending }
    var phase = Phase.reviewing
    var preview: AVPlayer? = AVPlayer(url: URL(fileURLWithPath: "/synthetic"))
    var start = 2.0, end = 5.0
    var playing = false, listening = false, muted = false
    var seekPosition: Double?
''' + section(recorder, '    func replay() {', '    func seek(_ value:') + '''
}
let cut = Review()
cut.replay()
precondition(cut.playing && !cut.listening && !cut.muted && cut.preview!.isMuted)
precondition(cut.preview!.time.seconds == 2 && cut.preview!.currentItem!.forwardPlaybackEndTime.seconds == 5)
cut.play()
precondition(cut.playing && cut.listening && !cut.muted && !cut.preview!.isMuted)
cut.play()
precondition(!cut.playing && cut.preview!.rate == 0)
cut.toggleMute()
precondition(cut.muted && !cut.listening && cut.preview!.isMuted)
cut.phase = .sending
cut.replay()
precondition(!cut.playing)

func drag(_ x: Double, _ delta: Double) -> ClosedRange<Double> {
    TGNoteTrimDrag(start: 2, end: 5, duration: 10, position: x, width: 300).moved(by: delta)
}
precondition(drag(60, -8) == 0...5 && drag(60, 9) == 4.5...5)
precondition(drag(150, -8) == 2...2.5 && drag(150, 9) == 2...10)
precondition(drag(90, -8) == 0...3 && drag(90, 2) == 4...7 && drag(90, 8) == 7...10)
precondition(TGNoteTrimDrag(start: 0, end: 0.1, duration: 0.1, position: 298, width: 300)
    .moved(by: -10) == 0...0.1)
precondition(TGNoteTrimDrag(start: 30, end: 30.5, duration: 60, position: 143, width: 300)
    .moved(by: -1) == 29...30.5)
precondition(TGNoteTrimDrag(start: 30, end: 30.5, duration: 60, position: 160, width: 300)
    .moved(by: 1) == 30...31.5)
''' + section(chat, '@MainActor @Observable\nfinal class TGChatAudio', '\n@available(iOS 17.0, *)\nstruct TGChatAudioScope') + section(
            video, 'struct TGNoteDock {', '@available(iOS 17.0, *)\nstruct TGFloatingNoteLayer') + '''
UserDefaults.standard.removeObject(forKey: "voice_rate")  // 5.1: the speed chosen is kept
let audio = TGChatAudio()
let first = TGChatAudio.Track(peer: 1, message: 17)
let second = TGChatAudio.Track(peer: 1, message: 18)
let path = URL(fileURLWithPath: "/synthetic")
audio.toggle(first, url: path, duration: 30, round: true)
let player = audio.player!
let key = audio.generation!
audio.seek(8)
audio.nextSpeed()
for _ in 1...500 {
    precondition(audio.floatingNote(inline: key) == nil)
    precondition(audio.floatingNote(inline: nil) === player)
}
precondition(player.currentTime().seconds == 8 && player.rate == 1.5)
audio.pauseOrResume()
precondition(audio.floatingNote(inline: nil) === player && player.rate == 0)
precondition(audio.floatingNote(inline: key) == nil)
precondition(audio.floatingNote(inline: nil) === player && player.currentTime().seconds == 8)
audio.pauseOrResume()
precondition(audio.floatingNote(inline: nil) === player && player.rate == 1.5)
audio.toggle(second, url: path, duration: 30, round: true)
precondition(player.rate == 0 && audio.player !== player)
precondition(audio.floatingNote(inline: key) === audio.player) // stale visibility from first
audio.finish(player.currentItem)
precondition(audio.playing)
audio.finish(audio.player!.currentItem)
precondition(audio.floatingNote(inline: nil) == nil)
audio.toggle(first, url: path, duration: 30) // voice message
precondition(audio.playing && audio.floatingNote(inline: nil) == nil)
audio.stop()
precondition(audio.player == nil && audio.floatingNote(inline: nil) == nil)
audio.toggle(second, url: path, duration: 90, song: "Song", canAddSong: true)
precondition(audio.canAddSong && audio.player?.rate == 1 && audio.rate == 1)
audio.nextSpeed()
precondition(audio.rate == 1)
audio.toggle(first, url: path, duration: 30)
precondition(!audio.canAddSong && audio.song == nil && audio.player?.rate == 1.5)
audio.stop()

var corner = TGNoteDock(right: true)
let chat = CGRect(x: 70, y: 120, width: 220, height: 330)
precondition(corner.centre(in: chat, translation: .zero) == CGPoint(x: 290, y: 120))
let travel = CGSize(width: -900, height: 800)
precondition(corner.centre(in: chat, translation: travel) == CGPoint(x: 70, y: 450))
corner.snap(in: chat, translation: travel)
precondition(!corner.right && corner.bottom)
let keyboard = CGRect(x: 70, y: 120, width: 170, height: 70)
precondition(corner.centre(in: keyboard, translation: .zero) == CGPoint(x: 70, y: 190))
corner.snap(in: keyboard, translation: CGSize(width: 100, height: -50))
precondition(corner.right && !corner.bottom)
'''
        with tempfile.TemporaryDirectory() as work:
            exe = Path(work) / 'video'
            subprocess.run(['swiftc', '-swift-version', '6', '-', '-o', exe], input=source, text=True, check=True)
            subprocess.run([exe], check=True)

    @unittest.skipUnless(native.kotlin_toolchain(), 'Requires Kotlin')
    def test_kotlin_visible_area_glass_recycling_and_jump(self):
        java, compiler, libs = native.kotlin_toolchain()
        with tempfile.TemporaryDirectory() as work:
            runner = Path(work) / 'Floating.kt'
            runner.write_text('''
package org.tgas.nativeui
fun main() {
    fun drag(x: Float, delta: Long) = TGVideoTrimDrag(2000, 5000, 10000, x, 300f).moved(delta)
    check(drag(60f, -8000) == 0L..5000L && drag(60f, 9000) == 4700L..5000L)
    check(drag(150f, -8000) == 2000L..2300L && drag(150f, 9000) == 2000L..10000L)
    check(drag(90f, -8000) == 0L..3000L && drag(90f, 2000) == 4000L..7000L && drag(90f, 8000) == 7000L..10000L)
    check(TGVideoTrimDrag(0, 100, 100, 298f, 300f).moved(-10000) == 0L..100L)
    check(TGVideoTrimDrag(30000, 30300, 60000, 143f, 300f).moved(-1000) == 29000L..30300L)
    check(TGVideoTrimDrag(30000, 30300, 60000, 160f, 300f).moved(1000) == 30000L..31300L)
    val clips = listOf(TGVideoClip(java.io.File("front"), true, 700, 1200),
        TGVideoClip(java.io.File("back"), false, 150, 850))
    check(clips.previewFrame(-10) == (0 to 0L))
    check(clips.previewFrame(499) == (0 to 499L))
    check(clips.previewFrame(500) == (1 to 0L))
    check(clips.previewFrame(1200) == (1 to 699L))
    val crossings = mutableListOf<Boolean>()
    val note = TGVideoVisibility { crossings.add(it) }
    val row = Any()
    note.viewport(100f, 600f)
    for (top in 300 downTo -60) note.place(row, top.toFloat(), top + 200f, 200f)
    check(crossings.isEmpty()) // at least 20 % is still visible
    note.place(row, -61f, 139f, 200f)
    check(crossings == listOf(false))
    note.leave(row)
    val next = Any()
    note.place(next, 400f, 600f, 200f)
    note.leave(row) // recycled after the new row claimed the player
    check(crossings == listOf(false, true))
    note.viewport(100f, 420f) // keyboard
    note.viewport(100f, 600f)
    note.viewport(580f, 600f) // glass overlay
    note.viewport(100f, 600f)
    note.leave(next) // jump with no last layout callback
    check(crossings == listOf(false, true, false, true, false, true, false))
    note.viewport(0f, 800f)
    check(crossings.last() == false)
    note.place(Any(), 0f, 0f, 0f)
    check(crossings.size == 7)
}
''')
            subprocess.run([java, '-cp', compiler, 'org.jetbrains.kotlin.cli.jvm.K2JVMCompiler',
                            '-no-stdlib', '-no-reflect', '-classpath', libs, '-d', work,
                            ANDROID / 'TGVideoTimeline.kt', runner], check=True)
            subprocess.run([java, '-cp', f'{work}:{libs}', 'org.tgas.nativeui.FloatingKt'], check=True)

    def test_both_designs_mount_in_chat_and_reuse_the_active_player(self):
        for screen in ('TGChatView', 'TGModernChatView'):
            self.assertIn('TGConversationList(conversation:', (IOS / (screen + '.swift')).read_text())
            self.assertIn('TGFloatingVideo(store, Modifier.matchParentSize()', (ANDROID / (screen + '.kt')).read_text())
        self.assertIn('.modifier(TGFloatingNoteLayer(', (IOS / 'TGChatView.swift').read_text())
        ios = section((IOS / 'TGVideoPlayback.swift').read_text(), 'struct TGFloatingNote:', 'struct TGNoteBubble:')
        android = section((ANDROID / 'TGVideoPlayback.kt').read_text(), 'fun TGFloatingVideo(', 'fun TGVideoBar(')
        self.assertIn('TGNoteSurface(player: player)', ios)
        self.assertNotIn('AVPlayer(', ios)
        self.assertIn('playback.Picture()', android)
        self.assertIn('playback.ended', android)
        self.assertIn('else playback.toggle()', android)
        self.assertNotIn('TGVideoPlayback(', android)
        for overlay in (ios, android):
            self.assertIn('conversation.jump(', overlay)
            self.assertIn('t("Cerrar")', overlay)
