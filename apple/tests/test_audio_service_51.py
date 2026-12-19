"""5.1: voice messages and songs go on after leaving the app through a mediaPlayback foreground service."""
from pathlib import Path
import sys
import unittest
import xml.dom.minidom

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools' / 'android'))
from audio_service import audio_service  # noqa: E402

MANIFEST = ('<manifest xmlns:android="http://schemas.android.com/apk/res/android">\n'
            '    <uses-permission android:name="android.permission.FOREGROUND_SERVICE" />\n'
            '    <application>\n'
            '        <activity android:name="org.beeware.android.MainActivity" />\n'
            '    </application>\n</manifest>\n')


class AudioServiceManifest(unittest.TestCase):
    def test_declares_the_service_and_its_permissions_once(self):
        text = audio_service(MANIFEST)
        xml.dom.minidom.parseString(text)
        self.assertIn('<service android:name="org.tgas.nativeui.TGAudioService" android:exported="false"'
                      ' android:foregroundServiceType="mediaPlayback" />', text)
        self.assertEqual(text.count('"android.permission.FOREGROUND_SERVICE"'), 1)
        self.assertEqual(text.count('"android.permission.FOREGROUND_SERVICE_MEDIA_PLAYBACK"'), 1)
        # The Gradle project is reused between builds.
        self.assertEqual(audio_service(text), text)

    def test_every_phone_build_gets_it_and_the_watch_does_not(self):
        patch = (ROOT / 'tools' / 'patch_ids.py').read_text(encoding='utf-8')
        watch, phone = patch.split('    if WATCH:', 1)[1].split('    else:', 1)
        self.assertNotIn('audio_service', watch)
        self.assertIn('text = audio_service(text)', phone.split('windows = java.parent', 1)[0])

    def test_the_service_runs_only_while_audio_plays(self):
        app = ROOT / 'native' / 'android' / 'App'
        service = (app / 'TGAudioService.kt').read_text(encoding='utf-8')
        self.assertIn('ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PLAYBACK', service)
        self.assertIn('if (over) idle.run() else main.postDelayed(idle, IDLE_MS)', service)
        audio = (app / 'TGChatAudio.kt').read_text(encoding='utf-8')
        self.assertIn('fun keepsPlaying(): Boolean = playing && track != null && message?.round != true', audio)
        self.assertIn('if (playing) TGAudioService.playing(', audio)
        self.assertIn('.addAction(toggle)', audio)


if __name__ == '__main__':
    unittest.main()
