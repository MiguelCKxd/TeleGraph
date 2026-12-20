"""5.2.1 composer, date links and reminders with in-memory Telegram fixtures."""
from datetime import datetime, timedelta, timezone
import tkinter as tk
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

from telethon import functions, types
from tg_ascii.backend import Message
from tg_ascii.bubbles import format_date_label, rich_runs
from tg_ascii.composer import Composer
from tg_ascii.desktop_modern import _calendar_text, _submit_reminder
from tg_ascii.desktop_tools import DesktopTools, FORMAT_ACTIONS, show_format_bar
from tg_ascii.message_tools import formatted_entities
from tg_ascii.preferences import Preferences


class FormatPrefs(unittest.TestCase):
    def test_full_date_retains_year_even_today(self):
        from tg_ascii.day_separators import day_label
        today = datetime(2026,12,20).date()
        self.assertEqual(day_label(today, today, 'es', absolute=True), '20 de diciembre de 2026')
        self.assertEqual(day_label(today, today, 'en', absolute=True), 'December 20, 2026')

    def test_positions_defaults_and_triggers(self):
        default = Preferences.validated(dict(format_position='unknown', format_visibility='invalid'))
        self.assertEqual((default['format_position'], default['format_visibility']), ('below', 'selection'))
        self.assertTrue(default['large_emoji'] and default['suggest_animated_emoji'])
        self.assertFalse(default['dynamic_pack_order'])
        for trigger, expected in [('always',[True]*4), ('keyboard',[False,True,False,False]),
                                  ('typing',[False,False,True,False]), ('selection',[False,False,False,True])]:
            values = Preferences.validated(dict(format_position='above', format_visibility=trigger))
            self.assertEqual([show_format_bar(values, i==1, i==2, i==3) for i in range(4)], expected)
            values['format_position'] = 'menu'
            self.assertFalse(show_format_bar(values, True, True, True))
        self.assertEqual([style for style, *_ in FORMAT_ACTIONS[:10]],
            ['quote','spoiler','bold','italic','code','link','date','strike','underline','pre'])

    def test_link_text_and_literal_urls(self):
        text = '😀 a date\nhttps://example.org'
        entities = formatted_entities(text, [(2,8,'date','1800000000'),(9,len(text),'pre','python')])
        message = Message(10, 'QA', text, '', entities=entities)
        self.assertEqual(list(rich_runs(message)), [('😀 ',None,None), ('a date',('date','1800000000'),None),
            ('\n',None,None), ('https://example.org',('pre','python'),None)])
        self.assertEqual(format_date_label('1800000000', 'a date'), 'a date')
        self.assertIn('2027', format_date_label('1800000000:50', 'a date'))
        self.assertIn('2027', format_date_label('1800000000', 'a date', full=True))
        event = _calendar_text(datetime.fromtimestamp(1800000000, timezone.utc))
        self.assertIn('DTSTART:20270115T080000Z\r\nDTEND:20270115T090000Z', event)
        self.assertNotIn('example.org', event)


class TelegramReminders(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.client = AsyncMock(return_value=SimpleNamespace(
            updates=[types.UpdateNewScheduledMessage(SimpleNamespace(id=9))]))
        self.client._self_id = 42
        self.backend = SimpleNamespace(client=self.client, premium_enabled=AsyncMock(return_value=True))
        self.date = datetime.now(timezone.utc) + timedelta(hours=2)

    async def test_forward_and_note_are_saved_own_account_only(self):
        self.assertEqual(await _submit_reminder(self.backend,7,self.date,7,True,message=12), 9)
        request = self.client.await_args.args[0]
        self.assertIsInstance(request, functions.messages.ForwardMessagesRequest)
        self.assertIsInstance(request.to_peer, types.InputPeerSelf)
        self.assertEqual(request.id, [12])
        self.assertEqual(request.schedule_repeat_period, 604800)
        self.assertTrue(request.silent)
        await _submit_reminder(self.backend,42,self.date,0,False,text='test',formats=[(0,4,'pre','')])
        request = self.client.await_args.args[0]
        self.assertIsInstance(request, functions.messages.SendMessageRequest)
        self.assertIsInstance(request.peer, types.InputPeerSelf)
        self.assertIsInstance(request.entities[0], types.MessageEntityPre)
        self.assertEqual(self.backend.premium_enabled.await_count, 1)

    async def test_unsafe_schedule_is_not_sent(self):
        self.backend.premium_enabled.return_value = False
        for kwargs in [dict(peer=7),dict(days=1),dict(days=5),dict(when=datetime.now(timezone.utc)),dict(current=lambda:False)]:
            with self.assertRaises(ValueError):
                await _submit_reminder(self.backend, **dict(dict(peer=42,when=self.date,days=0,silent=False,text='QA'), **kwargs))
        self.client.assert_not_awaited()

    async def test_ambiguous_result_does_not_retry(self):
        self.client.return_value = SimpleNamespace(updates=[])
        with self.assertRaises(ValueError):
            await _submit_reminder(self.backend,42,self.date,0,False,text='test')
        self.client.assert_awaited_once()


class ComposerWidgets(unittest.TestCase):
    def setUp(self):
        try: root = tk.Tk()
        except tk.TclError as exc: self.skipTest(str(exc))
        self.addCleanup(root.destroy)
        root.attributes('-alpha', 0)
        root.geometry('700x240')
        app = self.app = DesktopTools()
        app.root, app.format_tags, app.demo, app.busy = root, {}, True, False
        app.ui_account, app.active, app.status = 'fixture', 4, Mock()
        app.preferences = SimpleNamespace(values=Preferences.validated({}))
        app.draft_manager = Mock()
        app.show_error = lambda err: self.fail(str(err))
        field = self.field = app.editor = Composer(root, app, height=3)
        app.snapshot_custom = field.snapshot_custom
        field.pack(fill='x')
        app.setup_format_controls()
        field.insert('1.0','one 😀\nsecond\nthird')
        root.update()

    def test_triple_and_format_end_to_end(self):
        field, app = self.field, self.app
        for i in range(3):
            field.event_generate('<ButtonPress-1>', x=12, y=8, time=1000+i*70)
            field.event_generate('<ButtonRelease-1>', x=12, y=8, time=1030+i*70)
        app.root.update()
        self.assertEqual(field.get('sel.first','sel.last'), 'one 😀\nsecond\nthird')
        app.format_controls.sync_format_bar()
        self.assertEqual(app.format_controls.format_bar.winfo_manager(), 'pack')
        app.apply_format('pre')
        self.assertEqual(app.snapshot_formats(), [(0,18,'pre','')])
        app.apply_format('clear')
        self.assertEqual(app.snapshot_formats(), [])
        app.preferences.values.update(format_position='menu')
        app.format_controls.sync_format_bar()
        self.assertFalse(app.format_controls.format_bar.winfo_manager())
        with patch('tg_ascii.app_dialogs.popup_menu') as popup:
            app.format_controls.editor_context(SimpleNamespace(widget=field))
            app.root.update()
            self.assertEqual(len(popup.call_args.args[1]), 5)

    def test_stale_selection_cannot_overwrite_another_chat(self):
        field, app = self.field, self.app
        field.select_draft()
        with patch('tg_ascii.desktop_modern.date_dialog') as picker:
            app.apply_format('date')
            apply = picker.call_args.args[-1]
            app.active = 5
            self.assertFalse(apply('1800000000'))
            app.active = 4
            self.assertTrue(apply('1800000000'))
            self.assertEqual(app.snapshot_formats(), [(0,18,'date','1800000000')])

    def test_repeated_formatting_releases_unused_tags(self):
        from tg_ascii.advanced_editor import EntityField
        app, field = self.app, self.field
        edit = EntityField(app.root, app, 'edited', message=True)
        edit.editor.configure(exportselection=False)
        field.select_draft()
        edit.editor.tag_add('sel', '1.0', 'end-1c')
        for _ in range(40):
            app.apply_format('bold')
            app.apply_format('clear')
            edit.apply_style('pre')
            edit.apply_style('clear')
        self.assertEqual((app.format_tags, edit.entities), ({}, {}))
        self.assertFalse(any(tag.startswith('format_') for tag in field.tag_names()))
        self.assertFalse(any(tag.startswith('entity_') for tag in edit.editor.tag_names()))

    def test_edit_message_date_literal_and_code(self):
        from tg_ascii.advanced_editor import EntityField
        app = self.app
        field = EntityField(app.root, app, '😀 date\nsecond', message=True)
        field.pack()
        field.editor.tag_add('sel', field._index(2), field._index(6))
        with patch('tg_ascii.desktop_modern.date_dialog') as picker:
            field.apply_style('date')
            picker.call_args.args[-1]('1800000000')
        result = field.value()
        self.assertEqual(result.text, '😀 date\nsecond')
        self.assertIsInstance(result.entities[0], types.MessageEntityFormattedDate)
        self.assertEqual((result.entities[0].offset, result.entities[0].length),(3,4))
        field.editor.tag_remove('sel', '1.0', 'end')
        field.editor.tag_add('sel', '2.0', 'end-1c')
        field.apply_style('pre')
        self.assertIsInstance(field.value().entities[1], types.MessageEntityPre)
        field.format_controls.select_draft()
        self.assertEqual(field.editor.get('sel.first', 'sel.last'), result.text)

    def test_relative_dates_share_one_timer(self):
        from tg_ascii.bubbles import watch_relative_date
        app = SimpleNamespace(active=3, ui_account='a', root=Mock())
        watch_relative_date(app, '1800000000')
        app.root.after.assert_not_called()
        for i in range(25): watch_relative_date(app, f'{1800000000+i}:1')
        app.root.after.assert_called_once()

    def test_plain_code_and_date_are_interactive_without_writes(self):
        from tg_ascii.bubbles import insert_entity
        app = self.app
        app.history = tk.Text(app.root)
        item = Message(10, 'QA', 'when\nprint(1)', '')
        insert_entity(app, 'link_1', item, 'when', ('date','1800000000'))
        insert_entity(app, 'link_2', item, 'print(1)', ('pre','swift'))
        self.assertTrue(app.history.tag_ranges('link_1'))
        self.assertTrue(app.history.tag_ranges('link_2'))
        self.assertEqual(app.history.get(*app.history.tag_ranges('code_body')), 'print(1)\n')
        item.protected = True
        insert_entity(app, 'link_3', item, 'print(2)', ('pre',''))
        self.assertFalse(app.history.tag_ranges('link_3'))
