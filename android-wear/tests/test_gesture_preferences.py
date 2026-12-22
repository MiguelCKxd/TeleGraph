"""Cross-interface gesture values, targets and companion transport."""
import json
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from tg_ascii_mobile.core import Core
from tg_ascii_mobile.presentation import GESTURE_RANGES, validated
from tg_ascii_mobile.wear_sync import decode_appearance


class Preferences(TestCase):
    def test_menu_visibility_and_highlights(self):
        for v in (None, {}, '-a,' * 5000, '../chat', '<script>', [1], True):
            self.assertEqual(validated(dict(menu_chat=v))['menu_chat'], '')
        prefs = validated(dict(menu_chat='preview,-pin,pin,read,-future_id,delete', menu_message='-reply,copy',
                               menu_top_news='!share,more', menu_top_message='copy,edit,delete,reply,foo,copy'))
        self.assertEqual(prefs['menu_chat'], 'preview,-pin,read,-future_id,delete')
        self.assertEqual(prefs['menu_message'], '-reply,copy')
        self.assertEqual(prefs['menu_top_message'], 'copy,edit,delete,reply,foo')
        self.assertEqual(prefs['menu_top_news'], '!share,more')
        self.assertEqual(validated(prefs), prefs)
        self.assertEqual(validated({'menu_top_news': '!'})['menu_top_news'], '!')
        self.assertEqual(validated({})['menu_top_message'], '')

    def test_tails_are_opt_in(self):
        for v in (0, 1, None, False, 'true', [], {}):
            self.assertIs(validated(dict(bubble_tails=v))['bubble_tails'], False)
        self.assertIs(validated({'bubble_tails':True})['bubble_tails'], True)
        self.assertIs(validated({})['bubble_tails'], False)

    def test_existing_users_keep_their_gestures(self):
        for key,(low,high) in GESTURE_RANGES.items():
            self.assertEqual(validated({})[key], 0)
            for value in (0,-1,low,high):
                self.assertEqual(validated({key:value})[key], value)
            for wrong in (True, str(low), -2, low-1, high+1, 200.0, {}, None):
                self.assertEqual(validated({key:wrong})[key], 0)

    def test_target_is_selected_atomically(self):
        for language in ('de', '', 'not-a-language', 44, {}, 'fr-FR'):
            p = validated(dict(translation_mode='fixed', translation_language=language))
            self.assertEqual((p['translation_mode'],p['translation_language']), ('ask',''))

    def test_wear_receives_the_effective_target_only(self):
        for mode,expected in [('fixed','fil'),('ask',''),('auto','es')]:
            prefs = validated(dict(translation_mode=mode, translation_language='fil'))
            look = dict(brand_logo={}, effects={}, icon='default', font='', presentation=prefs)
            core = SimpleNamespace(appearance=lambda:look,prefs=None)
            with patch('tg_ascii.i18n.get_language',return_value='es-419'):
                packet = Core.watch_appearance(core)
            rev, decoded = decode_appearance(json.dumps(dict(revision=7,appearance=packet)))
            self.assertEqual(rev, 7)
            self.assertEqual((decoded['translation_mode'],decoded['translation_language']), (mode,expected))
