"""3.5.1 (point 16): native Liquid Glass brings the system's menus, anchored to their control."""
import asyncio
from pathlib import Path
from types import SimpleNamespace
import unittest

from tg_ascii_mobile.native_dialogs import UNHANDLED, DialogService, anchor, validated

ROOT = Path(__file__).resolve().parents[1]
VIEWPORT = {'width': 390, 'height': 844, 'offsetLeft': 0, 'offsetTop': 0}


def menu(**values):
    return {'id': 'b' * 32, 'kind': 'menu', 'title': 'Mensaje', 'cancel': 'Cancelar',
            'actions': [{'label': 'Responder'}, {'label': 'Eliminar', 'destructive': True}], **values}


class AnchorTests(unittest.TestCase):
    def test_menu_keeps_a_bounded_anchor(self):
        data = validated(menu(anchor={'x': 330, 'y': 50, 'width': 44, 'height': 44, 'viewport': VIEWPORT, 'extra': 1}))
        self.assertEqual(data['anchor'], {'x': 330.0, 'y': 50.0, 'width': 44.0, 'height': 44.0,
                                          'viewport': {key: float(value) for key, value in VIEWPORT.items()}})

    def test_bad_anchor_is_dropped_not_refused(self):
        for value in (None, 'x', {'x': 1, 'y': 2, 'width': 44, 'height': 44},
                      {'x': float('nan'), 'y': 2, 'width': 44, 'height': 44, 'viewport': VIEWPORT},
                      {'x': True, 'y': 2, 'width': 44, 'height': 44, 'viewport': VIEWPORT},
                      {'x': 1, 'y': 2, 'width': 0, 'height': 44, 'viewport': VIEWPORT},
                      {'x': 1e9, 'y': 2, 'width': 44, 'height': 44, 'viewport': VIEWPORT}):
            with self.subTest(value=value):
                self.assertIsNone(anchor(value))
                self.assertNotIn('anchor', validated(menu(anchor=value)))

    def test_only_menus_are_anchored(self):
        data = validated({**menu(anchor={'x': 1, 'y': 2, 'width': 44, 'height': 44, 'viewport': VIEWPORT}),
                          'kind': 'confirm', 'actions': [{'label': 'Confirmar'}]})
        self.assertNotIn('anchor', data)


class GlassMenusTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.look, self.features = {'native_dialogs': False}, {}
        self.core = SimpleNamespace(account='a', backend=object(), stage='ready', locked=False,
                                    appearance=lambda: self.look,
                                    prefs=SimpleNamespace(values={'mobile_features': self.features}))
        self.presented = []

        def present(data, done):
            self.presented.append(data)
            done({'handled': True, 'cancelled': False, 'index': 1})
        self.present = present

    async def test_ios_glass_turns_on_system_menus(self):
        service = DialogService(self.core, self.present, timeout=1, glass=True)
        self.assertEqual(await service.request(menu(), 'a'), UNHANDLED)
        self.features['native_liquid_glass'] = True
        self.assertEqual(await service.request(menu(), 'a'), {'handled': True, 'cancelled': False, 'index': 1})
        self.assertEqual(len(self.presented), 1)

    async def test_android_does_not_follow_the_ios_glass_setting(self):
        self.features['native_liquid_glass'] = True
        service = DialogService(self.core, self.present, timeout=1)
        self.assertEqual(await service.request(menu(), 'a'), UNHANDLED)
        self.assertEqual(self.presented, [])

    async def test_turning_glass_off_while_open_cancels_the_choice(self):
        self.features['native_liquid_glass'] = True
        waiting = []
        service = DialogService(self.core, lambda data, done: waiting.append(done), timeout=1, glass=True)
        task = asyncio.create_task(service.request(menu(), 'a'))
        await asyncio.sleep(0)
        self.features['native_liquid_glass'] = False
        waiting[0]({'handled': True, 'cancelled': False, 'index': 0})
        self.assertEqual((await task)['cancelled'], True)


class GlassSourcesTests(unittest.TestCase):
    def test_swift_uses_apple_shapes_and_the_menu_anchor(self):
        glass = (ROOT / 'tools' / 'ios' / 'TGNativeGlass.swift').read_text('utf-8')
        self.assertIn('in: Circle()', glass)
        self.assertIn('in: Capsule()', glass)
        self.assertNotIn('RoundedRectangle', glass)
        dialogs = (ROOT / 'tools' / 'ios' / 'TGNativeDialogs.swift').read_text('utf-8')
        self.assertIn('anchorRect(in: webView)', dialogs)

    def test_web_bars_lose_their_surface_under_the_glass(self):
        script = (ROOT / 'src' / 'tg_ascii_mobile' / 'web' / 'native_glass.js').read_text('utf-8')
        self.assertIn("classList.toggle('native-glass-on'", script)
        css = (ROOT / 'src' / 'tg_ascii_mobile' / 'web' / 'app.css').read_text('utf-8')
        self.assertIn('html.native-glass-on :is(.bar, .winbar, .app-navigation)', css)


if __name__ == '__main__':
    unittest.main()
