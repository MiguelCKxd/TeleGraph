"""5.1.1 on desktop: «Tamaño de los chats» and the search bar of a chat."""
import asyncio
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, patch


class ChatListSizeTests(unittest.TestCase):
    def test_100_percent_is_the_telegram_desktop_row(self):
        from tg_ascii.chat_list_size import DEFAULT, metrics, row_height
        from tg_ascii.preferences import DEFAULTS
        self.assertEqual((DEFAULTS['list_size'], DEFAULT, DEFAULTS['preview_lines'], DEFAULTS['list_avatar_size']),
                         (100, 100, 2, 100))
        size = metrics({})
        self.assertEqual(size, {'size': 100, 'photo': 100, 'avatar': 46, 'padding': 8, 'lines': 2,
                                'folder_tags': False, 'text_lines': 3, 'scale': 1.0})
        # Telegram Desktop: a 62 px row, the 46 px photo with 8 px above and below; three 15 px lines fit.
        self.assertEqual(row_height({}, 15), 62)
        self.assertEqual(row_height({}, 17), 67)  # a large theme font: the row grows, nothing overlaps

    def test_photo_and_space_follow_the_percentage_only(self):
        from tg_ascii.chat_list_size import metrics
        self.assertEqual({k: metrics({'list_size': 70})[k] for k in ('avatar', 'padding', 'lines')},
                         {'avatar': 32, 'padding': 6, 'lines': 2})
        self.assertEqual({k: metrics({'list_size': 150, 'preview_lines': 4})[k] for k in ('avatar', 'padding', 'lines')},
                         {'avatar': 69, 'padding': 12, 'lines': 4})
        photos = [metrics({'list_size': size})['avatar'] for size in range(70, 155, 5)]
        self.assertEqual(photos, sorted(photos))
        self.assertEqual(len(set(photos)), len(photos))

    def test_text_scale_is_the_mobile_formula(self):
        from tg_ascii.chat_list_size import text_scale
        self.assertEqual(text_scale(100, 2), 1.0)
        self.assertEqual(text_scale(70, 3), 0.6)          # 0.53 → its lower limit
        self.assertEqual(text_scale(115, 1), 1.6)         # 1.68 → its upper limit
        self.assertAlmostEqual(text_scale(150, 4), 1.5 * 3.15 / 5.15)
        # 5.1.1 (2): with folder tags, two lines under the name are one of message and the tags.
        self.assertAlmostEqual(text_scale(100, 2, True), 3.15 / 3.05)
        self.assertAlmostEqual(text_scale(100, 1, True), 3.15 / 3.05)
        for size in range(70, 155, 5):
            for lines in range(1, 5):
                for tags in (False, True):
                    self.assertTrue(0.6 <= text_scale(size, lines, tags) <= 1.6)

    def test_folder_tags_take_the_last_line_under_the_name(self):
        from tg_ascii.chat_list_size import metrics
        for size in (70, 100, 150):
            tagged = metrics({'list_size': size}, True)
            self.assertEqual((tagged['lines'], tagged['text_lines'], tagged['folder_tags']), (1, 3, True))
            self.assertFalse(metrics({'list_size': size}, False)['folder_tags'])
        # One line of message always stays, also with one chosen line.
        self.assertEqual({k: metrics({'preview_lines': 1}, True)[k] for k in ('lines', 'text_lines')},
                         {'lines': 1, 'text_lines': 3})
        self.assertEqual({k: metrics({'preview_lines': 4}, True)[k] for k in ('lines', 'text_lines')},
                         {'lines': 3, 'text_lines': 5})

    def test_the_row_grows_when_the_text_cannot_shrink_more(self):
        from tg_ascii.chat_list_size import row_height
        # 70 % with three lines: k stops at 0.6, so four 12 px lines need 48 + 12 > 32 + 12.
        self.assertEqual(row_height({'list_size': 70, 'preview_lines': 3}, 12), 4 * 12 + 12)
        self.assertEqual(row_height({'list_size': 70, 'preview_lines': 1}, 12), 32 + 12)
        self.assertEqual(row_height({'list_size': 70, 'chat_row_height': 90}, 12), 90)

    def test_scaled_font_size(self):
        from tg_ascii.chat_list_size import scaled_font_size
        self.assertEqual(scaled_font_size(10, 0.6), 6)
        self.assertEqual(scaled_font_size(10, 1.6), 16)
        self.assertEqual(scaled_font_size(-13, 1.0), -13)
        self.assertEqual(scaled_font_size(1, 0.6), 1)
        self.assertEqual(scaled_font_size('x', 1.0), 10)

    def test_stored_values_become_a_percentage(self):
        from tg_ascii.chat_list_size import list_size
        names = {'smallest': 70, 'smaller': 85, 'default': 100, 'larger': 120, 'largest': 140}
        for name, value in names.items():
            self.assertEqual(list_size({'list_size': name}), value)
        self.assertEqual(list_size({'list_size': 40}), 70)
        self.assertEqual(list_size({'list_size': 400}), 150)
        self.assertEqual(list_size({'list_size': 112}), 110)
        self.assertEqual(list_size({'list_size': 118.0}), 120)
        self.assertEqual(list_size({'list_size': float('inf')}), 150)
        for wrong in ('huge', '120', None, True, [], float('nan')):
            self.assertEqual(list_size({'list_size': wrong}), 100, wrong)
        self.assertEqual(list_size({'compact': True}), 85)
        self.assertEqual(list_size({'compact_list': True}), 85)
        self.assertEqual(list_size({'compact': False}), 100)
        self.assertEqual(list_size({'compact': True, 'list_size': 'largest'}), 140)

    def test_migration_of_size_and_preview_lines(self):
        from tg_ascii.chat_list_size import migrate
        self.assertEqual(migrate({'compact': True}), {'list_size': 85, 'compact': False, 'preview_lines': 2})
        self.assertEqual(migrate({'preview_lines': 1}), {'list_size': 100, 'compact': False, 'preview_lines': 2})
        self.assertEqual(migrate({'preview_lines': 3})['preview_lines'], 3)
        # Since «Tamaño de los chats» exists, one chosen line is kept.
        self.assertNotIn('preview_lines', migrate({'list_size': 100, 'preview_lines': 1}))

    def test_every_row_reserves_its_lines(self):
        from tg_ascii.tree_fit import reserve_lines
        self.assertEqual(reserve_lines('short', 2), 'short\n')
        self.assertEqual(reserve_lines('', 3), '\n\n')
        self.assertEqual(reserve_lines('a\nb\nc', 2), 'a\nb')
        self.assertEqual(reserve_lines('a', 1), 'a')


class PreferencesMigrationTests(unittest.TestCase):
    def preferences(self, stored):
        from tg_ascii.preferences import Preferences
        folder = tempfile.mkdtemp()
        Path(folder, 'preferences.json').write_text(json.dumps(stored), encoding='utf-8')
        return Preferences(folder), folder

    def test_stored_compact_list_opens_at_85(self):
        preferences, _ = self.preferences({'compact': True})
        self.assertEqual(preferences.values['list_size'], 85)
        self.assertFalse(preferences.values['compact'])

    def test_named_sizes_and_numbers_are_read(self):
        for stored, expected in (({'list_size': 'largest', 'compact': True}, 140), ({'list_size': 7}, 70),
                                 ({'list_size': 'x'}, 100), ({'list_size': 125}, 125)):
            preferences, _ = self.preferences(stored)
            self.assertEqual(preferences.values['list_size'], expected, stored)

    def test_preview_lines(self):
        for stored, expected in (({'preview_lines': 1}, 2), ({'preview_lines': 3}, 3), ({}, 2),
                                 ({'list_size': 100, 'preview_lines': 1}, 1), ({'list_size': 90, 'preview_lines': 12}, 2)):
            preferences, _ = self.preferences(stored)
            self.assertEqual(preferences.values['preview_lines'], expected, stored)

    def test_saving_and_reading_back(self):
        from tg_ascii.preferences import Preferences
        preferences, folder = self.preferences({})
        self.assertEqual(preferences.values['list_size'], 100)
        self.assertFalse(preferences.values['classic_chat_search'])
        preferences.save({'compact': True})
        self.assertEqual(Preferences(folder).values['list_size'], 85)
        preferences.save({'list_size': 135, 'preview_lines': 1, 'classic_chat_search': True})
        again = Preferences(folder).values
        self.assertEqual((again['list_size'], again['preview_lines']), (135, 1))
        self.assertTrue(again['classic_chat_search'])

    def test_size_and_lines_are_appearance_settings(self):
        from tg_ascii.interface_store import APPEARANCE_KEYS
        self.assertIn('list_size', APPEARANCE_KEYS)
        self.assertIn('preview_lines', APPEARANCE_KEYS)


class ChatListFontTests(unittest.TestCase):
    def setUp(self):
        import tkinter as tk
        try:
            self.root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(str(exc))
        self.root.geometry('220x300')

    def tearDown(self):
        self.root.destroy()

    def test_the_list_font_follows_k_and_long_lines_keep_their_counter(self):
        from tkinter import ttk
        from tg_ascii.desktop import Desktop
        from tg_ascii.tree_fit import _measure, preview_lines, text_width, wrap_label
        tree = ttk.Treeview(self.root, show='tree')
        tree.pack(fill='both', expand=True)
        self.root.update()
        app = NS(root=self.root, chat_list=tree, font_family='Courier', preferences=NS(values={'font_size': 10}))
        small = Desktop.chat_list_font(app, 0.6)
        self.assertEqual(ttk.Style(self.root).lookup('Chats.Treeview', 'font').split()[-1], '6')
        large = Desktop.chat_list_font(app, 1.6)
        self.assertGreater(large, small)
        self.assertEqual(_measure(tree)['font'].actual('size'), 16)
        face, width = _measure(tree)['font'], text_width(tree)
        for name in ('A very long chat name that does not fit in a narrow list at all', 'שלום עולם ' * 8,
                     'مرحبا بالعالم ' * 8):
            line = wrap_label(tree, name + ' [12345]', width, max_lines=1, keep=' [12345]')
            self.assertNotIn('\n', line)
            self.assertTrue(line.endswith(' [12345]'))
            self.assertLessEqual(face.measure(line), width)
            preview = preview_lines(tree, name * 3, width, 2)
            self.assertLessEqual(preview.count('\n'), 1)
            self.assertTrue(all(face.measure(part) <= width for part in preview.split('\n')))


class PreviewTests(unittest.TestCase):
    def test_message_preview(self):
        from tg_ascii.chat_list_size import message_preview
        from tg_ascii.i18n import set_language
        set_language('en')
        text = NS(text='hello\n  there', media_kind='', media=None, sender='Ana', outgoing=False, service=False)
        self.assertEqual(message_preview(text), 'hello there')
        self.assertEqual(message_preview(text, group=True), 'Ana: hello there')
        own = NS(text='hi', media_kind='', media=None, sender='Me', outgoing=True, service=False)
        self.assertEqual(message_preview(own, group=True, you='You'), 'You: hi')
        photo = NS(text='sunset', raw_text='sunset', media_kind='image', media=object(), filename='',
                   sender='', outgoing=False, service=False)
        self.assertEqual(message_preview(photo), '[Photo] sunset')
        document = NS(text='report.pdf', raw_text='report.pdf', media_kind='file', media=object(),
                      filename='report.pdf', sender='', outgoing=False, service=False)
        self.assertEqual(message_preview(document), '[File report.pdf]')
        self.assertEqual(message_preview(None), '')

    def test_raw_preview_from_a_dialog(self):
        from telethon import types
        from tg_ascii.chat_list_size import raw_preview
        from tg_ascii.i18n import set_language
        set_language('en')
        voice = types.Document(id=1, access_hash=1, file_reference=b'', date=None, mime_type='audio/ogg',
                               size=1, dc_id=1, attributes=[types.DocumentAttributeAudio(duration=3, voice=True)])
        message = NS(message='', media=types.MessageMediaDocument(document=voice), action=None, out=True)
        self.assertEqual(raw_preview(message, group=True, you='You'), 'You: [Voice message]')
        plain = NS(message='line one\nline two', media=None, action=None, out=False,
                   sender=NS(first_name='Ana'))
        self.assertEqual(raw_preview(plain, group=True), 'Ana: line one line two')
        self.assertEqual(raw_preview(plain), 'line one line two')

    def test_preview_lines_never_exceed_their_lines(self):
        from tg_ascii.tree_fit import preview_lines
        long = 'word ' * 60
        self.assertTrue(preview_lines(None, long, None, 1).endswith('…'))
        self.assertLessEqual(len(preview_lines(None, long, None, 1)), 48)
        self.assertLessEqual(len(preview_lines(None, long, None, 2)), 96)
        self.assertEqual(preview_lines(None, 'short', None, 2), 'short')
        self.assertEqual(preview_lines(None, '', None, 2), '')

    def test_backend_previews_store(self):
        from tg_ascii.chat_list_size import known_previews
        backend = NS()
        self.assertEqual(known_previews(backend), {})
        store = known_previews(backend, create=True)
        store[1] = 'x'
        self.assertEqual(known_previews(backend), {1: 'x'})
        self.assertIsNone(known_previews(object(), create=True))


def page(ids, total=None, more=False):
    return {'messages': [NS(id=ident) for ident in ids], 'total': total, 'more': more}


class SearchSessionTests(unittest.TestCase):
    def session(self):
        from tg_ascii.chat_search import SearchSession
        return SearchSession(('a', 7, None))

    def test_first_page_selects_the_newest_match(self):
        session = self.session()
        ticket, offset = session.begin('  hello   world ')
        self.assertEqual((session.query, offset), ('hello world', 0))
        self.assertEqual(session.position(), (0, 0))
        self.assertTrue(session.finish(ticket, page([30, 20, 10], total=12, more=True)))
        self.assertEqual(session.current().id, 30)
        self.assertEqual(session.position(), (1, 12))
        self.assertFalse(session.can_newer())
        self.assertTrue(session.can_older())

    def test_older_and_newer_walk_the_matches_and_load_the_next_page(self):
        session = self.session()
        ticket, _ = session.begin('x')
        session.finish(ticket, page([30, 20], total=3, more=True))
        self.assertEqual(session.older(), 'moved')
        self.assertEqual(session.position(), (2, 3))
        self.assertEqual(session.older(), 'load')
        ticket, offset = session.next_page()
        self.assertEqual(offset, 20)
        self.assertIsNone(session.next_page())  # already loading
        session.finish(ticket, page([10], total=3, more=False))
        self.assertEqual(session.current().id, 10)  # the pending move happened on arrival
        self.assertEqual(session.position(), (3, 3))
        self.assertIsNone(session.older())
        self.assertEqual(session.newer(), 'moved')
        self.assertEqual(session.newer(), 'moved')
        self.assertIsNone(session.newer())
        self.assertEqual(session.current().id, 30)

    def test_a_late_page_of_an_earlier_query_is_ignored(self):
        session = self.session()
        old, _ = session.begin('a')
        new, _ = session.begin('ab')
        self.assertFalse(session.finish(old, page([5], total=1)))
        self.assertFalse(session.fail(old))
        self.assertTrue(session.finish(new, page([], total=0)))
        self.assertIsNone(session.current())
        self.assertEqual(session.position(), (0, 0))

    def test_empty_query_and_duplicates_and_unknown_total(self):
        session = self.session()
        self.assertIsNone(session.begin('   '))
        ticket, _ = session.begin('q')
        session.finish(ticket, page([9, 8], total=None, more=True))
        self.assertEqual(session.total, 2)
        ticket, _ = session.next_page()
        session.finish(ticket, page([8, 7], total=None, more=True))
        self.assertEqual([m.id for m in session.results], [9, 8, 7])
        self.assertEqual(session.total, 3)
        self.assertTrue(session.select(2))
        self.assertFalse(session.select(5))
        self.assertEqual(session.position(), (3, 3))

    def test_failure_keeps_what_was_found(self):
        session = self.session()
        ticket, _ = session.begin('q')
        session.finish(ticket, page([3], total=2, more=True))
        session.older()
        ticket, _ = session.next_page()
        self.assertTrue(session.fail(ticket))
        self.assertTrue(session.failed)
        self.assertFalse(session.pending_move)
        self.assertEqual(session.current().id, 3)


class BackendSearchTests(unittest.IsolatedAsyncioTestCase):
    async def test_demo_search_is_newest_first_and_paged(self):
        from tg_ascii.backend import DemoBackend, Message
        backend = DemoBackend()
        backend.messages[99] = [Message(i, 'A', f'item {i} apple' if i % 2 else f'item {i}', '12:00')
                                for i in range(1, 11)]
        result = await backend.search_chat(99, 'APPLE', 0, 2)
        self.assertEqual([m.id for m in result['messages']], [9, 7])
        self.assertEqual(result['total'], 5)
        self.assertTrue(result['more'])
        result = await backend.search_chat(99, 'apple', 7, 10)
        self.assertEqual([m.id for m in result['messages']], [5, 3, 1])
        self.assertFalse(result['more'])
        self.assertEqual((await backend.search_chat(99, '  ', 0, 2))['messages'], [])

    async def test_telegram_search_keeps_the_total_of_the_chat(self):
        from telethon import types
        from tg_ascii.telegram_actions import TelegramActions

        class Found(list):
            total = 41
        found = Found([types.Message(id=12, peer_id=types.PeerUser(1), date=None, message='hi')])
        actions = TelegramActions()
        actions.client = NS(get_messages=AsyncMock(return_value=found))
        actions.resolve_missing_senders = AsyncMock()
        actions.message = lambda item: NS(id=item.id)
        with patch('tg_ascii.secret_chats.is_secret_peer', return_value=False):
            result = await actions.search_chat(5, ' hi  there ', 30, 1)
        options = actions.client.get_messages.call_args.kwargs
        self.assertEqual((options['search'], options['offset_id'], options['limit']), ('hi there', 30, 1))
        self.assertNotIn('filter', options)
        self.assertEqual(result['total'], 41)
        self.assertTrue(result['more'])
        self.assertEqual([m.id for m in result['messages']], [12])
        self.assertEqual((await actions.search_chat(5, '', 0))['messages'], [])


class SearchRoutingTests(unittest.TestCase):
    def test_classic_setting_opens_the_old_window(self):
        from tg_ascii.desktop_chat_search import open_search
        calls = []
        bar = NS(exists=lambda: True, open=lambda: calls.append('bar'))
        app = NS(active=3, chat_search_bar=bar, message_browser=lambda media: calls.append(('window', media)),
                 preferences=NS(values={'classic_chat_search': True}))
        open_search(app)
        self.assertEqual(calls, [('window', False)])
        app.preferences.values['classic_chat_search'] = False
        open_search(app)
        self.assertEqual(calls[-1], 'bar')
        app.active = None
        open_search(app)
        self.assertEqual(len(calls), 2)

    def test_search_chat_action_goes_through_the_setting(self):
        from tg_ascii.desktop_actions import DesktopActions
        with patch('tg_ascii.desktop_chat_search.open_search') as opened:
            app = NS()
            DesktopActions.search_chat(app)
        opened.assert_called_once_with(app)


class SearchBarTests(unittest.TestCase):
    def setUp(self):
        import tkinter as tk
        try:
            self.root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(str(exc))
        self.root.withdraw()

    def tearDown(self):
        self.root.destroy()

    def app(self):
        import tkinter as tk
        from tg_ascii.backend import DemoBackend, Message
        backend = DemoBackend()
        backend.messages[4] = [Message(i, 'A', f'line {i} find me' if i % 3 == 0 else f'line {i}', '12:00')
                               for i in range(1, 31)]
        jumps = []

        class Worker:
            def submit(self, coroutine, done, failed):
                try:
                    done(asyncio.run(coroutine))
                except Exception as exc:  # pragma: no cover - shown by the assertions
                    failed(exc)
                return NS(cancel=lambda: None)
        app = NS(root=self.root, ui_account='a', active=4, service=NS(backend=backend), worker=Worker(),
                 editor=tk.Text(self.root), history=None, status=tk.StringVar(self.root),
                 preferences=NS(values={}), jumps=jumps)
        return app

    def test_typing_jumps_to_the_newest_match_and_enter_goes_older(self):
        import tkinter as tk
        from tg_ascii import desktop_chat_search
        app = self.app()
        header = tk.Frame(self.root)
        header.pack()
        with patch('tg_ascii.desktop_forums.reveal_in_context',
                   side_effect=lambda app_, peer, ident, topic=None: app_.jumps.append((peer, ident))):
            bar = desktop_chat_search.install(app, self.root, header)
            self.assertFalse(bar.visible())
            self.assertTrue(self.root.bind('<Control-f>'))
            bar.open()
            self.assertTrue(bar.visible())
            bar.query.set('find me')
            bar.run()  # what the pause after typing does
            self.assertEqual(app.jumps[-1], (4, 30))
            self.assertEqual(bar.counter.get(), '1 of 10')
            for key in ('<Return>', '<Shift-Return>', '<Escape>'):
                self.assertTrue(bar.entry.bind(key), key)
            bar.older()
            bar.older()
            self.assertEqual(app.jumps[-1], (4, 24))
            self.assertEqual(bar.counter.get(), '3 of 10')
            bar.newer()
            self.assertEqual(bar.counter.get(), '2 of 10')
            bar.toggle_list()
            self.assertEqual(bar.listing.size(), 10)
            bar.listing.selection_clear(0, 'end')
            bar.listing.selection_set(9)
            bar.list_chosen()
            self.assertEqual(app.jumps[-1], (4, 3))
            self.assertEqual(bar.counter.get(), '10 of 10')
            self.assertFalse(bar._list_shown)
            bar.query.set('nothing like this')
            bar.run()
            self.assertEqual(bar.counter.get(), 'No results.')
            bar.close()
            self.assertFalse(bar.visible())
            self.assertIsNone(bar.session)

    def test_a_search_belongs_to_its_chat(self):
        import tkinter as tk
        from tg_ascii import desktop_chat_search
        app = self.app()
        header = tk.Frame(self.root)
        header.pack()
        with patch('tg_ascii.desktop_forums.reveal_in_context',
                   side_effect=lambda app_, peer, ident, topic=None: app_.jumps.append((peer, ident))):
            bar = desktop_chat_search.install(app, self.root, header)
            bar.open()
            bar.query.set('find')
            app.active = 5  # another chat opened meanwhile
            bar.run()
            self.assertEqual(app.jumps, [])
            self.assertIsNone(bar.session)
            self.assertFalse(bar.visible())
            app.active = 4
            bar.open()
            desktop_chat_search.close_search(app)
            self.assertFalse(bar.visible())


class TranslationTests(unittest.TestCase):
    def test_every_language_has_the_new_words(self):
        from tg_ascii import i18n
        from tg_ascii.translations_v511 import KEYS
        try:
            for language in i18n.LANGUAGES:
                if language == 'en':
                    continue
                i18n.set_language(language)
                for key in KEYS:
                    if key == 'Normal' and language in ('es', 'es-419', 'ca', 'ca-valencia', 'pt', 'gl', 'an',
                                                        'de', 'sv', 'nb', 'es-x-chileno', 'es-x-andaluz'):
                        continue  # the same word in these languages
                    self.assertNotEqual(i18n.tr(key), key, (language, key))
                self.assertIn('{current}', i18n.tr('{current} of {total}'))
                self.assertIn('{total}', i18n.tr('{current} of {total}'))
        finally:
            i18n.set_language('en')

    def test_size_name_matches_the_mobile_apps(self):
        from tg_ascii.translations_v511 import KEYS, values
        self.assertEqual(values('es')['Chat size'], 'Tamaño de los chats')
        self.assertEqual(values('de')['Chat size'], 'Chatgröße')
        self.assertEqual(values('ca-valencia')['Chat size'], values('ca')['Chat size'])
        self.assertNotIn('Very small', KEYS)

if __name__ == '__main__':
    unittest.main()
