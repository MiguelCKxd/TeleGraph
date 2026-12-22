"""Presentation never grants an action; original callbacks keep their scope."""
import gc
import re
from tempfile import TemporaryDirectory
import tkinter as tk
from types import SimpleNamespace as NS
import unittest
from unittest.mock import Mock, patch

from tg_ascii.action_menus import (ActionMenuEditor, MENUS, action_text, arrange, decode,
                                   display_title, encode, normalized)
from tg_ascii.desktop import Desktop
from tg_ascii.i18n import get_language, set_language, tr
from tg_ascii.interface_store import appearance
from tg_ascii.preferences import Preferences


def tearDownModule():
    gc.collect()


def keys(entries):
    return [getattr(row[0], 'action_id', None) for row in entries if row]


class ActionMenus(unittest.TestCase):
    def test_six_local_catalogues_have_unique_stable_ids(self):
        self.assertEqual(set(MENUS), {'menu_chat', 'menu_message', 'menu_chats', 'menu_conversation',
                                      'menu_chat_selection', 'menu_message_selection'})
        for kind, (_, ids) in MENUS.items():
            self.assertEqual(len(ids), len(set(ids)))
            self.assertTrue(all(re.fullmatch('[a-z][a-z_0-9]{0,47}', k) and display_title(kind, k) for k in ids))
            self.assertEqual(encode(kind, ids, set()), '')
            custom = encode(kind, reversed(ids), {ids[0], ids[1]})
            self.assertEqual(decode(kind, custom), (list(reversed(ids)), set(ids[:2])))

    def test_csv_validation_round_trip_preset_and_no_account_data(self):
        value = 'reply,-forward,copy,select'
        damaged = value + ',--edit,menu_chat,+pin,select,–,Unknown,,x.0,☃,-copy'
        self.assertEqual(normalized('menu_message', damaged), value)
        for invalid in (None, {}, 1, [], 'x' * 4097, 'reply,reply,' * 2000):
            self.assertEqual(normalized('menu_message', invalid), '')
        with TemporaryDirectory() as work:
            prefs = Preferences(work)
            prefs.save({'menu_message': damaged})
            reloaded = Preferences(work)
            self.assertEqual(reloaded.values['menu_message'], value)
            self.assertEqual(appearance(reloaded.values)['menu_message'], value)
            self.assertEqual(reloaded.values['menu_chat'], '')

    def test_disabled_entries_are_never_enabled_or_created_and_dynamic_labels_remain(self):
        hidden, reply, call = Mock(), Mock(), Mock()
        item = (action_text('reply', 'dynamic'), reply, False)
        rows = [(action_text('forward'), hidden), None, (action_text('copy'), call), item]
        self.assertIs(arrange({}, 'menu_message', rows), rows)
        result = arrange({'menu_message': 'delete,reply,-forward,copy'}, 'menu_message', rows)
        self.assertEqual(result, [item, rows[2]])
        self.assertIs(result[0], item)
        self.assertEqual(result[0][0], 'dynamic')
        call.assert_not_called()
        hidden.assert_not_called()
        reply.assert_not_called()

    def test_visibility_only_does_not_change_dynamic_insertion_positions(self):
        kind = 'menu_message'
        value = encode(kind, MENUS[kind][1], {'reply'})
        for lang in ('es', 'fr', 'en'):
            previous = get_language()
            try:
                set_language(lang)
                rows = [(action_text(key), Mock()) for key in ('select', 'copy', 'window', 'reply', 'save')]
                result = arrange({kind: value}, kind, rows)
                self.assertEqual(keys(result), ['select', 'copy', 'window', 'save'])
            finally:
                set_language(previous)

    def test_empty_menu_allows_dismissal(self):
        rows = [(action_text('reply'), Mock()), None, (action_text('forward'), Mock())]
        cancel, = arrange({'menu_message': '-reply,-forward'}, 'menu_message', rows)
        self.assertEqual(cancel[0], tr('Cancel'))
        cancel[1]()
        for row in (rows[0], rows[2]):
            row[1].assert_not_called()

    def test_selection_policies_survive_reordering(self):
        view = NS(busy=False, demo=False, ui_account='a', active=10, selected_messages={1, 2}, selected_chats={8, 9},
                  service=NS(backend=object()), selection_kind='messages', selection_valid=lambda: True, root=object(),
                  messages=[], selection_bar=object(), select_all_visible=Mock(), clear_selection=Mock(),
                  preferences=NS(values={'menu_message_selection': 'delete,-copy,forward,-window,select_all',
                                         'menu_chat_selection': 'unmute,-mute,folder,-archive'}))
        with patch('tg_ascii.interactions.popup_menu') as popup:
            Desktop.selection_actions(view, dict(copy=True, forward=False, delete_self=False, delete_all=False))
            self.assertEqual(keys(popup.call_args.args[1]), ['select_all'])
            view.selection_kind = 'chats'
            Desktop.selection_actions(view)
            rows = popup.call_args.args[1]
            self.assertEqual(keys(rows)[:2], ['unmute', 'folder'])
            self.assertNotIn('mute', keys(rows))
            self.assertNotIn('archive', keys(rows))
            self.assertIn('unarchive', keys(rows))

    def test_context_and_chat_header_are_independent_and_child_can_close(self):
        from test_chat_windows_v121 import context_model, captured_menu
        app = context_model()
        app.preferences.values.update(menu_chat='mute,-search,select', menu_conversation='shared,-mute')
        listing = captured_menu(lambda: Desktop.chat_actions(app, 41))
        header = captured_menu(lambda: Desktop.chat_tools_menu(app))
        self.assertEqual(keys(listing)[:2], ['mute', 'select'])
        self.assertNotIn('search', keys(listing))
        self.assertIn('search', keys(header))
        self.assertEqual(keys(header)[0], 'shared')
        self.assertNotIn('mute', keys(header))
        app = context_model(child=True)
        app.preferences.values['menu_conversation'] = ','.join('-' + k for k in MENUS['menu_conversation'][1])
        rows = captured_menu(lambda: Desktop.chat_tools_menu(app))
        self.assertEqual(rows[0][0], tr('Close'))
        rows[0][1]()
        app.close.assert_called_once()

    def test_message_permission_protected_copy_and_scoped_callback(self):
        from test_navigation_caches import ReplyCacheTests
        from tg_ascii.backend import Chat
        factory = ReplyCacheTests()
        view = factory.app()
        view.chats = [Chat(42, 'Synthetic')]
        message = factory.message(12)
        view.preferences.values['menu_message'] = 'reply,-copy,forward'
        with patch('tg_ascii.app_dialogs.popup_menu') as popup:
            view.message_actions(message)
        rows = popup.call_args.args[1]
        self.assertEqual(keys(rows)[0], 'reply')
        self.assertNotIn('copy', keys(rows))
        view.ui_account = 'changed'
        rows[0][1]()
        self.assertFalse(view.reply_drafts)
        view.ui_account = 'a'
        view.preferences.values['menu_message'] = 'copy,forward,reply'
        with patch('tg_ascii.desktop_composition.blocked', return_value=True), \
                patch('tg_ascii.app_dialogs.popup_menu') as popup:
            view.message_actions(message)
        self.assertNotIn('copy', keys(popup.call_args.args[1]))
        self.assertNotIn('forward', keys(popup.call_args.args[1]))


class MenuEditorTests(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError:
            self.skipTest('no display')
        self.addCleanup(self.root.destroy)
        self.root.withdraw()
        from tkinter import ttk

        def dialog(*args):
            top = tk.Toplevel(self.root)
            top.geometry('490x520')
            frame = ttk.Frame(top)
            frame.pack(fill='both', expand=True)
            return top, frame
        self.prefs = Preferences(demo=True)
        self.app = NS(dialog=dialog, preferences=self.prefs)

    def test_mouse_drag_move_hidden_state_preview_and_cancel(self):
        editor = ActionMenuEditor(self.app)
        tree = editor.tree
        self.root.update()
        positions = [tree.bbox(k)[1] + 6 for k in tree.get_children()[:3]]
        def gesture(start, end):
            tree.event_generate('<ButtonPress-1>', x=34, y=start)
            if start != end:
                tree.event_generate('<B1-Motion>', x=34, y=end)
            tree.event_generate('<ButtonRelease-1>', x=34, y=end)
            self.root.update()
        gesture(positions[0], positions[0])
        gesture(positions[0], positions[2])
        self.assertEqual(editor.hidden, {'new_window'})
        self.assertEqual(tree.get_children()[2], 'new_window')
        editor.move(1)
        self.assertEqual(tree.get_children()[3], 'new_window')
        with patch('tg_ascii.app_dialogs.popup_menu') as popup:
            editor.preview()
        self.assertNotIn('new_window', keys(popup.call_args.args[1]))
        editor.window.destroy()
        self.assertEqual(self.prefs.values['menu_chat'], '')

    def test_all_groups_save_and_independent_reset(self):
        editor = ActionMenuEditor(self.app)
        for index, key in enumerate(MENUS):
            editor.choice.current(index)
            editor.choose()
            editor.toggle()
            editor.move(1)
            self.assertEqual(editor.kind, key)
        editor.save()
        stored = {key: self.prefs.values[key] for key in MENUS}
        for key, value in stored.items():
            self.assertEqual(value.split(',')[1], '-' + MENUS[key][1][0])
        editor = ActionMenuEditor(self.app)
        editor.reset()
        editor.save()
        for key, value in stored.items():
            self.assertEqual(self.prefs.values[key], '' if key == 'menu_chat' else value)
