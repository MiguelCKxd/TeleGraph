import threading
import unittest
from unittest.mock import patch, MagicMock

from tg_ascii.audio_engine import AudioJob
from tg_ascii.profile_player import next_track, elapsed


class ProfilePlayerTests(unittest.TestCase):
    def test_transport(self):
        self.assertIsNone(next_track(0, 0, 1))
        self.assertIsNone(next_track(3, 2, 1, automatic=True))
        self.assertEqual(next_track(3, 2, 1, automatic=True, repeat=True), 2)
        self.assertEqual(next_track(3, 0, -1), 2)
        self.assertEqual(next_track(3, 2, 1), 0)
        self.assertNotEqual(next_track(3, 1, 1, shuffle=True), 1)
        self.assertEqual(elapsed(65.3), '1:05')

    def test_paused_seek_resume_finishes_without_speaker(self):
        source, speaker = MagicMock(), MagicMock()
        device, files = MagicMock(), MagicMock()
        files.SoundFile.return_value.__enter__.return_value = source
        opened = threading.Event()
        device.RawOutputStream.return_value.__enter__.side_effect = lambda: (opened.set(), speaker)[1]
        source.frames, source.samplerate, source.channels = 48000, 8000, 1
        source.buffer_read.side_effect = [bytes(1600), b'']
        with patch('tg_ascii.audio_engine.libraries', return_value=(device, files)):
            job = AudioJob()
            job.paused.set()
            job.play('test')
            try:
                self.assertTrue(opened.wait(3))
                self.assertFalse(job.done.is_set())
                speaker.write.assert_not_called()
                job.seek(3)
                job.paused.clear()
                self.assertTrue(job.done.wait(3))
                self.assertIsNone(job.error)
                source.seek.assert_called_once_with(24000)
                self.assertAlmostEqual(job.seconds, 3.1)
            finally:
                job.stop()
