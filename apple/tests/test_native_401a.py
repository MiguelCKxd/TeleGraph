"""4.0.1, points 1–7 of PLAN-4.0.1.md: the chat list, the navigation and typing in the native designs.

Most of it is drawn by SwiftUI and Compose, which these tests cannot run; they check the core's side,
the measuring tool and that the pieces the screens rely on are still there.
"""
import importlib.util
from pathlib import Path
import re
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
IOS = ROOT / 'native' / 'ios' / 'App'
ANDROID = ROOT / 'native' / 'android' / 'App'


def read(path):
    return path.read_text('utf-8')


def load_perf():
    spec = importlib.util.spec_from_file_location('native_perf', ROOT / 'tools' / 'native_perf.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Typing(unittest.TestCase):
    """Point 1: a key typed no longer redraws the whole chat."""

    def test_the_tool_types_into_the_composer_and_reads_the_frames(self):
        perf = load_perf()
        target = perf.Android.__new__(perf.Android)
        calls = []
        target.shell = lambda *args: calls.append(args) or ''
        ms = 1_000_000
        target.framestats = lambda frames: frames.update({str(len(frames)): {
            'Vsync': '0', 'SyncQueued': str(3 * ms), 'SyncStart': str(3 * ms), 'SwapBuffers': str(5 * ms)}})
        found = target.typing(12)
        self.assertEqual(found['keys'], 12)
        self.assertEqual(sum(1 for call in calls if call[:2] == ('input', 'text')), 12)
        self.assertIn(('dumpsys', 'gfxinfo', perf.PACKAGE, 'reset'), calls)
        self.assertIn('p50 3.0 ms', found['UI thread'])
        with mock.patch.object(perf, 'Android') as android:
            android.return_value.typing.return_value = {'keys': 5}
            with mock.patch('builtins.print'):
                perf.main(['android', 'typing', '--keys', '5'])
            android.return_value.typing.assert_called_once_with(5)

    def test_ios_publishes_the_text_only_when_the_screen_draws_something_else(self):
        swift = read(IOS / 'TGConversation.swift')
        self.assertNotRegex(swift, r'@Published[^\n]*var composerText')
        self.assertIn('if Self.blank(newValue) != Self.blank(typedText) || !composerFormats.isEmpty { objectWillChange.send() }', swift)
        # Emoji and formatting are assigned only when they change: each assignment redraws the chat.
        self.assertIn('if composerEmoji != emoji { composerEmoji = emoji }', swift)

    def test_android_keeps_the_typed_text_out_of_the_state_until_it_matters(self):
        kotlin = read(ANDROID / 'TGConversation.kt')
        self.assertIn('private var typed: String? = null', kotlin)
        # Whatever reads the text takes it into the state first.
        for function in ('private fun close(releaseSection: Boolean)', 'fun composeInput(', 'fun applyComposeAI(', 'suspend fun saveDraft()',
                         'fun startEditing(', 'suspend fun submit(', 'fun insertEmoji(', 'fun format('):
            body = kotlin[kotlin.index(function):]
            body = body[:body.index('\n    }\n')]
            self.assertIn('settle()', body, function)
        self.assertRegex(kotlin, r'delay\(800\)\s*settle\(\)\s*saveDraft\(\)')
        # A draft from elsewhere compares against what is really in the composer.
        draft = kotlin[kotlin.index('"draft" -> if (mine)'):]
        self.assertLess(draft.index('settle()'), draft.index('mutable.update'))


if __name__ == '__main__':
    unittest.main()


class Activity(unittest.TestCase):
    """Point 3: what someone is doing, in place of the last message, and online on the photo."""

    def test_each_send_action_has_its_code(self):
        from telethon import types
        from tg_ascii_mobile.chat_activity import action_code
        self.assertEqual(action_code(types.SendMessageTypingAction()), 'typing')
        self.assertEqual(action_code(types.SendMessageRecordAudioAction()), 'voice')
        self.assertEqual(action_code(types.SendMessageUploadPhotoAction(progress=10)), 'photo')
        self.assertEqual(action_code(types.SendMessageRecordRoundAction()), 'round')
        self.assertEqual(action_code(types.SendMessageChooseStickerAction()), 'sticker')
        self.assertEqual(action_code(types.SendMessageHistoryImportAction(progress=1)), 'media')
        self.assertIsNone(action_code(types.SendMessageCancelAction()))

    def test_the_handler_notes_the_action_of_each_chat_before_the_core_reports_it(self):
        import asyncio
        from telethon import events, types
        from telethon.utils import get_peer_id
        from tg_ascii_mobile.chat_activity import action_of, install

        class Client:
            def __init__(self):
                self.handlers = []

            def add_event_handler(self, handler, event):
                self.handlers.append((handler, event))

        client = install(Client())
        (note, event), = client.handlers
        self.assertIsInstance(event, events.Raw)
        run = asyncio.run
        run(note(types.UpdateUserTyping(user_id=7, action=types.SendMessageRecordAudioAction())))
        run(note(types.UpdateChatUserTyping(chat_id=5, from_id=types.PeerUser(7),
                                            action=types.SendMessageUploadDocumentAction(progress=0))))
        run(note(types.UpdateChannelUserTyping(channel_id=9, from_id=types.PeerUser(7),
                                               action=types.SendMessageUploadVideoAction(progress=0))))
        self.assertEqual(action_of(client, 7), 'voice')
        self.assertEqual(action_of(client, -5), 'file')
        self.assertEqual(action_of(client, get_peer_id(types.PeerChannel(9))), 'video')
        run(note(types.UpdateUserTyping(user_id=7, action=types.SendMessageCancelAction())))
        self.assertEqual(action_of(client, 7), 'typing')
        self.assertEqual(action_of(object(), 7), 'typing')
        # Anything else goes by untouched.
        run(note(types.UpdateUserStatus(user_id=7, status=types.UserStatusOnline(expires=0))))
        self.assertEqual(action_of(client, 7), 'typing')

    def test_the_handler_forgets_the_oldest_chats(self):
        import asyncio
        from telethon import types
        from tg_ascii_mobile import chat_activity

        class Client:
            def add_event_handler(self, handler, event):
                self.note = handler

        client = chat_activity.install(Client())
        with mock.patch.object(chat_activity, 'LIMIT', 3):
            for user in range(1, 6):
                asyncio.run(client.note(types.UpdateUserTyping(user_id=user, action=types.SendMessageTypingAction())))
        self.assertEqual(list(client.tg_activity_actions), [3, 4, 5])

    def test_the_core_puts_the_action_on_the_typing_event(self):
        core = read(ROOT / 'src' / 'tg_ascii_mobile' / 'core.py')
        self.assertIn("return install(TelegramClient(session, api_id, api_hash, **options))", core)
        self.assertIn("'action': action_of(getattr(self.backend, 'client', None), peer)", core)
        self.assertIn("'color': getattr(folder, 'color', None)", core)

    def test_the_lists_keep_the_action_and_say_it(self):
        codes = ('voice', 'round', 'video', 'photo', 'file', 'sticker', 'game', 'location', 'contact', 'media')
        for path in (IOS / 'TGChats.swift', ANDROID / 'TGChats.kt'):
            text = read(path)
            for code in codes:
                self.assertIn(f'"{code}"', text, path.name)
        swift, kotlin = read(IOS / 'TGChats.swift'), read(ANDROID / 'TGChats.kt')
        self.assertIn('event.data["action"]?.string ?? actions[peer] ?? "typing"', swift)
        self.assertIn('action ?: old.actions[peer] ?: "typing"', kotlin)
        for path in (IOS / 'TGChatListView.swift', IOS / 'TGModern.swift', ANDROID / 'TGChatList.kt', ANDROID / 'TGModernChatList.kt'):
            text = read(path)
            self.assertIn('activity(chat.id, store', text, path.name)
            self.assertIn('online: theme.listActivity && chat.online', text.replace('online = theme', 'online: theme'), path.name)

    def test_the_keys_the_lists_say_are_translated(self):
        from tg_ascii_mobile import strings
        swift = read(IOS / 'TGChats.swift')
        keys = re.findall(r'return "([^"]+…)"', swift)
        self.assertEqual(len(keys), 11)
        self.assertLessEqual(set(keys), set(strings.NATIVE_LIST_KEYS))


class FolderTags(unittest.TestCase):
    """Point 4: the folders under each chat, as Telegram's folder tags."""

    def test_the_option_is_off_until_chosen(self):
        from tg_ascii_mobile.native_ui import native_options
        self.assertFalse(native_options({})['folder_tags'])
        self.assertTrue(native_options({'folder_tags': True})['folder_tags'])
        self.assertFalse(native_options({'folder_tags': 'yes'})['folder_tags'])

    def test_both_platforms_read_the_colour_and_draw_the_tags(self):
        swift, kotlin = read(IOS / 'TGChats.swift'), read(ANDROID / 'TGChats.kt')
        self.assertIn('raw: item["color"]?.int', swift)
        self.assertIn('item.optInt("color")', kotlin)
        self.assertIn('func tags(', swift)
        self.assertIn('fun tags(', kotlin)
        for text in (swift, kotlin):
            self.assertIn('E15052', text)
        self.assertIn('TGFolderTags(store: store, tags: tags, modern: false)', read(IOS / 'TGChatListView.swift'))
        self.assertIn('TGFolderTags(store: store, tags: tags, modern: true)', read(IOS / 'TGModern.swift'))
        self.assertIn('TGFolderTags(tags, modern = false)', read(ANDROID / 'TGChatList.kt'))
        self.assertIn('TGFolderTags(tags, modern = true)', read(ANDROID / 'TGModernChatList.kt'))


class ContactCardZoom(unittest.TestCase):
    """Point 7: Moderno's contact card grows from the touched row and shrinks back into it."""

    def test_ios_zooms_from_the_marked_row_on_one_column(self):
        wide, modern, contacts = read(IOS / 'TGWide.swift'), read(IOS / 'TGModern.swift'), read(IOS / 'TGContacts.swift')
        self.assertIn('guard modern, !router.wide, !theme.reduceMotion else { return nil }', wide)
        self.assertIn('destination(route).tgZoom(chat.id, in: hero.space, true)', wide)
        self.assertIn('.tgHeroSource(hero, chat.id)', modern)
        self.assertIn('hero?.mark(chat.id); path.append(.profile(chat))', modern)
        self.assertIn('.tgHeroSource(hero, contact.id)', contacts)
        self.assertIn('hero?.mark(contact.id); navigate(.profile(', contacts)

    def test_android_grows_the_layer_from_the_marked_row(self):
        tabs, home, contacts = read(ANDROID / 'TGTabs.kt'), read(ANDROID / 'TGModernChatList.kt'), read(ANDROID / 'TGContactsViews.kt')
        self.assertIn('fun take(id: Long): Rect?', tabs)
        self.assertIn('private class TGModernLayer(val id: Int, val route: TGModernRoute, val from: Rect? = null)', home)
        self.assertIn('heroes.takeIf { !wide && !theme.reduceMotion }', home)
        # 4.3: the marked chat header is also a valid origin for the profile card.
        self.assertIn('(route as? TGModernRoute.Profile)?.let { hero?.take(it.chat.id) }', home)
        self.assertIn('profile = { hero?.mark(it.id); open(TGModernRoute.Profile(it)) }', home)
        self.assertIn('hero?.mark(contact.id)', contacts)
        self.assertIn('.tgHeroSource(hero, contact.id)', contacts)
