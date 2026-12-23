"""Frame ownership and AVKit callback ordering. No capture, audio or live call."""
from importlib.util import find_spec
import sys
from types import SimpleNamespace as NS
from unittest import TestCase, skipUnless
from unittest.mock import Mock

from tg_ascii.desktop_calls import CallWindow


class PipTests(TestCase):
    def setUp(self):
        call = self.call = object.__new__(CallWindow)
        call.account = 'a'
        call.owner = NS(_app_locked=False, closed=False, closing=False,
                        worker=Mock(), service=NS(services={}, labels={}))
        call.window, call.manager, call.pip = Mock(), Mock(), Mock()
        call.manager.group_call = False
        call.manager.take_local_frame.return_value = None
        call.manager.take_frame.return_value = {'token': 1}
        call.snapshot = dict(state='active', token=1, remote_video=True, video=False)
        call._pip_last_remote = call._pip_last_shown = 0
        call.buttons = {key: Mock() for key in ('mute', 'camera', 'screen', 'hangup')}
        call.pending, call.photo = False, None
        call.picture, call.controls = Mock(), Mock()
        call.heading, call.status, call.fingerprint = Mock(), Mock(), Mock()
        self.pending = []
        def submit(op, success, failure):
            op.close()
            self.pending.append(success)
        call.owner.worker.submit.side_effect = submit

    def test_remote_off_clears_presenter_immediately(self):
        c = self.call
        c.poll_call_pip()
        self.pending.pop()(object())
        c.pip.show.assert_called_once()
        c.update(dict(c.snapshot, remote_video=False))
        c.pip.clear.assert_called_once()

    def test_remote_frame_in_flight_cannot_reappear_after_off_and_on(self):
        c = self.call
        c.poll_call_pip()
        c.update(dict(c.snapshot, remote_video=False))
        c.update(dict(c.snapshot, remote_video=True))
        self.pending.pop()(object())
        c.pip.show.assert_not_called()

    def test_local_fallback_cannot_arrive_after_local_camera_is_off(self):
        c = self.call
        c.snapshot.update(video=True, remote_video=False)
        c.manager.take_frame.return_value = None
        c.manager.take_local_frame.return_value = {'token': 1}
        c.poll_call_pip()
        c.update(dict(c.snapshot, video=False))
        self.pending.pop()(object())
        c.pip.show.assert_not_called()

    def test_local_fallback_still_works_while_remote_camera_is_off(self):
        c = self.call
        c.snapshot.update(video=True, remote_video=False)
        c.manager.take_frame.return_value = None
        c.manager.take_local_frame.return_value = {'token': 1}
        c.poll_call_pip()
        image = object()
        self.pending.pop()(image)
        c.pip.show.assert_called_once_with(image)

    def test_inline_rejects_manager_frame_for_next_call_before_ui_token_changes(self):
        c = self.call
        c.pip = None
        c.picture.winfo_width.return_value = c.picture.winfo_height.return_value = 120
        c.manager.take_frame.return_value = {'token': 2}
        c.poll_frame()
        self.assertFalse(self.pending)

    @skipUnless(sys.platform == 'darwin' and find_spec('AVKit'), 'macOS AVKit')
    def test_native_restore_during_lock_does_not_raise_call_window(self):
        from tg_ascii.mac_call_pip import TGMacCallPipDelegate
        delegate = TGMacCallPipDelegate.new()
        delegate.call = self.call
        self.call.owner._app_locked = True
        completed = []
        delegate.pictureInPictureController_restoreUserInterfaceForPictureInPictureStopWithCompletionHandler_(
            None, completed.append)
        self.assertEqual(completed, [False])
        self.call.window.deiconify.assert_not_called()
        self.call.window.lift.assert_not_called()
