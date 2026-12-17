"""5.0.1: lists that crashed when a page repeated an entry, and screens pushed twice by a quick double tap."""
import asyncio
import pathlib
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[1]
APP = ROOT / 'native'


def read(path):
    return (APP / path).read_text(encoding='utf-8')


class RepeatedStories(unittest.TestCase):
    def test_a_peer_returning_on_a_later_page_is_listed_once(self):
        from telethon import types
        from tg_ascii_mobile import story_actions

        def story(ident):
            return types.StoryItem(id=ident, date=None, expire_date=None, media=types.MessageMediaPhoto(
                photo=types.PhotoEmpty(id=1)))

        def page(more):
            user = types.User(id=7, first_name='Ana')
            return types.stories.AllStories(
                count=1, state='s', has_more=more, chats=[], users=[user], stealth_mode=None,
                peer_stories=[types.PeerStories(peer=types.PeerUser(7), stories=[story(1)], max_read_id=0)])

        pages = iter([page(True), page(False)])

        class Client:
            async def get_peer_id(self, _):
                return 1

            async def __call__(self, request):
                return next(pages)

        with mock.patch.object(story_actions, 'story_row', lambda s, own: {'id': s.id}), \
                mock.patch.object(story_actions, '_kind', lambda media: 'photo'):
            groups = asyncio.run(story_actions.list_stories(Client()))
        self.assertEqual([g['peer'] for g in groups], [7])


class RepeatedRows(unittest.TestCase):
    def test_paged_lists_skip_rows_already_shown(self):
        self.assertIn('items.filter { member -> seen.add(member.id) }', read('android/App/TGCommunity.kt'))
        self.assertIn('found.filter { seen.insert($0.id).inserted }', read('ios/App/TGCommunity.swift'))
        self.assertIn('page.filter { seen.add("${it.peer}·${it.value}") }', read('android/App/TGReactors.kt'))
        self.assertIn('page.people.filter { seen.insert($0.id).inserted }', read('ios/App/TGReactors.swift'))

    def test_index_bindings_check_the_index(self):
        self.assertNotIn('$draft.answers[index]', read('ios/App/TGCompose.swift'))
        self.assertNotIn('$typed[index]', read('ios/App/TGSettingsAccountViews.swift'))

    def test_a_double_tap_does_not_push_the_same_screen_twice(self):
        router = read('ios/App/TGWide.swift')
        self.assertIn('static func repeats(', router)
        # Never inout on a @Published stack inside its own didSet: the write-back ran didSet forever.
        self.assertNotRegex(router, r'didSet \{[^}]*\(&(path|side|main)')
        self.assertIn('if TGHomeRouter.repeats(path, oldValue) { path.removeLast() }', router)
        for name in ('TGChatList.kt', 'TGModernChatList.kt'):
            source = read('android/App/' + name)
            push = source[source.index('fun push(route'):]
            self.assertLess(push.index('top.chat.id == route.chat.id)) return'), push.index('layers.add('))


if __name__ == '__main__':
    unittest.main()
