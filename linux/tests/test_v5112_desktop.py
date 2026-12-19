"""5.1.1 (2) on desktop: «Tamaño de las fotos» in the chat list and «Reenviado de» opening the original."""
import asyncio
import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, Mock, patch

from telethon import errors, types

from tg_ascii import forward_origin
from tg_ascii.backend import Chat, Message


class PhotoSizeTests(unittest.TestCase):
    def test_photo_size_is_a_bounded_percentage(self):
        from tg_ascii.chat_list_size import photo_size
        cases = {None: 100, 'large': 100, True: 100, float('nan'): 100, 63: 70, 152: 150, 102: 100, 107: 105,
                 135.0: 135, float('inf'): 150}
        for stored, expected in cases.items():
            self.assertEqual(photo_size({'list_avatar_size': stored}), expected, stored)
        self.assertEqual(photo_size({}), 100)
        self.assertEqual(photo_size(None), 100)

    def test_the_photo_follows_both_percentages_and_the_space_only_the_chat_size(self):
        from tg_ascii.chat_list_size import metrics
        self.assertEqual(metrics({'list_avatar_size': 100})['avatar'], 46)
        self.assertEqual(metrics({'list_avatar_size': 150})['avatar'], 69)
        self.assertEqual(metrics({'list_avatar_size': 70})['avatar'], 32)
        self.assertEqual(metrics({'list_size': 150, 'list_avatar_size': 150})['avatar'], 104)
        self.assertEqual(metrics({'list_size': 70, 'list_avatar_size': 70})['avatar'], 23)
        self.assertEqual(metrics({'list_avatar_size': 150})['padding'], metrics({})['padding'])
        # The photo alone does not change the text: only the chat size and the lines do.
        self.assertEqual(metrics({'list_avatar_size': 150})['scale'], metrics({})['scale'])
        photos = [metrics({'list_avatar_size': size})['avatar'] for size in range(70, 155, 5)]
        self.assertEqual(photos, sorted(photos))
        self.assertEqual(len(set(photos)), len(photos))

    def test_a_bigger_photo_makes_the_row_taller_instead_of_overflowing(self):
        from tg_ascii.chat_list_size import row_height
        self.assertEqual(row_height({'list_avatar_size': 150}, 15), 69 + 16)
        self.assertEqual(row_height({'list_avatar_size': 70}, 15), 3 * 15 + 16)  # the text decides
        self.assertEqual(row_height({'list_size': 150, 'list_avatar_size': 150}, 15), 104 + 24)


class PhotoSizePreferencesTests(unittest.TestCase):
    def preferences(self, stored):
        from tg_ascii.preferences import Preferences
        folder = tempfile.mkdtemp()
        Path(folder, 'preferences.json').write_text(json.dumps(stored), encoding='utf-8')
        return Preferences(folder), folder

    def test_stored_values_are_read_bounded_and_saved(self):
        from tg_ascii.preferences import Preferences
        for stored, expected in (({}, 100), ({'list_avatar_size': 120}, 120), ({'list_avatar_size': 500}, 150),
                                 ({'list_avatar_size': 'big'}, 100), ({'list_avatar_size': 72}, 70)):
            preferences, _ = self.preferences(stored)
            self.assertEqual(preferences.values['list_avatar_size'], expected, stored)
        preferences, folder = self.preferences({})
        preferences.save({'list_avatar_size': 135, 'list_size': 80})
        again = Preferences(folder).values
        self.assertEqual((again['list_avatar_size'], again['list_size']), (135, 80))

    def test_photo_size_is_an_appearance_setting(self):
        from tg_ascii.interface_store import APPEARANCE_KEYS
        self.assertIn('list_avatar_size', APPEARANCE_KEYS)


class PhotoSizeFitTests(unittest.TestCase):
    """Nothing spills out of a row or over another at the ends of both sliders, with 1 and 4 lines,
    with and without folder tags: the text adapts, and where it cannot shrink more the row grows."""

    def setUp(self):
        import tkinter as tk
        try:
            self.root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(str(exc))
        self.root.geometry('300x400')

    def tearDown(self):
        self.root.destroy()

    def test_every_combination_fits_its_row(self):
        from tkinter import ttk
        from tg_ascii.chat_list_size import metrics, row_height
        from tg_ascii.desktop import Desktop
        from tg_ascii.tree_fit import _measure, preview_lines, reserve_lines, text_width, wrap_label
        tree = ttk.Treeview(self.root, show='tree')
        tree.pack(fill='both', expand=True)
        self.root.update()
        app = NS(root=self.root, chat_list=tree, font_family='Courier', preferences=NS(values={'font_size': 10}))
        name, keep = 'Un nombre de chat bastante largo para una lista estrecha', ' [123]'
        message = 'Último mensaje largo que ocupa más de una línea en la lista de chats ' * 3
        for size in (70, 100, 150):
            for photo in (70, 100, 150):
                for lines in (1, 4):
                    for tags in (False, True):
                        values = {'list_size': size, 'list_avatar_size': photo, 'preview_lines': lines}
                        m = metrics(values, tags)
                        linespace = Desktop.chat_list_font(app, m['scale'])
                        height = row_height(values, linespace, tags)
                        case = (size, photo, lines, tags)
                        self.assertGreaterEqual(height, m['text_lines'] * linespace + 2 * m['padding'], case)
                        self.assertGreaterEqual(height, m['avatar'] + 2 * m['padding'], case)
                        tree._avatar_px = m['avatar']
                        width = text_width(tree)
                        face = _measure(tree)['font']
                        title = wrap_label(tree, name + keep, width, max_lines=1, keep=keep)
                        body = reserve_lines(preview_lines(tree, message, width, m['lines']), m['lines'])
                        row = [title, *body.split('\n')] + (['Trabajo · Familia'] if tags else [])
                        self.assertEqual(len(row), m['text_lines'], case)
                        self.assertTrue(title.endswith(keep), case)
                        self.assertTrue(all(face.measure(part) <= width for part in row[:-1] if part), case)

    def test_at_100_and_100_the_row_is_telegram_desktops(self):
        from tg_ascii.chat_list_size import metrics, row_height
        m = metrics({'list_size': 100, 'list_avatar_size': 100})
        self.assertEqual((m['avatar'], m['padding']), (46, 8))
        self.assertEqual(row_height({}, 14), 62)


class ForwardNameTests(unittest.TestCase):
    def test_name_from_the_entities_the_cache_or_the_hidden_sender(self):
        channel = types.Channel(5, 'News', types.ChatPhotoEmpty(), datetime.now(timezone.utc), broadcast=True)
        header = types.MessageFwdHeader(date=datetime.now(timezone.utc), from_id=types.PeerChannel(5), channel_post=9)
        self.assertEqual(forward_origin.forward_name(NS(fwd_from=header, forward=NS(chat=channel, sender=None))), 'News')
        self.assertEqual(forward_origin.forward_name(NS(fwd_from=header, forward=None), {-1000000000005: 'Cached'}),
                         'Cached')
        hidden = types.MessageFwdHeader(date=datetime.now(timezone.utc), from_name='  Ana   García ')
        self.assertEqual(forward_origin.forward_name(NS(fwd_from=hidden, forward=None)), 'Ana García')
        self.assertEqual(forward_origin.forward_name(NS(fwd_from=None)), '')
        self.assertTrue(forward_origin.forward_name(NS(fwd_from=types.MessageFwdHeader(date=None))))

    def test_the_converted_message_keeps_the_name(self):
        from tg_ascii.backend import TelegramBackend
        client = AsyncMock()
        client.add_event_handler = Mock()
        backend = TelegramBackend(client)
        msg = NS(id=1, out=False, sender_id=7, sender=types.User(7, first_name='Alice'), raw_text='hello',
                 date=datetime.now(timezone.utc), fwd_from=NS(from_id=types.PeerUser(99), from_name='Other'))
        result = backend.message(msg)
        self.assertEqual((result.forward_from, result.forwarded, result.sender), ('Other', True, 'Alice'))
        plain = backend.message(NS(id=2, out=False, sender_id=7, sender=types.User(7, first_name='Alice'),
                                   raw_text='hi', date=datetime.now(timezone.utc)))
        self.assertEqual(plain.forward_from, '')

    def test_the_offline_copy_keeps_the_name(self):
        from tg_ascii.tl_codec import decode_record, encode_record
        message = Message(3, 'Alice', 'hello', '12:00', forward_from='News')
        self.assertEqual(decode_record(Message, encode_record(message)).forward_from, 'News')
        # A copy written before 5.1.1 (2) has no such field.
        record = encode_record(message)
        record.pop('forward_from')
        self.assertEqual(decode_record(Message, record).forward_from, '')


def header(**values):
    return types.MessageFwdHeader(date=datetime.now(timezone.utc), **values)


class OriginTests(unittest.TestCase):
    def test_where_each_kind_of_forward_leads(self):
        origin = forward_origin.origin
        self.assertEqual(origin(header(from_id=types.PeerChannel(5), channel_post=9), 1, 1), (types.PeerChannel(5), 9))
        self.assertEqual(origin(header(from_id=types.PeerUser(8)), 1, 2), (types.PeerUser(8), None))
        saved = header(from_id=types.PeerUser(8), saved_from_peer=types.PeerChat(4), saved_from_msg_id=30)
        self.assertEqual(origin(saved, 77, 77), (types.PeerChat(4), 30))       # in Saved Messages
        self.assertEqual(origin(saved, 12, 77), (types.PeerUser(8), None))     # elsewhere: not a shared id
        shared = header(saved_from_peer=types.PeerChannel(6), saved_from_msg_id=31)
        self.assertEqual(origin(shared, 12, 77), (types.PeerChannel(6), 31))
        self.assertEqual(origin(header(from_name='Hidden'), 1, 1), (None, None))
        self.assertEqual(origin(None, 1, 1), (None, None))

    def test_private_notice_of_a_group_or_a_channel(self):
        self.assertEqual(forward_origin.private_notice(types.PeerChat(4)), forward_origin.PRIVATE_GROUP)
        self.assertEqual(forward_origin.private_notice(types.PeerChannel(4), NS(megagroup=True)), forward_origin.PRIVATE_GROUP)
        self.assertEqual(forward_origin.private_notice(types.PeerChannel(4)), forward_origin.PRIVATE_CHANNEL)


CHANNEL = -1000000000005


def backend(raw, resolved=None, post=None):
    """A fake backend: ``checked_message`` answers the forwarded copy, then the original post."""
    fake = NS(client=NS(_self_id=77))
    answers = {(10, 1): raw}

    async def checked_message(peer, ident):
        value = answers.get((peer, ident), post if peer == CHANNEL else None)
        if isinstance(value, BaseException) or (isinstance(value, type) and issubclass(value, BaseException)):
            raise value
        if value is None:
            raise ValueError('This message is no longer available in this chat.')
        return value

    async def resolve_chat(value):
        if isinstance(resolved, BaseException) or (isinstance(resolved, type) and issubclass(resolved, BaseException)):
            raise resolved
        if resolved is None:
            raise ValueError('Cannot find any entity')
        return resolved

    fake.checked_message = AsyncMock(side_effect=checked_message)
    fake.resolve_chat = AsyncMock(side_effect=resolve_chat)
    return fake


def run(coroutine):
    return asyncio.run(coroutine)


class ResolveTests(unittest.TestCase):
    def setUp(self):
        self.channel = Chat(CHANNEL, 'News', kind='channel', member=False,
                            entity=types.Channel(5, 'News', types.ChatPhotoEmpty(), datetime.now(timezone.utc), broadcast=True))
        self.post = NS(id=9)

    def raw(self, **values):
        return NS(id=1, fwd_from=header(**values), forward=None)

    def test_a_channel_post_opens_the_channel_at_the_post(self):
        fake = backend(self.raw(from_id=types.PeerChannel(5), channel_post=9), self.channel, self.post)
        self.assertEqual(run(forward_origin.resolve(fake, [], 10, 1)), {'chat': self.channel, 'message': 9})
        fake.resolve_chat.assert_awaited_once_with(types.PeerChannel(5))

    def test_a_chat_already_in_the_list_is_not_resolved_again(self):
        known = Chat(CHANNEL, 'News', kind='channel', member=True)
        fake = backend(self.raw(from_id=types.PeerChannel(5), channel_post=9), None, self.post)
        self.assertEqual(run(forward_origin.resolve(fake, [known], 10, 1)), {'chat': known, 'message': 9})
        fake.resolve_chat.assert_not_awaited()

    def test_a_person_opens_their_chat(self):
        person = Chat(8, 'Bea', kind='user')
        fake = backend(self.raw(from_id=types.PeerUser(8)), person)
        self.assertEqual(run(forward_origin.resolve(fake, [], 10, 1)), {'chat': person, 'message': None})

    def test_a_hidden_sender_shows_telegrams_notice(self):
        fake = backend(self.raw(from_name='Somebody'))
        self.assertEqual(run(forward_origin.resolve(fake, [], 10, 1)),
                         {'notice': forward_origin.HIDDEN, 'reason': 'hidden'})
        hidden_user = backend(self.raw(from_id=types.PeerUser(8), from_name='Somebody'))
        self.assertEqual(run(forward_origin.resolve(hidden_user, [], 10, 1))['reason'], 'hidden')

    def test_a_private_channel_or_group(self):
        fake = backend(self.raw(from_id=types.PeerChannel(5), channel_post=9), errors.ChannelPrivateError(None))
        self.assertEqual(run(forward_origin.resolve(fake, [], 10, 1)),
                         {'notice': forward_origin.PRIVATE_CHANNEL, 'reason': 'private'})
        group = backend(self.raw(from_id=types.PeerChat(4)))
        self.assertEqual(run(forward_origin.resolve(group, [], 10, 1))['notice'], forward_origin.PRIVATE_GROUP)
        forbidden = Chat(CHANNEL, 'Old', kind='group', entity=types.ChannelForbidden(5, 1, 'Old', megagroup=True))
        fake = backend(self.raw(from_id=types.PeerChannel(5), channel_post=9), forbidden)
        self.assertEqual(run(forward_origin.resolve(fake, [], 10, 1))['notice'], forward_origin.PRIVATE_GROUP)
        unreadable = backend(self.raw(from_id=types.PeerChannel(5), channel_post=9), self.channel,
                             errors.ChannelPrivateError(None))
        self.assertEqual(run(forward_origin.resolve(unreadable, [], 10, 1))['reason'], 'private')

    def test_a_deleted_post_still_opens_the_channel(self):
        fake = backend(self.raw(from_id=types.PeerChannel(5), channel_post=9), self.channel, None)
        self.assertEqual(run(forward_origin.resolve(fake, [], 10, 1)), {'chat': self.channel, 'message': None})

    def test_the_public_username_of_the_header_is_tried(self):
        entity = types.Channel(5, 'News', types.ChatPhotoEmpty(), datetime.now(timezone.utc), broadcast=True,
                               username='news')
        raw = NS(id=1, fwd_from=header(from_id=types.PeerChannel(5), channel_post=9), forward=NS(chat=entity, sender=None))
        fake = backend(raw, None, self.post)
        calls = []

        async def resolve_chat(value):
            calls.append(value)
            if value == '@news':
                return self.channel
            raise ValueError('Cannot find any entity')
        fake.resolve_chat = AsyncMock(side_effect=resolve_chat)
        self.assertEqual(run(forward_origin.resolve(fake, [], 10, 1)), {'chat': self.channel, 'message': 9})
        self.assertEqual(calls, [types.PeerChannel(5), '@news'])

    def test_unreadable_or_secret_or_missing_messages_are_not_available(self):
        unavailable = {'notice': forward_origin.UNAVAILABLE, 'reason': 'unavailable'}
        self.assertEqual(run(forward_origin.resolve(backend(None), [], 10, 1)), unavailable)
        self.assertEqual(run(forward_origin.resolve(None, [], 10, 1)), unavailable)
        from tg_ascii.peer_tools import SECRET_PEER_OFFSET
        self.assertEqual(run(forward_origin.resolve(backend(None), [], SECRET_PEER_OFFSET - 1, 1)), unavailable)
        self.assertEqual(run(forward_origin.resolve(backend(NS(id=1, fwd_from=None)), [], 10, 1)), unavailable)
        self.assertEqual(run(forward_origin.resolve(backend(self.raw(from_id=types.PeerUser(8))), [], 10, 1)),
                         unavailable)

    def test_a_cut_connection_or_a_timeout_answers_instead_of_failing(self):
        unavailable = {'notice': forward_origin.UNAVAILABLE, 'reason': 'unavailable'}
        for error in (ConnectionError('reset'), ConnectionResetError(), asyncio.TimeoutError()):
            self.assertEqual(run(forward_origin.resolve(backend(error), [], 10, 1)), unavailable, error)
            # Resolving the channel fails: it is treated like a chat that cannot be read.
            fake = backend(self.raw(from_id=types.PeerChannel(5), channel_post=9), error, self.post)
            self.assertEqual(run(forward_origin.resolve(fake, [], 10, 1))['reason'], 'private', error)
            # Reading the post fails: the channel opens without the jump.
            fake = backend(self.raw(from_id=types.PeerChannel(5), channel_post=9), self.channel, error)
            self.assertEqual(run(forward_origin.resolve(fake, [], 10, 1)), {'chat': self.channel, 'message': None})

    def test_a_request_that_hangs_times_out(self):
        fake = backend(None)

        async def hang(*_):
            await asyncio.sleep(10)
        fake.checked_message = AsyncMock(side_effect=hang)
        with patch.object(forward_origin, 'TIMEOUT', 0.01):
            self.assertEqual(run(forward_origin.resolve(fake, [], 10, 1))['reason'], 'unavailable')


class OpenOriginTests(unittest.TestCase):
    """The click on the «Forwarded from» line, in a fake main window."""

    def app(self, result=None, error=None):
        channel = Chat(CHANNEL, 'News', kind='channel', member=False)
        app = NS(demo=False, busy=False, ui_account='a', active=10, chats=[], root=object(),
                 service=NS(backend=NS(name='backend')), jump_message=Mock(), open_resolved=Mock(), show_error=Mock())
        app.channel = channel

        def call(coroutine, success, status, failure=None, **_):
            coroutine.close()
            app.status = status
            if app.before_answer:
                app.before_answer()
            if error is not None:
                failure(error)
            else:
                success(result if result is not None else {'chat': channel, 'message': 9})
        app.call = call
        app.before_answer = None
        return app

    def message(self):
        return Message(1, 'Alice', 'hello', '12:00', forwarded=True, forward_from='News')

    def test_a_channel_post_opens_at_the_post_and_keeps_the_join_bar(self):
        app = self.app()
        self.assertTrue(forward_origin.open_origin(app, self.message()))
        app.jump_message.assert_called_once_with(9, CHANNEL)
        self.assertIn(app.channel, app.chats)
        self.assertFalse(app.channel.member)

    def test_a_chat_without_a_message_opens_as_a_chat(self):
        person = Chat(8, 'Bea')
        app = self.app({'chat': person, 'message': None})
        forward_origin.open_origin(app, self.message())
        app.open_resolved.assert_called_once_with(person)
        app.jump_message.assert_not_called()

    def test_notices_are_shown_translated(self):
        from tg_ascii import i18n
        app = self.app({'notice': forward_origin.PRIVATE_CHANNEL, 'reason': 'private'})
        try:
            i18n.set_language('es')
            with patch('tg_ascii.app_dialogs.messagebox.showinfo') as shown:
                forward_origin.open_origin(app, self.message())
            shown.assert_called_once_with('Reenviado de News', 'Este canal es privado.', parent=app.root)
        finally:
            i18n.set_language('en')
        app.jump_message.assert_not_called()
        app.open_resolved.assert_not_called()

    def test_a_timeout_or_a_cut_connection_shows_not_available(self):
        for error in (asyncio.TimeoutError(), ConnectionError('reset')):
            app = self.app(error=error)
            with patch('tg_ascii.app_dialogs.messagebox.showinfo') as shown:
                forward_origin.open_origin(app, self.message())
            self.assertEqual(shown.call_args.args[1], forward_origin.UNAVAILABLE)
            app.show_error.assert_not_called()
        app = self.app(error=RuntimeError('boom'))
        forward_origin.open_origin(app, self.message())
        app.show_error.assert_called_once()

    def test_an_answer_for_another_account_or_chat_is_dropped(self):
        for change in (lambda app: setattr(app, 'ui_account', 'b'), lambda app: setattr(app, 'active', 11),
                       lambda app: setattr(app.service, 'backend', NS()), lambda app: setattr(app, 'closing', True)):
            app = self.app()
            app.before_answer = lambda app=app, change=change: change(app)
            with patch('tg_ascii.app_dialogs.messagebox.showinfo') as shown:
                forward_origin.open_origin(app, self.message())
            app.jump_message.assert_not_called()
            app.open_resolved.assert_not_called()
            shown.assert_not_called()

    def test_nothing_happens_without_a_header_in_demo_busy_or_selecting(self):
        plain = Message(2, 'Alice', 'hello', '12:00')
        self.assertFalse(forward_origin.open_origin(self.app(), plain))
        for name, value in (('demo', True), ('busy', True), ('selection_kind', 'messages')):
            app = self.app()
            setattr(app, name, value)
            self.assertFalse(forward_origin.open_origin(app, self.message()))
            app.jump_message.assert_not_called()

    def test_a_separate_chat_window_jumps_in_place_or_asks_the_main_window(self):
        owner = NS(ui_account='a', chats=[Chat(CHANNEL, 'News')])
        window = NS(demo=False, busy=False, ui_account='a', active=CHANNEL, app=owner, root=object(),
                    service=NS(backend=NS()), jump_message=Mock(), show_error=Mock(), closed=False)
        self.assertEqual(forward_origin.known_chats(window), owner.chats)
        forward_origin.navigate(window, Chat(CHANNEL, 'News'), 9)
        window.jump_message.assert_called_once_with(9)
        with patch('tg_ascii.interface_windows.navigate_from_chat_window') as navigate:
            forward_origin.navigate(window, Chat(8, 'Bea'), None)
            forward_origin.navigate(window, Chat(9, 'Other'), 4)
        first, second = navigate.call_args_list
        self.assertIs(first.args[0]._linked_owner, owner)
        self.assertEqual(first.kwargs['chat'].id, 8)
        self.assertEqual((second.kwargs['peer'], second.kwargs['message']), (9, 4))


class ForwardHeaderRenderTests(unittest.TestCase):
    def app(self, message):
        app = NS(preferences=NS(values={'advanced_features': {}, 'bubbles': False, 'animated_emoji': False,
                                         'inline_media': False}),
                 ui_account='a', active=42, chat_translations={}, service=NS(entries={}, backend=NS()),
                 translated={}, messages=[message], render_messages=Mock())
        return app

    def test_the_classic_view_writes_a_clickable_line(self):
        from tg_ascii.desktop import Desktop
        message = Message(7, 'Ana', 'Hola', '12:00', raw_text='Hola', sender_id=42, forwarded=True, forward_from='News')
        app = self.app(message)
        app.history = Mock()
        app.history.mark_names.return_value = ()
        app.history.tag_names.return_value = ()
        app.history.yview.return_value = (0, 1)
        app.history.index.return_value = '1.0'
        app.text_display = lambda text, *args: text
        app.message_selected = lambda _: False
        app.insert_message_content = Mock()
        app.schedule_translations = Mock()
        with patch('tg_ascii.desktop.bind_text_action') as bind:
            Desktop.render_messages(app, False)
        inserted = [call.args for call in app.history.insert.call_args_list]
        self.assertIn(('end', 'Forwarded from News\n', 'quote_forward_7'), inserted)
        handler = next(call.args[3] for call in bind.call_args_list if call.args[1] == 'quote_forward_7')
        with patch('tg_ascii.forward_origin.open_origin') as opened:
            handler(None)
        opened.assert_called_once_with(app, message)

    def test_a_forwarded_message_leaves_the_fast_plain_path(self):
        import tkinter as tk
        from tg_ascii.desktop import Desktop
        message = Message(7, 'Ana', 'Hola', '12:00', forward_from='News')
        app = self.app(message)
        app.history = Mock(spec=tk.Text)
        app.selection_kind = None
        self.assertFalse(Desktop.render_plain_history(app, False))

    def test_the_bubble_view_draws_a_clickable_line(self):
        from tg_ascii.bubbles import BubbleView, message_signature
        message = Message(7, 'Ana', 'Hola', '12:00', raw_text='Hola', sender_id=42, forward_from='News')
        app = self.app(message)
        canvas = Mock()
        canvas.app = app
        canvas._bindings = []
        canvas._nodes = {}
        canvas._job = None
        canvas.generation = 0
        canvas.yview.return_value = (0, 1)
        canvas.winfo_width.return_value = 800
        canvas.winfo_height.return_value = 500
        canvas.bbox.return_value = (0, 0, 100, 50)
        app.font_family = 'Menlo'
        app.preferences = NS(values={'theme': 'dark', 'font_size': 12, 'inline_media': False, 'advanced_features': {}})
        app.message_accent = lambda _: ['#00ff00']
        app.text_display = lambda value, *args: value
        app.draw_bubble_wallpaper = Mock()
        app.reply_cache = {}
        fake_font = Mock()
        fake_font.measure.side_effect = lambda value: len(value) * 7
        fake_font.metrics.return_value = 17
        with patch('tg_ascii.bubbles.font.Font', return_value=fake_font):
            BubbleView.render(canvas, [message], False)
        texts = [call.kwargs.get('text', '') for call in canvas.create_text.call_args_list]
        self.assertIn('Forwarded from News', texts)
        callbacks = [call.args[1] for call in canvas.interactive.call_args_list]
        with patch('tg_ascii.forward_origin.open_origin') as opened:
            for callback in callbacks:
                callback()
        opened.assert_called_once_with(app, message)
        self.assertNotEqual(message_signature(message), message_signature(Message(7, 'Ana', 'Hola', '12:00', raw_text='Hola', sender_id=42)))


class TranslationTests(unittest.TestCase):
    def test_every_language_has_the_new_words(self):
        from tg_ascii import i18n
        from tg_ascii.translations_v5112 import KEYS
        try:
            for language in i18n.LANGUAGES:
                if language == 'en':
                    continue
                i18n.set_language(language)
                for key in KEYS:
                    self.assertNotEqual(i18n.tr(key), key, (language, key))
                self.assertIn('{name}', i18n.tr('Forwarded from {name}'), language)
        finally:
            i18n.set_language('en')

    def test_the_json_packs_carry_the_same_words(self):
        from tg_ascii.translations_v5112 import ROWS, values
        folder = Path(__file__).resolve().parents[1] / 'tg_ascii' / 'locales'
        for path in folder.glob('*.json'):
            if path.name == 'keys.json':
                continue
            pack = json.loads(path.read_text(encoding='utf-8'))
            self.assertIn(path.stem, ROWS)
            for key, value in values(path.stem).items():
                self.assertEqual(pack.get(key), value, (path.stem, key))

    def test_photo_size_reads_as_in_the_mobile_apps(self):
        from tg_ascii.translations_v5112 import values
        self.assertEqual(values('es')['Photo size'], 'Tamaño de las fotos')
        self.assertEqual(values('es')['Forwarded from {name}'], 'Reenviado de {name}')
        self.assertEqual(values('ca-valencia'), values('ca'))


if __name__ == '__main__':
    unittest.main()
