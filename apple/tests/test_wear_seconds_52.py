"""Wear OS reads the phone's clock and emoji preferences without changing its own settings or draft."""
import json
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace as NS
from unittest import TestCase
from unittest.mock import Mock, patch

from tg_ascii_mobile.wear_sync import decode_appearance
from tg_ascii_watch.app import TgAsciiWatch, message_clock, watch_emoji_size


def packet(revision, **fields):
    palette = dict(bg='#102030', panel='#102031', text='#102032', muted='#102033', strong='#102034', brand_logo={})
    return decode_appearance(json.dumps(dict(revision=revision, appearance=dict(palette, **fields))))


class Watch:
    for name in ('look', 'save_wear_look', 'load_wear_look', 'apply_wear_look', 'receive_wear_look',
                 'change_wear_link', 'colour'):
        locals()[name] = getattr(TgAsciiWatch, name)

    def __init__(self, path):
        self.look_path = path
        self.use_phone_style = True
        self.phone_revision, self.phone_look = 0, None
        self.chat_draft = 'sin enviar 🕰️'
        self.screen = 'chat'
        self._impl = NS(native=Mock())
        self.effective_icon = None
        self.core = NS(prefs=NS(values={'show_seconds': False}), native_icon=None,
                       appearance=lambda: dict(icon='default'))
        self.show_chat = Mock()
        self.load_wear_look()


class WearSecondsTests(TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / 'look.json'
        self.row = dict(date=datetime(2026, 8, 24, 1, 23, 45).timestamp(), time='01:23')
        android = patch.dict('sys.modules', {'android.graphics': NS(Color=NS(parseColor=lambda text: text))})
        android.start()
        self.addCleanup(android.stop)

    def test_seconds_are_optional_and_strictly_boolean(self):
        for value in (True, False):
            self.assertIs(packet(1, show_seconds=value)[1]['show_seconds'], value)
        for value in ('true', 1, 0, None, {}):
            self.assertNotIn('show_seconds', packet(1, show_seconds=value)[1])
        self.assertNotIn('show_seconds', packet(1)[1])

    def test_old_phone_keeps_native_clock_until_a_preference_arrives(self):
        watch = Watch(self.path)
        watch.receive_wear_look(packet(1))
        self.assertEqual(message_clock(self.row, watch.look), '01:23')
        self.assertEqual(message_clock(dict(self.row, time='01:23:45'), watch.look), '01:23:45')
        watch.receive_wear_look(packet(2, show_seconds=True))
        watch.receive_wear_look(packet(3, bg='#abcdef'))
        self.assertEqual(message_clock(self.row, watch.look), '01:23:45')
        self.assertEqual(watch.look['bg'], '#abcdef')
        self.assertEqual(message_clock(self.row, Watch(self.path).look), '01:23:45')
        watch.receive_wear_look(packet(4, show_seconds=False))
        self.assertEqual(message_clock(dict(self.row, time='01:23:45'), watch.look), '01:23')

    def test_large_emoji_survives_older_phones_and_respects_the_link_switch(self):
        watch = Watch(self.path)
        row = dict(text='👩‍🎤')
        default = watch_emoji_size(row)
        self.assertGreater(default, 0)
        watch.receive_wear_look(packet(1, large_emoji=False))
        self.assertEqual(watch_emoji_size(row, watch.look), 0)
        watch.receive_wear_look(packet(2, show_seconds=True))
        watch.receive_wear_look(packet(3, large_emoji='false'))
        self.assertEqual(watch_emoji_size(row, Watch(self.path).look), 0)
        self.assertIs(watch.look['show_seconds'], True)
        watch.change_wear_link(NS(value=False))
        self.assertEqual(watch_emoji_size(row, watch.look), default)
        watch.change_wear_link(NS(value=True))
        self.assertEqual(watch_emoji_size(row, watch.look), 0)
        watch.receive_wear_look(packet(4, large_emoji=True))
        self.assertEqual(watch_emoji_size(row, watch.look), default)
        self.assertEqual(watch.chat_draft, 'sin enviar 🕰️')

    def test_chat_redraw_preserves_draft_position_and_local_preferences(self):
        watch = Watch(self.path)
        watch.receive_wear_look(packet(1, show_seconds=True, bubbles=True))
        self.assertEqual(message_clock(self.row, watch.look), '01:23:45')
        watch.show_chat.assert_called_once_with(scroll_to_latest=False)
        watch.receive_wear_look(packet(2, show_seconds=True, bg='#ffffff', bubbles=False))
        watch.receive_wear_look(packet(1, show_seconds=False))
        self.assertEqual(message_clock(self.row, watch.look), '01:23:45')
        self.assertEqual(watch.show_chat.call_count, 2)
        watch.change_wear_link(NS(value=False))
        self.assertEqual(message_clock(self.row, watch.look), '01:23')
        self.assertEqual(watch.core.prefs.values, {'show_seconds': False})
        self.assertEqual(watch.chat_draft, 'sin enviar 🕰️')
        self.assertEqual(self.row['time'], '01:23')
        self.assertFalse(Watch(self.path).use_phone_style)

    def test_bad_or_missing_dates_never_invent_seconds(self):
        for invalid in (None, '', False, 'NaN', float('nan'), float('inf'), 10 ** 50):
            self.assertEqual(message_clock(dict(time='08:59', date=invalid), {'show_seconds': True}), '08:59')
        self.assertEqual(message_clock({}, {'show_seconds': True}), '')
        self.assertEqual(message_clock(dict(date=0), {'show_seconds': True}),
                         datetime.fromtimestamp(0).strftime('%H:%M:%S'))
