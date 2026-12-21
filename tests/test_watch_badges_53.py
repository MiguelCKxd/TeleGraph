"""Chat and forum badges are read from existing responses, never a request per row."""
import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
from types import SimpleNamespace as NS
from unittest import IsolatedAsyncioTestCase, TestCase, skipUnless
from unittest.mock import AsyncMock, Mock, patch

from tg_ascii_mobile.core import Core
from tg_ascii_watch.app import SCREEN, TgAsciiWatch, chat_rows, pending_badges, spoken, tr

ROOT = Path(__file__).resolve().parents[1]


class WatchTransports(IsolatedAsyncioTestCase):
    async def test_companion_reuses_chat_badges_and_refuses_a_locked_read(self):
        core = Core(Path(self.enterContext(TemporaryDirectory())), 'iOS')
        self.addCleanup(core.loop.close)
        core.accounts = NS(current='a', services={'a': NS(backend=NS())})
        core.stage = 'ready'
        core.api_chats = AsyncMock(return_value=[dict(id=7, name='Demo', mentions=3, reactions=4, poll_votes=6, unread_mark=True),
                                                dict(id=8, name='Old')])
        core.locked = True
        self.assertIn('error', await core.watch_request(dict(op='chats')))
        core.api_chats.assert_not_awaited()
        core.locked = False
        rows = await core.watch_request(dict(op='chats'))
        core.api_chats.assert_awaited_once_with()
        self.assertEqual([r['poll_votes'] for r in rows], [6, 0])
        self.assertEqual([(r['unread_mark'], r['mentions'], r['reactions']) for r in rows],
                         [(True, 3, 4), (False, 0, 0)])

    async def test_standalone_reads_dialog_metadata_and_rejects_a_replaced_account(self):
        spec = importlib.util.spec_from_file_location('watch53', ROOT / 'watch/python/tgwatch/__init__.py')
        watch = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(watch)
        self.enterContext(patch.dict(os.environ))
        raw = NS(unread_mentions_count=3, unread_reactions_count=4, unread_poll_votes_count=6, unread_mark=True)
        dialog = NS(id=7, name='Demo', pinned=False, is_channel=False, is_group=False, entity=NS(),
                    unread_count=0, dialog=raw)
        client = watch._client = NS(_self_id=9, get_dialogs=AsyncMock(return_value=[dialog]))
        watch._ensure_client = AsyncMock(return_value=client)
        watch._load_restrictions = AsyncMock()
        watch._chat_preview = Mock(return_value='')
        row, = await watch._handle(dict(op='chats'))
        client.get_dialogs.assert_awaited_once_with(limit=40, folder=0)
        self.assertEqual((row['unread_mark'], row['mentions'], row['reactions']), (True, 3, 4))
        self.assertEqual(row['poll_votes'], 6)

        async def change_account(**kwargs):
            watch._client = NS(_self_id=10)
            return [dialog]
        client.get_dialogs.side_effect = change_account
        with self.assertRaises(PermissionError):
            await watch._handle(dict(op='chats'))


class WatchBadges(TestCase):
    def test_wear_chat_and_forum_counts_are_readable(self):
        row = dict(id=3, name='Ana', mentions=3, reactions=4, unread_mark=True)
        _, title, highlight = chat_rows([row])[0]
        self.assertTrue(highlight)
        self.assertEqual(title, 'Ana  [•]  @3  ♡4')
        self.assertEqual(spoken(title), ', '.join(['Ana', tr('unread'), '3 ' + tr('Unread mentions'),
                                                   '4 ' + tr('Unread reactions')]))
        self.assertEqual(chat_rows([dict(row, mentions=0, unread_mark=False)]), [(3, 'Ana  ♡4', True)])
        self.assertEqual(chat_rows([dict(row, reactions=0, mentions=-1, unread_mark=False)]), [(3, 'Ana', False)])
        self.assertEqual(pending_badges(dict(unread_reactions=4, reactions=4)), '  ♡4')
        self.assertEqual(pending_badges(dict(unread_reactions=0, reactions=4)), '')

    def test_wear_small_round_screen_keeps_all_counts_after_a_patch(self):
        widget = Mock()
        with patch.dict(SCREEN, width=160, font_scale=1.5):
            TgAsciiWatch.wrap_button(NS(look={}), widget, 'Long demonstration name  [32]  @2  ♡48', 11)
        native = widget._impl.native
        text = native.setText.call_args.args[0]
        self.assertIn('♡48', text)
        self.assertGreaterEqual(native.setMaxLines.call_args.args[0], len(text.splitlines()))

    @skipUnless(shutil.which('swiftc'), 'Requires Swift')
    def test_watchos_decodes_old_caches_and_speaks_both_badges(self):
        phone = (ROOT / 'watch/TGASCIIWatch/Phone.swift').read_text()
        models = phone[phone.index('struct WatchBadges'):phone.index('struct WatchTopicCursor')]
        code = '''import Foundation
enum WatchLanguage { static let current = "en" }
func L(_ es: String, _ en: String) -> String { en }
''' + models + '''
func chat(_ fields: String) throws -> ChatItem {
    let json = #"{"id":7,"name":"Ana","unread":0,"preview":"""# + fields + "}"
    return try JSONDecoder().decode(ChatItem.self, from: Data(json.utf8))
}
let old = try chat("")
precondition(old.badges.caption.isEmpty && old.spokenUnread.isEmpty && old.unreadLabel == nil)
let fresh = try chat(#","mentions":3,"reactions":4,"unread_mark":true"#)
precondition(fresh.unreadLabel == "•" && fresh.spokenUnread == "unread")
precondition(fresh.badges.caption == "@3  ♡4")
precondition(fresh.badges.spoken == "3 Unread mentions, 4 Unread reactions")
let topic = #"{"id":8,"title":"QA","unread_count":1,"unread_reactions":2,"closed":false,"can_send":true}"#
let decoded = try JSONDecoder().decode(WatchTopic.self, from: Data(topic.utf8))
precondition(decoded.badges.caption == "♡2")
let polls = try chat(#","mentions":3,"reactions":4,"poll_votes":6"#)
precondition(polls.badges.caption == "@3  ♡4  📊6")
precondition(polls.badges.spoken == "3 Unread mentions, 4 Unread reactions, 6 Unread poll votes")
let votes = #"{"id":7,"title":"Votes","unread_count":0,"unread_poll_votes":9,"closed":true,"can_send":false}"#
let pending = try JSONDecoder().decode(WatchTopic.self, from: Data(votes.utf8))
precondition(pending.badges.caption == "📊9" && pending.badges.spoken == "9 Unread poll votes")
precondition(WatchBadges(pollVotes: -1).caption.isEmpty && WatchBadges(pollVotes: 0).spoken.isEmpty)
'''
        with TemporaryDirectory() as work:
            path = Path(work) / 'main.swift'
            path.write_text(code)
            output = Path(work) / 'badges'
            subprocess.run(['swiftc', str(path), '-o', str(output)], check=True)
            subprocess.run([str(output)], check=True)
