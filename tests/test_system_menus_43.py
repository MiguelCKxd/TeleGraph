"""Appearance, menus and searchable settings share the same selection state."""
import importlib.util
from pathlib import Path
import unittest

from tg_ascii_mobile.native_ui import interface_look

ROOT = Path(__file__).resolve().parents[1]
IOS = ROOT / 'native/ios/App'
ANDROID = ROOT / 'native/android/App'


class SystemMenus(unittest.IsolatedAsyncioTestCase):
    async def test_preference_round_trip_keeps_the_rest_of_the_look(self):
        spec = importlib.util.spec_from_file_location('preview_menus', ROOT / 'tools/native_preview.py')
        preview = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(preview)
        core = preview.PreviewCore('menu-test')
        core.command('ready')
        core.command('modern')
        self.assertIs((await core.call('native_look', {}))['native_dialogs'], False)
        await core.call('appearance', {'values': {'swipe_left': 'read', 'native_dialogs': True}})
        on = await core.call('native_look', {})
        self.assertIs(on['native_dialogs'], True)
        await core.call('appearance', {'values': {'native_dialogs': False}})
        off = await core.call('native_look', {})
        self.assertEqual(off, dict(on, native_dialogs=False))

    def test_only_an_explicit_true_enables_native_menus_in_modern(self):
        for value in (False, None, 1, 'true', [], True):
            with self.subTest(value=value):
                self.assertIs(interface_look({}, {'native_dialogs': value}, 'dark')['native_dialogs'], value is True)
        for file in (IOS / 'TGTheme.swift', ANDROID / 'TGTheme.kt'):
            self.assertIn('modern && nativeDialogs', file.read_text())

    def test_choices_reuse_actions_and_keep_search_in_settings(self):
        swift = (IOS / 'TGSettingsViews.swift').read_text()
        self.assertIn('case .choose, .download, .actions:', swift)
        self.assertIn('items: choices.items', swift)
        self.assertIn('return view.needsSearch ? nil : view.choices', swift)
        self.assertIn('search: needsSearch', swift)
        self.assertIn('Picker(label, selection: $chosen)', swift)
        kotlin = (ANDROID / 'TGSettingsViews.kt').read_text()
        self.assertIn('danger = item.danger', kotlin)
        self.assertIn('TGSystemDialog(title, onGone', kotlin)
        self.assertIn('TGSystemList(choices', kotlin)
        self.assertIn('checked = option.value == chosen', kotlin)
