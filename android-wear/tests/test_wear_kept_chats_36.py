"""3.6: Wear OS shows the chats it keeps while Telegram connects, and opens a chat tapped meanwhile."""
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock

from tg_ascii_watch.app import TgAsciiWatch


def app(**values):
    state = SimpleNamespace(navigation=3, stage='loading', active_account='a', screen=None, chats=[],
                            show_chats=Mock(), show_note=Mock(), toast=Mock(), open_chat=Mock(),
                            open_notification_chat=Mock())
    state.__dict__.update(values)
    state.core = SimpleNamespace(account='a', stage='loading', locked=False)
    state.show_note.side_effect = lambda text: setattr(state, 'screen', 'note')
    state.run = Mock()
    state.show_kept_chats = lambda: TgAsciiWatch.show_kept_chats(state)
    state.open_list_chat = lambda *args: TgAsciiWatch.open_list_chat(state, *args)
    state.update_chat_list = Mock()
    return state


class WearKeptChats(TestCase):
    def test_connecting_shows_the_kept_list(self):
        watch = app()
        TgAsciiWatch.route(watch)
        watch.show_note.assert_called_once()
        method = watch.run.call_args.args[0]
        self.assertEqual(method, 'chats')
        watch.run.call_args.kwargs['done']([{'id': 1, 'name': 'Ana'}])
        self.assertEqual(watch.chats, [{'id': 1, 'name': 'Ana'}])
        watch.show_chats.assert_called_once()

    def test_kept_list_arriving_late_does_not_replace_a_newer_screen(self):
        watch = app()
        TgAsciiWatch.route(watch)
        done = watch.run.call_args.kwargs['done']
        watch.navigation += 1  # the account became ready, or another screen opened
        done([{'id': 1}])
        watch.show_chats.assert_not_called()
        watch.stage, watch.navigation = 'ready', 3
        done([{'id': 1}])
        watch.show_chats.assert_not_called()

    def test_no_account_yet_shows_only_the_note(self):
        watch = app(active_account=None)
        TgAsciiWatch.route(watch)
        watch.run.assert_not_called()

    def test_chat_tapped_while_connecting_opens_once_ready(self):
        watch = app(screen='chats', chats=[{'id': 7, 'name': 'Ana'}])
        TgAsciiWatch.open_list_chat(watch, 'a', 7)
        watch.open_chat.assert_not_called()
        watch.toast.assert_called_once()
        watch.stage = 'ready'
        TgAsciiWatch.got_chats(watch, [{'id': 7, 'name': 'Ana'}])
        watch.open_chat.assert_called_once_with({'id': 7, 'name': 'Ana'})
        self.assertIsNone(watch.pending_open)


class WearAccountsRestore(TestCase):
    def test_only_the_watch_restores_other_accounts_in_background(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from tg_ascii_mobile.core import Core
        for system, expected in (('Wear OS', True), ('Android', False)):
            with self.subTest(system=system), TemporaryDirectory() as folder:
                core = Core(Path(folder), system)
                try:
                    core.make_accounts()
                    self.assertIs(core.accounts.restore_in_background, expected)
                finally:
                    core.loop.close()
