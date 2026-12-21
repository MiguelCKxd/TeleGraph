"""Wear OS topic draft ownership, transient send clears and accessible poll counters."""
import asyncio
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import AsyncMock, Mock, patch

import tg_ascii_watch.app as wear


class Field:
    """Programmatic writes on Android can also invoke on_change."""
    def __init__(self, value, on_change, **kwargs):
        self._value = value
        self.change = on_change

    @property
    def value(self):
        return self._value

    @value.setter
    def value(self, text):
        self._value = text
        self.change(self)


class Topics(TestCase):
    def setUp(self):
        self.buttons = {}
        def button(text, call, **kwargs):
            self.buttons[text] = call
            return SimpleNamespace(text=text)
        self.enterContext(patch.object(wear, 'restore_chat_scroll'))
        self.enterContext(patch.object(wear, 'toga', SimpleNamespace(Box=Mock(), ScrollContainer=type('Scroll', (), {}))))
        self.app = app = SimpleNamespace(
            active_account='first', navigation=1, screen='chats', run=Mock(), loop=Mock(), chats=[],
            toast=Mock(), label=Mock(), button=button, page=Mock(), main_window=SimpleNamespace(content=None),
            core=SimpleNamespace(locked=False, native_voice=None, connection='online', account='first'),
            open_topics=Mock(), text_input=Field, look={}, saved_position=lambda key: None, colour=lambda value: value)
        for key in ('open_chat', 'close_chat', 'show_chat', 'chat_title', 'on_event', 'set_outbox', 'apply_message_change',
                    'message_text', 'show_dates', 'show_contact_card', 'start_secret_chat', 'show_secret_info', 'load_older'):
            setattr(app, key, getattr(wear.TgAsciiWatch, key).__get__(app))
        self.topic = dict(id=14, title='General', can_send=True)
        self.chat = dict(id=-210, name='Forum', kind='group', forum=True)
        app.open_chat(self.chat, self.topic)
        self.opened = app.run.call_args.kwargs['done']
        self.draft = app._topic_draft
        app.run.reset_mock()

    def ready(self, **record):
        self.opened(dict(topic=self.topic, draft={'text': '', **record}, messages=[], outbox=[]))

    def event(self, text, **values):
        data = dict(peer=-210, thread_root=14, account='first', record=dict(text=text))
        self.app.on_event(dict(type='draft', account='first', data={**data, **values}))

    def test_badges_do_not_query_or_acknowledge_votes(self):
        flags = dict(unread=2, unread_count=2, mentions=1, reactions=3, poll_votes=4)
        _, caption, strong = wear.chat_rows([{**self.chat, **flags}])[0]
        self.assertTrue(strong)
        self.assertEqual(caption, 'Forum  [2]  @1  ♡3  ☑4')
        self.assertIn('4 ' + wear.tr('Unread poll votes'), wear.spoken(caption))
        topic = {**self.topic, **flags, 'draft': 'private'}
        label = wear.topic_caption(topic)
        self.assertIn(wear.tr('Draft'), label)
        self.assertNotIn('private', label)
        self.assertTrue(label.endswith('☑4'))
        for invalid in [True, -3, '4', None]:
            self.assertEqual(wear.pending_badges(dict(poll_votes=invalid)), '')
        self.app.run.assert_not_called()

    def test_live_topic_row_does_not_reload_the_forum(self):
        self.app.screen = 'topics'
        self.app._topic_draft = None
        row = SimpleNamespace(text='')
        self.app._topic_widgets = {14: (self.topic, row)}
        self.app.wrap_button = Mock()
        self.event('draft')
        self.assertIn(wear.tr('Draft'), row.text)
        self.event('')
        self.assertEqual(row.text, 'General')
        self.event('', record=dict(text='', unsupported=True))
        self.assertIn(wear.tr('Draft'), row.text)
        self.event('')
        self.assertEqual(row.text, 'General')
        self.assertIn(wear.tr('Draft'), wear.topic_caption(dict(title='General', has_draft=True)))
        self.app.run.assert_not_called()

    def test_protection_arrives_while_open_and_clears_without_losing_edits(self):
        self.ready()
        self.draft.field.value = 'local'
        self.event('', record=dict(text='', unsupported=True))
        self.assertTrue(self.draft.protected)
        self.draft.flush()
        self.app.run.assert_not_called()
        self.event('', record=dict(text='cloud', unsupported=False))
        self.assertFalse(self.draft.protected)
        self.assertEqual(self.draft.field.value, 'local')
        self.draft.flush()
        self.assertEqual(self.app.run.call_args.kwargs['text'], 'local')

    def test_remote_open_echo_and_clear_never_write_back(self):
        self.ready(text='Hola')
        self.assertEqual(self.draft.field.value, 'Hola')
        self.event('Otro chat', peer=-212)
        self.event('Otro tema', thread_root=1)
        self.event('Otra cuenta', account='other')
        self.event('Inválido', thread_root=True)
        self.assertEqual(self.draft.field.value, 'Hola')
        self.event('Desde el teléfono')
        self.assertEqual(self.draft.field.value, 'Desde el teléfono')
        self.event('')
        self.assertEqual(self.draft.field.value, '')
        self.assertIsNone(self.draft.timer)
        self.app.run.assert_not_called()

    def test_live_event_wins_over_stale_open_response(self):
        self.event('Nuevo')
        self.ready(text='Antiguo')
        self.assertEqual(self.draft.field.value, 'Nuevo')

    def test_idle_native_edit_wakes_the_watch_to_flush_once(self):
        self.ready()
        self.app.loop.reset_mock()
        self.draft.field.value = 'draft'
        self.app.loop.enqueue_android_wakeup_for_delayed_tasks.assert_called_once_with()
        delay, flush = self.app.loop.call_later.call_args.args
        self.assertEqual(delay, 0.45)
        flush()
        self.app.run.assert_called_once()
        self.assertEqual(self.app.run.call_args.kwargs['text'], 'draft')

    def test_coalesce_and_guard_pending_edit_during_echo_and_account_change(self):
        self.ready()
        self.draft.field.value = 'a'
        first = self.draft.timer
        self.draft.field.value = 'ab'
        first.cancel.assert_called()
        self.event('older')
        self.assertEqual(self.draft.field.value, 'ab')
        self.app.run.assert_not_called()
        self.draft.flush()
        self.draft.flush()
        self.app.run.assert_called_once()
        self.assertEqual(self.app.run.call_args.args, ('draft',))
        data = self.app.run.call_args.kwargs
        self.assertEqual((data['account'], data['peer'], data['thread_root'], data['text']), ('first', -210, 14, 'ab'))
        self.draft.field.value = 'abc'
        data['done'](True)
        self.event('ab')
        self.assertEqual(self.draft.field.value, 'abc')
        self.app.active_account = 'other'
        self.draft.flush()
        self.app.run.assert_called_once()

    def test_successful_send_does_not_save_transient_empty_text(self):
        self.ready(text='hola')
        field = self.draft.field
        field.value = 'nuevo'
        self.buttons[wear.tr('Enviar')]()
        self.draft.flush()
        self.assertEqual(field.value, '')
        self.assertEqual(self.app.run.call_args.args, ('send',))
        self.assertNotIn('preserve_draft', self.app.run.call_args.kwargs)
        field.value = 'siguiente'
        self.event('')
        self.app.run.call_args.kwargs['done'](dict(key='abc'))
        self.assertEqual(field.value, 'siguiente')
        self.draft.flush()
        self.assertEqual(self.app.run.call_args.kwargs['text'], 'siguiente')

    def test_failed_send_restores_original_and_quick_reply_keeps_it(self):
        self.ready(text=' hola ')
        self.buttons[wear.tr('Enviar')]()
        self.app.run.call_args.kwargs['failed']('Network')
        self.assertEqual(self.draft.field.value, ' hola ')
        self.buttons['👍']()
        self.assertTrue(self.app.run.call_args.kwargs['preserve_draft'])
        self.app.close_chat()
        self.assertEqual(self.app.run.call_args.args, ('draft',))
        self.assertEqual(self.app.run.call_args.kwargs['text'], ' hola ')

    def test_rich_draft_is_never_flattened_or_lost_on_send(self):
        self.ready(text='Hola', formats=[[0, 4, 'bold', '']])
        self.assertTrue(self.draft.protected)
        self.assertEqual(self.draft.field.value, '')
        self.draft.field.value = 'Respuesta independiente'
        self.draft.flush()
        self.app.run.assert_not_called()
        self.buttons[wear.tr('Enviar')]()
        self.assertTrue(self.app.run.call_args.kwargs['preserve_draft'])
        for record in [dict(files=['test']), dict(reply=4), dict(custom=[[1]]), dict(text='a\nb')]:
            self.assertTrue(wear.complex_draft(record))

    def test_close_flushes_by_thread_and_an_old_widget_cannot_change_a_new_chat(self):
        self.ready()
        field = self.draft.field
        field.value = 'Privado'
        self.app.close_chat()
        self.app.run.assert_called_once()
        self.assertEqual(self.app.run.call_args.kwargs['thread_root'], 14)
        self.app.open_chat(self.chat, {**self.topic, 'id': 33})
        field.value = 'Obsoleto'
        self.assertEqual(self.app.chat_draft, '')

    def test_edit_then_delete_is_an_intentional_clear_not_a_send(self):
        self.ready(text='Hola')
        self.draft.field.value = ''
        self.draft.flush()
        self.assertEqual(self.app.run.call_args.args, ('draft',))
        self.assertEqual(self.app.run.call_args.kwargs['text'], '')
        self.app.run.call_args.kwargs['done'](True)
        self.event('Otro')
        self.assertEqual(self.draft.field.value, 'Otro')

    def test_rich_remote_record_cancels_pending_plain_save_and_preserves_input(self):
        self.ready()
        self.draft.field.value = 'local'
        pending = self.draft.timer
        self.event('', record=dict(text='cloud', reply=21))
        pending.cancel.assert_called()
        self.draft.flush()
        self.assertEqual(self.draft.field.value, 'local')
        self.app.run.assert_not_called()
        self.buttons['👍']()
        self.assertTrue(self.app.run.call_args.kwargs['preserve_draft'])

    def test_two_delayed_draft_echoes_cannot_undo_the_last_saved_edit(self):
        self.ready()
        for text in ('primero', 'último'):
            self.draft.field.value = text
            self.draft.flush()
            self.app.run.call_args.kwargs['done'](True)
        self.event('primero')
        self.assertEqual(self.draft.field.value, 'último')
        self.event('último')
        self.event('primero')  # genuine later edit on another client
        self.assertEqual(self.draft.field.value, 'primero')

    def test_protection_ending_rearms_autosave_even_after_an_in_flight_save(self):
        self.ready()
        self.draft.field.value = 'local'
        self.draft.flush()
        saved = self.app.run.call_args.kwargs['done']
        self.event('', record=dict(text='', unsupported=True))
        saved(True)
        self.assertIsNone(self.draft.timer)
        self.event('remoto')
        self.assertIsNotNone(self.draft.timer)
        self.draft.flush()
        self.assertEqual(self.app.run.call_count, 2)
        self.assertEqual(self.app.run.call_args.kwargs['text'], 'local')

    def test_callbacks_from_a_closed_chat_cannot_send_or_replace_a_topic_draft(self):
        self.app.open_chat(dict(id=410, name='Direct', kind='user'))
        self.app.run.call_args.kwargs['done'](dict(messages=[dict(id=820, out=True, text='Latest')]))
        stale_quick = self.buttons['👍']
        stale_send = self.buttons[wear.tr('Enviar')]
        stale_field = next(widget for widget in self.app.page.call_args.args if isinstance(widget, Field))
        self.app.open_chat(self.chat, self.topic)
        self.app.run.call_args.kwargs['done'](dict(topic=self.topic, draft=dict(text='actual'), messages=[]))
        self.app.run.reset_mock()
        stale_quick()
        stale_field.value = 'wrong recipient'
        stale_send()
        self.app.run.assert_not_called()
        self.assertEqual(self.app.chat_draft, 'actual')

    def test_old_field_after_redraw_or_core_account_change_is_ignored(self):
        self.ready(text='draft')
        old = self.buttons['👍']
        self.app.show_chat()
        old()
        self.app.core.account = 'other'
        self.draft.field.value = 'foreign'
        self.buttons['👍']()
        self.draft.flush()
        self.assertEqual(self.app.chat_draft, 'draft')
        self.app.run.assert_not_called()

    def poll_ready(self):
        self.topic['poll_votes'] = 3
        self.ready(text='draft')
        return self.app._polls

    def test_open_topic_list_keeps_newer_draft_events_and_ignores_stale_taps(self):
        self.app.call = AsyncMock(return_value=dict(topics=[dict(self.topic)], next_cursor=None))
        wear.TgAsciiWatch.open_topics(self.app, self.chat)
        task = self.app.loop.create_task.call_args.args[0]
        self.event('new')
        asyncio.run(task)
        row, button = self.app._topic_widgets[14]
        self.assertIn(wear.tr('Draft'), button.text)
        callback = self.buttons[button.text]
        self.app.navigation += 1
        callback()
        self.app.run.assert_not_called()

    def test_delayed_open_after_core_switch_cannot_render_previous_chat(self):
        self.app.core.account = 'other'
        self.ready(text='draft')
        self.assertFalse(self.app.chat_ready)

    def test_failed_direct_send_after_switch_cannot_restore_another_accounts_text(self):
        self.app.open_chat(dict(id=410, name='Direct', kind='user'))
        self.app.run.call_args.kwargs['done'](dict(messages=[dict(id=820, out=True, text='Latest')]))
        field = next(widget for widget in self.app.page.call_args.args if isinstance(widget, Field))
        field.value = 'private'
        self.buttons[wear.tr('Enviar')]()
        self.app.core.account = 'other'
        self.app.run.call_args.kwargs['failed']('Network')
        self.assertEqual(self.app.chat_draft, '')
        self.app.toast.assert_not_called()

    def test_delayed_poll_cannot_resurrect_votes_read_on_another_device(self):
        self.app.open_chat(dict(id=410, name='Direct', kind='user', poll_votes=2))
        self.app.run.call_args.kwargs['done'](dict(messages=[dict(id=820, out=True, text='Latest')]))
        self.buttons[wear.tr('Next poll') + ' · 2']()
        self.app.on_event(dict(type='chat_patch', account='first', data=dict(id=410, poll_votes=0)))
        self.poll_result(last=True, topic=None)
        self.assertEqual(self.app._polls.count, 0)
        self.assertFalse(self.app._polls.offer)
        self.assertEqual(self.app.screen, 'chat')

    def poll_result(self, ident=17, last=False, topic=14):
        result = dict(id=ident, count=3, last=last, message=dict(
            id=ident, topic_id=topic, date=1712610000, time='13:00',
            poll=dict(question='Q' + str(ident), answers=[dict(text='Blue', voters=4), dict(text='Red', voters=2)])))
        self.app.run.call_args.kwargs['done'](result)

    def test_visit_old_polls_in_order_then_explicitly_mark_all(self):
        polls = self.poll_ready()
        self.app.messages = [dict(id=930, text='Latest')]
        self.buttons[wear.tr('Next poll') + ' · 3']()
        polls.request()
        self.app.run.assert_called_once()
        self.assertEqual(self.app.run.call_args.args, ('poll_votes',))
        data = self.app.run.call_args.kwargs
        self.assertEqual((data['account'], data['peer'], data['topic_id'], data['action'], data['include_message']),
                         ('first', -210, 14, 'next', True))
        self.poll_result(17)
        self.assertIn('Q17', [call.args[0] for call in self.app.label.call_args_list])
        self.assertNotIn(wear.tr('Mark all poll votes as read'), self.buttons)
        self.assertEqual(self.app.messages, [dict(id=930, text='Latest')])
        self.buttons[wear.tr('Next poll')]()
        self.poll_result(9, last=True)
        self.assertTrue(polls.offer)
        self.assertEqual(self.app.run.call_count, 2)
        self.assertIn('Q9', [call.args[0] for call in self.app.label.call_args_list])
        mark = self.buttons[wear.tr('Mark all poll votes as read')]
        mark()
        mark()
        self.assertEqual(self.app.run.call_count, 3)
        data = self.app.run.call_args.kwargs
        self.assertEqual((data['action'], data['topic_id'], data['include_message']), ('all', 14, False))
        data['done'](dict(count=0, id=None))
        self.assertEqual(self.topic['poll_votes'], 0)
        self.assertEqual(self.app.screen, 'chat')
        self.assertEqual(self.draft.field.value, 'draft')
        self.assertEqual(self.app.messages, [dict(id=930, text='Latest')])

    def test_menu_all_cancel_and_explicit_marking_without_first_visiting(self):
        polls = self.poll_ready()
        self.buttons[wear.tr('Unread poll votes') + ' · 3']()
        stale = self.buttons[wear.tr('Mark all poll votes as read')]
        self.buttons[wear.tr('Cancelar')]()
        self.assertEqual(self.app.screen, 'chat')
        polls.menu()
        stale()
        self.app.run.assert_not_called()
        self.buttons[wear.tr('Mark all poll votes as read')]()
        self.assertEqual(self.app.run.call_args.kwargs['action'], 'all')
        self.app.run.call_args.kwargs['failed']('Network')
        self.assertEqual(polls.count, 3)
        self.assertEqual(self.app.run.call_count, 1)
        self.assertEqual(polls.error, 'Network')

    def test_failed_or_wrong_topic_jump_never_offers_confirmation(self):
        polls = self.poll_ready()
        polls.request()
        self.poll_result(last=True, topic=99)
        self.assertFalse(polls.offer)
        self.assertIsNone(polls.message)
        self.buttons[wear.tr('Next poll')]()
        self.app.run.call_args.kwargs['done'](dict(id=None, last=True, count=3))
        self.assertFalse(polls.offer)
        self.assertNotIn(wear.tr('Mark all poll votes as read'), self.buttons)
        self.buttons[wear.tr('Next poll')]()
        self.app.run.call_args.kwargs['failed']('Network')
        self.assertEqual(polls.error, 'Network')
        self.assertFalse(polls.offer)
        self.assertEqual(polls.count, 3)
        self.assertEqual([call.kwargs['action'] for call in self.app.run.call_args_list], ['next'] * 3)

    def test_back_switching_account_and_lock_invalidate_old_poll_buttons(self):
        polls = self.poll_ready()
        polls.request()
        polls.back()
        self.poll_result(last=True)
        self.assertEqual(self.app.screen, 'chat')
        self.assertFalse(polls.offer)
        polls.request()
        self.poll_result(last=True)
        mark = self.buttons[wear.tr('Mark all poll votes as read')]
        self.app.run.reset_mock()
        self.app._hidden = True
        mark()
        self.app._hidden = False
        self.app.core.locked = True
        mark()
        self.app.core.locked = False
        self.app.active_account = 'other'
        mark()
        self.app.active_account = 'first'
        self.app.navigation += 1
        mark()
        self.app.run.assert_not_called()

    def test_regular_chat_uses_no_topic_and_all_is_never_automatic(self):
        self.app.open_chat(dict(id=410, name='Direct', kind='user', poll_votes=2))
        self.app.run.call_args.kwargs['done'](dict(messages=[dict(id=820, out=True, text='Latest')]))
        self.app.run.reset_mock()
        self.buttons[wear.tr('Next poll') + ' · 2']()
        args = self.app.run.call_args.kwargs
        self.assertEqual((args['account'], args['peer'], args['topic_id']), ('first', 410, None))
        self.poll_result(last=True, topic=None)
        self.assertTrue(self.app._polls.offer)
        self.app.on_event(dict(type='delete', account='first', data=dict(peer=410, ids=[17])))
        self.assertFalse(self.app._polls.offer)
        self.app.run.assert_called_once()

    def test_secret_chat_does_not_show_poll_controls(self):
        self.app.open_chat(dict(id=-999, name='Secret', kind='secret', poll_votes=2))
        self.app.run.call_args.kwargs['done'](dict(messages=[dict(id=1, out=True, text='Message')]))
        self.assertIsNone(self.app._polls)
        self.assertNotIn(wear.tr('Next poll') + ' · 2', self.buttons)

    def test_idle_response_for_previous_visit_does_not_cover_reopened_topic(self):
        polls = self.poll_ready()
        polls.request()
        done = self.app.run.call_args.kwargs['done']
        self.app.open_chat(self.chat, self.topic)
        done(dict(id=9, count=0))
        self.assertEqual(self.app.screen, 'chat')
        self.assertEqual(self.topic['poll_votes'], 3)
        self.assertIsNot(self.app._polls, polls)
