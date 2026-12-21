"""Synthetic compact navigation, per-topic receipts and read-only sender information."""
from unittest import TestCase
from unittest.mock import Mock, patch

from tg_ascii_watch import app as wear

if __package__:
    from . import test_wear_cloud_531 as cloud
else:
    import test_wear_cloud_531 as cloud


class CompactTests(TestCase):
    setUp = cloud.Topics.setUp
    ready = cloud.Topics.ready

    def begin(self):
        self.topic.update(mentions=2)
        self.ready(text='preserve me')
        return self.app._compact

    def jump(self, ident=4, topic=14, **details):
        self.app.run.call_args.kwargs['done'](dict(count=2, id=ident, message=dict(
            id=ident, text='Old message', topic_id=topic, unseen_mention=True, **details)))

    def test_gif_requires_confirmation_and_preserves_input(self):
        panel = self.begin()
        panel.choose({'page': 'gif', 'args': {'message_id': 52}})
        request = self.app.run.call_args.kwargs
        self.assertEqual(request['args'], {'compact': True, 'message_id': 52})
        action = dict(title='Save', page='gif_apply', args={'token': 'unit'})
        request['done'](dict(title='GIF', buttons=[action]))
        panel.choose(action)
        self.app.run.assert_called_once()
        panel.back()
        panel.confirm()
        self.app.run.assert_called_once()
        panel.choose(action)
        panel.confirm()
        panel.confirm()
        self.assertEqual(self.app.run.call_count, 2)
        commit = self.app.run.call_args.kwargs
        self.assertEqual(commit['page'], 'gif_apply')
        self.assertEqual(commit['args'], dict(confirmed=True, token='unit', compact=True))
        commit['done'](dict(done=True))
        self.assertEqual(self.app.chat_draft, 'preserve me')

    def test_forum_timeline_cannot_open_another_peer(self):
        self.begin()
        self.app.topic = None
        self.app.screen = 'topics'
        panel = self.app._compact = wear.CompactTelegram(self.app, self.chat, None)
        self.app.open_chat = Mock()
        self.app.topic_rows = [self.topic]
        panel.choose(dict(page='forum_timeline'))
        action = dict(title='Open', page='forum_open', args={'token': 'unit'})
        self.app.run.call_args.kwargs['done'](dict(rows=[dict(title='One', action=action)]))
        panel.choose(action)
        self.app.run.call_args.kwargs['done'](dict(open=dict(peer=-41, id=1, topic_id=14)))
        self.app.open_chat.assert_not_called()
        panel.choose(action)
        self.app.run.call_args.kwargs['done'](dict(open=dict(peer=-210, id=1, topic_id=14)))
        self.app.open_chat.assert_called_once_with(self.chat, self.topic)

    def test_quotes_use_only_loaded_messages_and_never_report_receipts(self):
        panel = self.begin()
        source = dict(id=19, topic_id=14, text='Original')
        self.app.messages = [source, dict(id=20, topic_id=28), dict(id=21, peer=5)]
        for ident in (20, 21, 22):
            panel.show_local_reply(ident)
            self.assertIsNone(panel.card)
        panel.show_local_reply(19)
        self.assertEqual(panel.card, (source, False))
        self.app.run.assert_not_called()
        stamp = wear.visible_clock(dict(time='12:31', protected=True, expires_at=1990000000), {})
        self.assertIn('🔒', stamp)
        self.assertIn('⏳', stamp)
        self.assertEqual(wear.visible_clock(dict(time='14:11', expires_at=2**90), {}), '14:11')
        msg = dict(visual=True, caption='Note', kind='Sticker', caption_above=True,
                   quote_text='Quoted', effect_emoji='✨')
        self.assertEqual(self.app.message_text(msg), '↩ Quoted\nNote [Sticker] ✨')

    def test_receipt_requires_a_visible_card_and_is_sent_only_once(self):
        panel = self.begin()
        panel.next_mention()
        peer = self.app.run.call_args.kwargs
        self.assertEqual(self.app.run.call_args.args, ('mentions',))
        self.assertEqual((peer['action'], peer['peer'], peer['topic_id'], peer['account'], peer['include_message']),
                         ('next', -210, 14, 'first', True))
        self.jump()
        _, callback, serial, widget = self.app.loop.call_later.call_args.args
        with patch.object(wear, 'watch_label_visible', return_value=False):
            callback(serial, widget)
        self.app.run.assert_called_once()
        with patch.object(wear, 'watch_label_visible', return_value=True):
            callback(serial, widget)
            callback(serial, widget)
        self.assertEqual(self.app.run.call_count, 2)
        self.assertEqual(self.app.run.call_args.kwargs['action'], 'seen')
        self.assertEqual(self.app.run.call_args.kwargs['ids'], [4])
        self.app.run.call_args.kwargs['done']({'count': 1})
        self.assertEqual(self.topic['mentions'], 1)
        self.assertEqual(panel.count, 1)
        panel.back()
        self.assertEqual(self.app.chat_draft, 'preserve me')

    def test_voice_round_and_stale_cards_never_emit_seen(self):
        panel = self.begin()
        with patch.object(wear, 'watch_label_visible', return_value=True):
            for attrs in [dict(voice=True), dict(round=True), {}]:
                panel.next_mention()
                self.jump(media_unread=True, **attrs)
                _, callback, serial, widget = self.app.loop.call_later.call_args.args
                if not attrs:
                    panel.back()
                callback(serial, widget)
        self.assertEqual([x.kwargs['action'] for x in self.app.run.call_args_list], ['next'] * 3)

    def test_scrolling_a_card_into_view_rechecks_once_after_motion_stops(self):
        panel = self.begin()
        scroll = self.app.main_window.content = Mock()
        panel.next_mention()
        self.jump()
        _, callback, serial, widget = self.app.loop.call_later.call_args.args
        with patch.object(wear, 'watch_label_visible', return_value=False):
            callback(serial, widget)
        self.app.run.assert_called_once()
        # No Python task runs after a native scroll on an otherwise idle watch.
        self.app.loop.reset_mock()
        moved = scroll.on_scroll
        moved(scroll)
        moved(scroll)
        self.assertEqual(self.app.loop.call_later.call_count, 2)
        self.assertEqual(self.app.loop.call_later.return_value.cancel.call_count, 2)
        wake = self.app.loop.enqueue_android_wakeup_for_delayed_tasks
        self.assertEqual(wake.call_count, 2)
        self.assertEqual(self.app.loop.mock_calls[-1][0], 'enqueue_android_wakeup_for_delayed_tasks')
        _, callback, serial, widget = self.app.loop.call_later.call_args.args
        with patch.object(wear, 'watch_label_visible', return_value=True):
            callback(serial, widget)
        self.assertEqual(self.app.run.call_args.kwargs['action'], 'seen')
        self.app.run.call_args.kwargs['done']({'count': 1})
        self.assertIsNone(scroll.on_scroll)
        self.assertEqual(self.app.page.call_args.kwargs['key'][-1], 4)
        moved(scroll)
        self.assertEqual(self.app.loop.call_later.call_count, 2)

    def test_only_the_back_heading_is_shortened_on_a_round_screen(self):
        title = '< TeleGraph QA ' + 'very long chat name ' * 3
        button = Mock()
        native = button._impl.native
        native.getResources().getDisplayMetrics.return_value.density = 2
        native.getMinHeight.return_value = 40
        native.getMinWidth.return_value = 300
        android_text = Mock()
        with patch.dict(wear.SCREEN, width=144, font_scale=1.8), patch.dict('sys.modules', {'android.text': android_text}):
            wear.fit_compact_button(button, title, back=True)
        native.setMaxLines.assert_called_once_with(2)
        native.setEllipsize.assert_called_once_with(android_text.TextUtils.TruncateAt.END)
        native.setText.assert_called_once_with(title)
        self.assertIn(title[2:], wear.spoken(title))

    def test_narrow_controls_keep_full_labels_at_large_font_sizes(self):
        text = 'Marcar todas las menciones de esta conversación como leídas'
        for width, scale in [(144, 1.8), (160, 1.45), (192, 1.2), (225, 1.0)]:
            with patch.dict(wear.SCREEN, width=width, font_scale=scale):
                button = Mock()
                native = button._impl.native
                native.getResources().getDisplayMetrics.return_value.density = 2
                native.getMinHeight.return_value = 40
                native.getMinWidth.return_value = 300
                wear.fit_compact_button(button, text)
                available = 2 * (width - 2 * wear.SIDE)
                native.setMaxWidth.assert_called_once_with(available)
                native.setMinWidth.assert_called_once_with(min(available, 300))
                native.setMinHeight.assert_called_once_with(96)
                native.setSingleLine.assert_called_once_with(False)
                native.setText.assert_called_once_with(text)
                self.assertGreater(native.setMaxLines.call_args.args[0], 4)
                button.refresh.assert_called_once()
                lines = wear.round_wrap(text, 15).splitlines()
                self.assertLessEqual(max(map(len, lines)) * 15 * wear.POINT_WIDTH * scale, available / 2)

    def test_long_calendar_loads_new_items_only_at_the_end_and_keeps_no_thumbnails(self):
        panel = self.begin()
        panel.choose({'page': 'calendar'})
        rows = [dict(title=f'Day {i}', thumb='x' * 10000, detail=str(i),
                     action=dict(page='day', args={'date': i})) for i in range(1, 25)]
        more = dict(title='Older dates', page='calendar', args={'offset': 99})
        self.app.run.call_args.kwargs['done'](dict(title='Month', rows=rows, more=more))
        page = panel.pages[-1]
        self.assertNotIn('thumb', page['rows'][0])
        self.assertIn('Day 12', self.buttons)
        self.assertNotIn('Day 13', self.buttons)
        self.assertNotIn('Older dates', self.buttons)
        self.buttons[wear.tr('Next')]()
        self.assertEqual(page['offset'], 12)
        self.assertIn('Day 24', self.buttons)
        self.app.run.assert_called_once()
        self.buttons['Older dates']()
        self.app.run.call_args.kwargs['done'](dict(rows=[dict(title='Extra', thumb='new', action={'page': 'day'})]))
        self.assertEqual(page['offset'], 24)
        self.assertIn('Extra', self.buttons)
        self.assertNotIn('thumb', page['rows'][-1])
        self.buttons[wear.tr('Previous')]()
        self.assertEqual(page['offset'], 12)
        self.assertEqual(self.app.run.call_count, 2)

    def test_wrong_topic_hidden_or_switched_account_never_acknowledges(self):
        panel = self.begin()
        panel.next_mention()
        self.jump(topic=1)
        self.assertIsNone(panel.card)
        panel.next_mention()
        self.jump()
        _, callback, serial, widget = self.app.loop.call_later.call_args.args
        with patch.object(wear, 'watch_label_visible', return_value=True):
            self.app._hidden = True
            callback(serial, widget)
            self.app._hidden = False
            self.app.core.account = 'other'
            callback(serial, widget)
            panel.ask_all()
            panel.confirm()
        self.assertEqual(self.app.run.call_count, 2)

    def test_all_requires_explicit_confirmation_and_cannot_repeat(self):
        panel = self.begin()
        panel.ask_all()
        cancel = self.buttons[wear.tr('Cancelar')]
        stale = self.buttons[wear.tr('Confirm')]
        cancel()
        stale()
        self.app.run.assert_not_called()
        panel.ask_all()
        confirm = self.buttons[wear.tr('Confirm')]
        confirm()
        confirm()
        self.app.run.assert_called_once()
        self.assertEqual(self.app.run.call_args.kwargs['action'], 'all')
        self.app.run.call_args.kwargs['done'](dict(count=0))
        self.assertEqual(self.app.screen, 'chat')
        self.assertEqual(panel.count, 0)
        self.assertEqual(self.app.chat_draft, 'preserve me')

    def test_calendar_keeps_topic_and_uses_verified_message(self):
        panel = self.begin()
        self.buttons[wear.tr('Media calendar')]()
        args = self.app.run.call_args.kwargs
        self.assertEqual((args['peer'], args['topic_id'], args['args']), (-210, 14, {'compact': True}))
        args['done'](dict(title='Calendar', rows=[dict(title='Day 12', action=dict(page='day', args={'date': '2026-03-12'}))]))
        self.buttons['Day 12']()
        args = self.app.run.call_args.kwargs
        self.assertEqual(args['args']['date'], '2026-03-12')
        args['done'](dict(title='Day', rows=[dict(title='Photo', action=dict(page='open_media', args={'token': 'photo'}))]))
        self.buttons['Photo']()
        args = self.app.run.call_args.kwargs
        bad = dict(peer=2, topic_id=14, id=9, message=dict(id=9, topic_id=14, text='Private'))
        args['done'](dict(open=bad))
        self.assertIsNone(panel.card)
        self.buttons['Photo']()
        self.app.run.call_args.kwargs['done'](dict(open={**bad, 'peer': -210}))
        self.assertEqual(panel.card[0]['id'], 9)
        panel.back()
        self.assertEqual(self.app.screen, 'compact')
        self.assertEqual(self.app.chat_draft, 'preserve me')

    def test_identity_read_only_and_no_unrelated_panels(self):
        panel = self.begin()
        panel.choose({'page': 'identity'})
        self.app.run.call_args.kwargs['done'](dict(title='Viewer', rows=[dict(title='Chosen', selected=True)]))
        for page in ['posts', 'post_paid', 'stats', 'business', 'home', 'identity']:
            panel.choose(dict(page=page, args={'choose':True}))
        self.app.run.assert_called_once()
        self.assertIn('✓ Chosen', [call.args[0] for call in self.app.label.call_args_list])

    def test_shortcut_preview_preserves_local_draft_and_requires_confirmation(self):
        self.app.open_chat(dict(id=410, name='Direct', kind='user'))
        self.app.run.call_args.kwargs['done'](dict(messages=[dict(id=820, out=True, text='Latest')]))
        field = next(x for x in self.app.page.call_args.args if isinstance(x, cloud.Field))
        field.value = '/test'
        self.app.run.reset_mock()
        self.buttons[wear.tr('Quick replies')]()
        self.app.run.call_args.kwargs['done'](dict(title='List', rows=[dict(title='Hi', action={'page':'shortcut'})]))
        self.buttons['Hi']()
        self.app.run.call_args.kwargs['done'](dict(title='Hi', rows=[dict(title='Preview')],
            buttons=[dict(title='Send', page='quick_send', args={'token':'test'}, confirm='Confirm?')]))
        self.buttons['Send']()
        self.assertEqual(self.app.run.call_count, 2)
        self.buttons[wear.tr('Confirm')]()
        args = self.app.run.call_args.kwargs
        self.assertEqual((args['page'], args['args']), ('quick_send', {'token':'test', 'compact':True}))
        args['done']({'done': True})
        self.assertEqual(self.app.chat_draft, '/test')
        self.assertEqual(self.app.screen, 'chat')
        self.assertEqual(self.app.run.call_count, 3)
