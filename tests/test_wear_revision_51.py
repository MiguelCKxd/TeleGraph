"""5.1: Wear OS keeps up with the chat (edits, deletions, read receipts, outbox), reads well with
TalkBack, fits small watches and larger text, and opens the chat of a tapped notification."""
import asyncio
from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase, TestCase
from unittest.mock import AsyncMock, Mock

import tg_ascii_watch.app as wear
from tg_ascii_watch.app import CHAT_SCREENS, SCREEN, TgAsciiWatch, round_wrap, spoken


def chat_app(**values):
    state = SimpleNamespace(screen='chat', open_peer=5, topic=None, messages=[], translations={},
                            look={'bubbles': True}, outbox=[], history_loaded=True, chat_error='', show_chat=Mock(),
                            toast=Mock(), chats=[])
    state.__dict__.update(values)
    state.message_text = lambda message: message.get('text', '')
    state.apply_message_change = lambda *args: TgAsciiWatch.apply_message_change(state, *args)
    state.set_outbox = lambda items: TgAsciiWatch.set_outbox(state, items)
    return state


class ChatChangesTests(TestCase):
    def test_edit_replaces_the_message_and_forgets_its_old_translation(self):
        app = chat_app(messages=[{'id': 1, 'text': 'hola'}, {'id': 2, 'text': 'adios'}], translations={'1': 'hello'})
        TgAsciiWatch.on_event(app, {'type': 'edit', 'data': {'peer': 5, 'message': {'id': 1, 'text': 'hola!'}}})
        self.assertEqual(app.messages[0]['text'], 'hola!')
        self.assertNotIn('1', app.translations)
        app.show_chat.assert_called_once_with(scroll_to_latest=False)

    def test_delete_and_read_receipts(self):
        app = chat_app(messages=[{'id': 1, 'out': True}, {'id': 2, 'out': True}, {'id': 3}])
        TgAsciiWatch.on_event(app, {'type': 'read', 'data': {'peer': 5, 'max_id': 1}})
        self.assertTrue(app.messages[0]['read'])
        self.assertNotIn('read', app.messages[1])
        TgAsciiWatch.on_event(app, {'type': 'delete', 'data': {'peer': 5, 'ids': [2]}})
        self.assertEqual([item['id'] for item in app.messages], [1, 3])
        self.assertEqual(app.show_chat.call_count, 2)
        # Another chat's changes, or a repeated receipt, draw nothing.
        TgAsciiWatch.on_event(app, {'type': 'delete', 'data': {'peer': 6, 'ids': [1]}})
        TgAsciiWatch.on_event(app, {'type': 'read', 'data': {'peer': 5, 'max_id': 1}})
        self.assertEqual(app.show_chat.call_count, 2)

    def test_messages_behind_the_contact_card_are_kept_but_not_drawn(self):
        app = chat_app(screen='contact_card', messages=[{'id': 1}])
        self.assertIn('contact_card', CHAT_SCREENS)
        TgAsciiWatch.on_event(app, {'type': 'message', 'data': {'peer': 5, 'message': {'id': 2}}})
        self.assertEqual([item['id'] for item in app.messages], [1, 2])
        app.show_chat.assert_not_called()

    def test_outbox_shows_only_this_thread(self):
        app = chat_app()
        items = [{'key': 'a', 'text': 'hola', 'thread_root': None}, {'key': 'b', 'text': 'x', 'thread_root': 9},
                 {'key': 'c', 'text': '', 'thread_root': None, 'error': 'Too big', 'files': ['f']}]
        TgAsciiWatch.on_event(app, {'type': 'outbox', 'data': {'peer': 5, 'items': items}})
        self.assertEqual([item['key'] for item in app.outbox], ['a', 'c'])
        self.assertEqual(app.outbox[1]['error'], 'Too big')
        self.assertTrue(app.outbox[1]['files'])
        TgAsciiWatch.on_event(app, {'type': 'outbox', 'data': {'peer': 5, 'items': items}})
        app.show_chat.assert_called_once_with()


class TalkBackTests(TestCase):
    def test_markers_are_read_as_words(self):
        self.assertIsNone(spoken('Ana'))
        self.assertEqual(spoken('Ana  [3]'), 'Ana, 3 ' + wear.tr('unread'))
        self.assertEqual(spoken('Ana  [•]'), 'Ana, ' + wear.tr('unread'))
        self.assertEqual(spoken('< Ana  ○'), wear.tr('Volver') + ', Ana, ' + wear.tr('Sin conexion'))
        self.assertEqual(spoken('↻ Grupo'), 'Grupo')


class ScreenWidthTests(TestCase):
    def tearDown(self):
        SCREEN.update(width=0, font_scale=1.0)

    def test_small_watches_and_larger_text_wrap_shorter_lines(self):
        text = 'Escanea este codigo desde Telegram en otro dispositivo'
        SCREEN.update(width=227, font_scale=1.0)
        normal = max(len(line) for line in round_wrap(text, 11).split('\n'))
        SCREEN.update(width=192, font_scale=1.0)
        small = max(len(line) for line in round_wrap(text, 11).split('\n'))
        SCREEN.update(width=227, font_scale=1.3)
        large = max(len(line) for line in round_wrap(text, 11).split('\n'))
        self.assertLess(small, normal)
        self.assertLess(large, normal)
        # Every line fits: 0.6 em per character, in dp, inside the side margins.
        for width, scale, chars in ((192, 1.0, small), (227, 1.3, large)):
            self.assertLessEqual(chars * 0.6 * 11 * 96 / 72 * scale, width - 2 * wear.SIDE)


class AccentsTests(TestCase):
    def test_accents_have_a_way_back_and_return_to_where_they_came_from(self):
        app = SimpleNamespace(screen='login', run=Mock(), close_logos=Mock(), page=Mock(),
                              label=Mock(), button=Mock(side_effect=lambda text, action, **kwargs: (text, action)))
        app.close_accents = lambda: TgAsciiWatch.close_accents(app)
        TgAsciiWatch.show_accents(app)
        self.assertEqual(app.screen, 'accents')
        back = app.page.call_args.args[0]
        back[1]()
        app.close_logos.assert_called_once()
        app.page.call_args.args[2][1]()  # Default
        app.run.call_args.kwargs['done'](None)
        self.assertEqual(app.close_logos.call_count, 2)


class SendTests(TestCase):
    def test_the_field_empties_at_once_and_the_text_comes_back_if_it_fails(self):
        fields = []

        def text_input(**kwargs):
            field = SimpleNamespace(value=kwargs.get('value', ''), on_confirm=kwargs.get('on_confirm'))
            fields.append(field)
            return field
        buttons = {}

        def button(text, action, **kwargs):
            buttons[text] = action
            return SimpleNamespace(text=text)
        app = chat_app(navigation=1, chat_ready=True, chat_draft='', open_name='Ana', open_kind='user',
                       core=SimpleNamespace(connection='online', native_voice=None, account='a'), active_account='a',
                       main_window=SimpleNamespace(content=None), text_input=text_input, button=button,
                       label=Mock(), page=Mock(), loop=SimpleNamespace(create_task=Mock()), run=Mock(),
                       colour=lambda value: value, saved_position=lambda key: None, close_chat=Mock(),
                       show_contact_card=Mock(), start_secret_chat=Mock(), load_older=Mock(), load_sender=Mock())
        app.chat_title = lambda: TgAsciiWatch.chat_title(app)
        app.show_chat = lambda **kwargs: TgAsciiWatch.show_chat(app, **kwargs)
        original, toga = wear.restore_chat_scroll, wear.toga
        wear.restore_chat_scroll = Mock()
        wear.toga = SimpleNamespace(Box=Mock(), ScrollContainer=type('ScrollContainer', (), {}))
        try:
            app.show_chat()
            fields[-1].value = 'hola'
            buttons[wear.tr('Enviar')]()
            self.assertEqual(fields[-1].value, '')
            self.assertEqual(app.chat_draft, '')
            self.assertEqual(app.run.call_args.kwargs['text'], 'hola')
            buttons[wear.tr('Enviar')]()  # A second tap has nothing left to send.
            self.assertEqual(app.run.call_count, 1)
            app.run.call_args.kwargs['failed']('Sin red')
            app.toast.assert_called_with('Sin red')
            self.assertEqual(app.chat_draft, 'hola')
            self.assertEqual(fields[-1].value, 'hola')
        finally:
            wear.restore_chat_scroll, wear.toga = original, toga


class NotificationRouteTests(IsolatedAsyncioTestCase):
    def watch(self, route, **values):
        loop = asyncio.get_running_loop()
        state = SimpleNamespace(core=SimpleNamespace(locked=False), stage='ready', active_account='a', voice=None,
                                open_peer=None, screen='chats', chats=[{'id': 7, 'name': 'Ana'}],
                                call=AsyncMock(return_value=route), open_chat=Mock(), show_chat=Mock(),
                                tasks=[])
        state.loop = SimpleNamespace(create_task=lambda coro: state.tasks.append(loop.create_task(coro)))
        state.__dict__.update(values)
        return state

    async def test_tapped_notification_opens_its_chat(self):
        app = self.watch({'account': 'a', 'peer': 7})
        TgAsciiWatch.open_notification_chat(app)
        await asyncio.gather(*app.tasks)
        app.call.assert_awaited_once_with('take_notification_chat')
        app.open_chat.assert_called_once_with({'id': 7, 'name': 'Ana'})
        self.assertFalse(app._taking_route)

    async def test_other_account_or_recording_opens_nothing(self):
        app = self.watch({'account': 'b', 'peer': 7})
        TgAsciiWatch.open_notification_chat(app)
        await asyncio.gather(*app.tasks)
        app.open_chat.assert_not_called()
        busy = self.watch({'account': 'a', 'peer': 7}, voice={'recording': True})
        TgAsciiWatch.open_notification_chat(busy)
        busy.call.assert_not_called()

    async def test_same_chat_behind_details_comes_back(self):
        app = self.watch({'account': 'a', 'peer': 7}, open_peer=7, screen='message_dates')
        TgAsciiWatch.open_notification_chat(app)
        await asyncio.gather(*app.tasks)
        app.open_chat.assert_not_called()
        app.show_chat.assert_called_once_with()
