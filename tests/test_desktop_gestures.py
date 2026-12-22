"""Sensitivity is per device, opt-in and limited to TeleGraph gestures."""
import gc
import tkinter as tk
import unittest
from tkinter import ttk
from types import SimpleNamespace as NS
from unittest.mock import Mock, patch

from tg_ascii.article_carousel import PhotoCarousel
from tg_ascii.back_gesture import BackTracker, overscroll
from tg_ascii.desktop_gestures import (LIMITS, TapSequence, bind_picture, gesture_settings,
                                       option, validated_gestures)
from tg_ascii.interactions import ContextGesture
from tg_ascii.preferences import Preferences
from tg_ascii.reaction_navigation import ReactionNavigator
from tg_ascii.sticker_picker import StickerGrid


def tearDownModule():
    gc.collect()


def event(ms, x=100, y=12):
    return NS(time=ms, x=x, y=y)


class Surface:
    def __init__(self, **options):
        self._shape_values = options
        self.bindings, self.jobs = {}, {}

    def bind(self, key, fn, **kw):
        self.bindings[key] = fn

    def winfo_exists(self):
        return True

    def after(self, delay, callback):
        self.jobs[callback] = delay
        return callback

    def after_cancel(self, callback):
        self.jobs.pop(callback, None)


class DesktopGestures(unittest.TestCase):
    def test_device_defaults_and_range_validation(self):
        self.assertNotIn('edge_width', LIMITS)
        self.assertEqual(validated_gestures({}), dict.fromkeys(LIMITS, 0))
        for key, (low, high, _) in LIMITS.items():
            for value in (low, high):
                self.assertEqual(Preferences.validated({key: value})[key], value)
            for value in (low - 1, high + 1, True, 225., [300], '250'):
                self.assertEqual(validated_gestures({key: value})[key], 0)

    def test_system_click_interval_only_if_queryable(self):
        surface = Surface(**dict.fromkeys(LIMITS, -1))
        with patch('tg_ascii.desktop_gestures.system_interval', return_value=810):
            data = validated_gestures(surface._shape_values)
            self.assertEqual([k for k in data if data[k] == -1], ['double_tap_ms'])
            self.assertEqual(option(surface, 'double_tap_ms'), 810)
        with patch('tg_ascii.desktop_gestures.system_interval', return_value=0):
            self.assertEqual(validated_gestures(surface._shape_values), dict.fromkeys(LIMITS, 0))
            self.assertEqual(option(surface, 'double_tap_ms', 350), 350)

    def test_native_double_click_and_default_hold_unchanged(self):
        surface, react = Surface(), Mock()
        gesture = ContextGesture(surface, lambda _: 1, Mock(), double=react)
        gesture.press(event(100))
        self.assertEqual(surface.jobs[gesture.hold], 550)
        gesture.release(event(105))
        gesture.double(event(200))
        react.assert_called_once_with(1)
        self.assertFalse(surface.jobs)

    def test_slow_custom_double_via_normal_press_cancels_profile(self):
        surface, react, profile = Surface(double_tap_ms=690, long_press_ms=1020), Mock(), Mock()
        gesture = ContextGesture(surface, lambda _: 32, Mock(), double=react, click=lambda _: profile)
        gesture.press(event(100))
        self.assertEqual(surface.jobs[gesture.hold], 1020)
        gesture.release(event(110))
        self.assertEqual(list(surface.jobs.values()), [690])
        gesture.press(event(760))
        gesture.release(event(780))
        react.assert_called_once_with(32)
        self.assertFalse(surface.jobs)
        profile.assert_not_called()

    def test_fast_setting_rechecks_native_double_and_guards_account_and_target(self):
        surface, react = Surface(double_tap_ms=160), Mock()
        account, row = 'A', 1
        gesture = ContextGesture(surface, lambda _: row, Mock(), scope=lambda: account, double=react)
        gesture.press(event(100))
        gesture.release(event(104))
        gesture.double(event(300))
        gesture.release(event(304))
        account = 'B'
        gesture.double(event(310))
        gesture.release(event(312))
        row = 2
        gesture.double(event(330))
        gesture.release(event(332))
        react.assert_not_called()
        gesture.double(event(380))
        react.assert_called_once_with(2)

    def test_wrapped_tk_time_and_no_triple_double(self):
        taps = TapSequence()
        self.assertFalse(taps.accept(event(0xfffffff0), 1, 150))
        self.assertTrue(taps.accept(event(20), 1, 150))
        self.assertFalse(taps.accept(event(35), 1, 150))

    def test_drag_return_and_long_press_cannot_trigger_click_or_double(self):
        surface = Surface(drag_threshold=24, double_tap_ms=650)
        click, react, context = Mock(), Mock(), Mock()
        gesture = ContextGesture(surface, lambda _: 1, context, single=click, double=react)
        gesture.press(event(20))
        gesture.motion(event(35, 77))
        self.assertIn(gesture.hold, surface.jobs)
        gesture.motion(event(39, 76))
        self.assertFalse(surface.jobs)
        gesture.release(event(42))
        gesture.press(event(60))
        gesture.hold()
        gesture.release(event(300))
        gesture.double(event(350))
        context.assert_called_once_with(1)
        click.assert_not_called()
        react.assert_not_called()

    def test_percent_changes_action_not_animation_or_custom_base(self):
        surface = Surface(swipe_threshold=150, drag_threshold=18)
        reply, animate = Mock(), Mock()
        base = dict(distance=80, threshold=100, enabled=True, gesture_enabled=True)
        gesture = ContextGesture(surface, lambda _: 2, Mock(), reply=reply, animate=animate,
                                 motion_options=lambda: base)
        gesture.press(event(100))
        gesture.motion(event(110, 83))
        animate.assert_not_called()
        gesture.motion(event(120, -49))
        animate.assert_called_once_with(2, -80, False)
        gesture.release(event(130, -49))
        reply.assert_not_called()
        gesture.press(event(210))
        gesture.release(event(250, -50))
        reply.assert_called_once_with(2)
        self.assertEqual(base['threshold'], 100)

    def test_trackpad_back_and_article_pagination(self):
        surface = Surface(swipe_threshold=180, drag_threshold=10)
        surface.winfo_toplevel = lambda: surface
        surface._back_action = Mock()
        surface._back_tracker = BackTracker(clock=lambda: 10)
        self.assertFalse(overscroll(surface, -251))
        self.assertTrue(overscroll(surface, -1))
        self.assertFalse(overscroll(surface, -252))
        carousel = NS(canvas=surface, drag=100, show=Mock(), index=3, open_current=Mock())
        PhotoCarousel.release(carousel, event(100, 11))
        carousel.show.assert_not_called()
        carousel.open_current.assert_not_called()
        carousel.drag = 100
        PhotoCarousel.release(carousel, event(200, 10))
        carousel.show.assert_called_once_with(4)

    def test_picture_filter_handles_small_motion_then_continuous_pan_and_double(self):
        surface = Surface(drag_threshold=12, double_tap_ms=630)
        begin, move, end, double = Mock(), Mock(), Mock(), Mock()
        bind_picture(surface, begin, move, end, double)
        bindings = surface.bindings
        bindings['<ButtonPress-1>'](event(100))
        bindings['<B1-Motion>'](event(106, 90))
        move.assert_not_called()
        bindings['<B1-Motion>'](event(111, 88))
        bindings['<B1-Motion>'](event(114, 100))
        self.assertEqual(move.call_count, 2)
        bindings['<ButtonRelease-1>'](event(116))
        bindings['<Double-Button-1>'](event(120))
        double.assert_not_called()
        bindings['<ButtonRelease-1>'](event(130))
        bindings['<ButtonPress-1>'](event(720))
        double.assert_called_once()

    def test_reaction_and_sticker_timers_keep_original_defaults(self):
        for values, reaction_delay, sticker_delay in (({}, 510, 450), ({'long_press_ms': 730}, 730, 730)):
            parent = Surface(**values)
            navigator = NS(parent=parent, cancel=Mock(), menu=Mock())
            ReactionNavigator.press(navigator, None)
            self.assertEqual(parent.jobs[navigator.hold], reaction_delay)
            StickerGrid.press_document(parent, event(10), NS(id=5))
            self.assertEqual(parent.jobs[parent._press_job], sticker_delay)

    def test_settings_manual_delayed_save_and_scoped_restore(self):
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest('no display')
        root.withdraw()
        self.addCleanup(root.destroy)
        from tg_ascii.app_dialogs import Choice
        from tg_ascii.number_input import NumberField
        values = {'translation_language': 'ja', 'swipe_threshold': 60}
        read = gesture_settings(root, values)
        section, = root.winfo_children()
        groups = [child for child in section.winfo_children() if isinstance(child, ttk.Frame)]
        self.assertEqual(len(groups), 4)
        for group, (_, high, _) in zip(groups, LIMITS.values()):
            mode = next(child for child in group.winfo_children() if isinstance(child, Choice))
            mode.current(len(mode.cget('values')) - 1)
            mode.event_generate('<<ComboboxSelected>>')
            root.update()
            field = next(field for row in group.winfo_children() for field in row.winfo_children()
                         if isinstance(field, NumberField))
            self.assertTrue(field.master.winfo_manager())
            field.text.set(str(high))
        self.assertEqual(read(), {key: high for key, (_, high, _) in LIMITS.items()})
        next(b for b in section.winfo_children() if isinstance(b, ttk.Button)).invoke()
        self.assertEqual(read(), dict.fromkeys(LIMITS, 0))
        self.assertEqual(values, {'translation_language': 'ja', 'swipe_threshold': 60})


if __name__ == '__main__':
    unittest.main()
