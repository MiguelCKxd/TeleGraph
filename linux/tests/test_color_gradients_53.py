from tempfile import TemporaryDirectory
import unittest

from tg_ascii.color_gradients import GRADIENT_KEYS, gradients, _light, _rgb, _blend
from tg_ascii.preferences import Preferences
from tg_ascii.interface_store import APPEARANCE_KEYS


class GradientPreferences(unittest.TestCase):
    def test_roundtrip_preserves_image_and_resets_only_one_stop(self):
        with TemporaryDirectory() as root:
            prefs = Preferences(root=root)
            prefs.save(dict(interface_background='/local/image.png', accent_color='#abcdef',
                            bubble_out_color='#ff0033', bubble_in_color='#040506'))
            self.assertFalse(gradients(prefs.values))
            self.assertTrue(set(GRADIENT_KEYS) <= APPEARANCE_KEYS)
            for k in GRADIENT_KEYS:
                prefs.save({k: '#1166EE'})
            prefs = Preferences(root=root)
            self.assertEqual(prefs.values['interface_background'], '/local/image.png')
            selected = gradients(prefs.values)
            self.assertEqual(set(selected), {'accent', 'bubble_in', 'bubble_out'})
            prefs.save(dict(accent_end_color=''))
            selected.pop('accent')
            self.assertEqual(gradients(prefs.values), selected)
            self.assertEqual(prefs.values['accent_color'], '#abcdef')
            prefs.save(dict(interface_background='/other.png'))
            self.assertEqual(gradients(Preferences(root=root).values), selected)
            self.assertEqual(prefs.values['bubble_in_end_color'], '#1166ee')

    def test_invalid_stops_cannot_be_used_as_css(self):
        for bad in (None, {}, [], '#123', '#00000000', 'url(file)', '#000000;'):
            self.assertFalse(gradients(dict(accent_end_color=bad)))
            self.assertFalse(Preferences.validated(dict(bubble_out_end_color=bad))['bubble_out_end_color'])

    def test_ink_has_contrast_including_the_middle_without_modifying_input(self):
        for first, last in [('#000000', '#ffffff'), ('#ff0000', '#00ff00'),
                            ('#0F0055', '#010032'), ('#0000ff', '#ffaa00'), ('#eeeedd', '#FFFfFF')]:
            values = dict(bubble_out_color=first, bubble_out_end_color=last)
            paint = gradients(values)['bubble_out']
            for i in range(256):
                light = _light(_blend(_rgb(paint['start']), _rgb(paint['end']), i / 255))
                contrast = (light + .05) / .05 if paint['ink'] == '#000000' else 1.05 / (light + .05)
                self.assertGreaterEqual(contrast, 4.5)
            self.assertEqual(values['bubble_out_color'], first)
            self.assertEqual(values['bubble_out_end_color'], last)
