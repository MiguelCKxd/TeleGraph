"""Guards for both native lists and Wear's compact read-only summary.

The headless Android client test runs the real Kotlin excerpt, preview and folder models.
"""
from pathlib import Path
from types import SimpleNamespace as NS
from unittest import TestCase
from unittest.mock import Mock, patch

from tg_ascii_watch import app as wear

APP = Path(__file__).resolve().parents[1] / 'native/android/App'


def view(name):
    return (APP / f'TG{name}.kt').read_text('utf-8')


class NativeList(TestCase):
    def test_both_lists_use_the_same_data_without_entering_a_chat(self):
        for name in ('ChatList', 'ModernChatList'):
            screen = view(name)
            for part in ('TGListMenuPreview(', 'TGListThumbnail(', 'excerpt.styled(', 'tgFolderBadges(',
                         'TGExpandedStoryFaces(', 'TGListStoryPull(', 'TGListStoryAvatar('):
                self.assertIn(part, screen)
        preview = view('ListPreview')
        self.assertIn('"page" to "chat_preview"', preview)
        self.assertIn('"thumb" to "1"', preview)
        self.assertIn('!it.locked && it.account == owner && it.revision == revision', preview)
        self.assertIn('!chat.protected && chat.kind != "secret"', preview)
        for action in ('openChat(', '.markRead(', '.readHistory(', 'store.conversation', '.play('):
            self.assertNotIn(action, preview)

    def test_story_faces_only_draw_the_placeholder_until_the_photo_loads(self):
        faces = view('ListStories')
        self.assertIn('TGAccountPortrait(store, me, 0, side)', faces)
        self.assertIn('TGStoryRing(group.unread, feed.modern)', faces)
        self.assertIn('TGModernChatAvatar(store, chat', faces)
        self.assertIn('TGChatAvatar(store, chat', faces)
        avatar = view('Stories').split('fun avatar(group:', 1)[1].split('fun seer(', 1)[0]
        self.assertIn('photo = it.photo.orEmpty(), isSelf = false', avatar)
        for file, function, bitmap in (('AccountEdit', 'TGAccountPortrait', 'image'),
                                       ('ChatList', 'TGChatAvatar', 'image'),
                                       ('ModernChatList', 'TGModernChatAvatar', 'photo')):
            body = view(file).split(f'fun {function}(', 1)[1].split('\n}', 1)[0]
            self.assertIn(f'.then(if ({bitmap} == null) Modifier.background(Brush.verticalGradient', body)
            self.assertEqual(body.count('Brush.verticalGradient('), 1)
            self.assertIn('ContentScale.Crop', body)
            self.assertIn('.clip(', body)

    def test_story_avatars_and_account_emoji_are_opt_in_separately(self):
        theme = view('Theme')
        self.assertIn('headerStories = flag("header_stories", false)', theme)
        self.assertIn('accountMenuStatus = string("account_menu_status", "badge")', theme)
        stories = view('ListStories')
        self.assertIn('!it.hidden && it.stories.isNotEmpty()', stories)
        self.assertIn('theme.reduceMotion', stories)
        self.assertIn('feed.stories.open(chat.id)', stories)
        self.assertNotIn('!feed.header', stories.split('fun TGListStoryAvatar(', 1)[1])
        self.assertIn('TGCompactStoryFaces(store)', view('ListHeader'))
        tabs = view('Tabs')
        self.assertIn('if (mode == "unicode") menuEmoji(', tabs)
        self.assertIn('"page" to "account_emoji"', tabs)
        self.assertIn('item(tgAccountName(account), on = account.current', tabs)
        self.assertIn('fullName.removeSuffix(number)', tabs)
        self.assertIn('status = badge, account = owner', tabs)
        self.assertNotIn('status = badge, account = account.key', tabs)
        self.assertIn('if (number.isNotEmpty()) Text(number.trim()', tabs)
        self.assertIn('store.switchKeepingPlace(account)', tabs)
        for name in ('Tabs', 'Terminal'):
            self.assertIn('TGAccountPortrait(store, account.key', view(name))
            self.assertIn('TGMenuAccountLabel(store, account, text, Modifier.weight(1f', view(name))
        for mode in ('badge', 'unicode', 'photo'):
            self.assertIn(f'TGSettingOption("{mode}"', view('Settings'))


class WearList(TestCase):
    def test_excerpt_is_safe_for_talkback_and_small_round_displays(self):
        chat = dict(id=19, name='Ana', unread=3, mentions=5, preview='Test     message', preview_formats=[])
        _, title, highlight = wear.chat_rows([chat])[0]
        self.assertTrue(highlight)
        self.assertEqual(title, 'Ana  [3]  @5\nTest message')
        self.assertIn('5 ' + wear.tr('Unread mentions'), wear.spoken(title))
        for extra in (dict(protected=True), dict(kind='secret'), dict(preview_formats=None), dict(restricted=True),
                      dict(preview_formats=[[0, 4, 'spoiler', '']]), dict(preview_formats=[None])):
            self.assertNotIn('Test', wear.chat_rows([{**chat, **extra}])[0][1])
        phone = NS(look={}, screen='chats')
        widget = Mock()
        with patch.dict(wear.SCREEN, width=160, font_scale=1.5):
            wear.TgAsciiWatch.wrap_button(phone, widget, title, 11)
        native = widget._impl.native
        text = native.setText.call_args.args[0]
        self.assertIn('@5', text)
        self.assertLess(text.splitlines().index(next(line for line in text.splitlines() if '@5' in line)),
                        native.setMaxLines.call_args.args[0])

    def test_stories_counter_never_borrows_a_different_account(self):
        app = NS(stage='ready', active_account='a', _stories_owner='a', _stories_time=10,
                 story_groups=[dict(own=False, read_max=4, stories=[dict(id=4), dict(id=5)])],
                 fresh_stories=wear.TgAsciiWatch.fresh_stories, core=NS(locked=False))
        with patch.object(wear.time, 'monotonic', return_value=19):
            self.assertIn(wear.tr('{count} new').format(count=1), wear.watch_stories_title(app))
            app.active_account = 'b'
            self.assertEqual(wear.watch_stories_title(app), wear.tr('Stories'))
            app.active_account, app.core.locked = 'a', True
            self.assertEqual(wear.watch_stories_title(app), wear.tr('Stories'))
        app.core.locked = False
        with patch.object(wear.time, 'monotonic', return_value=80):
            self.assertEqual(wear.watch_stories_title(app), wear.tr('Stories'))
