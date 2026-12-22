"""One-off translation, per-request language choice and chat lifetime on Wear."""
import asyncio
from types import SimpleNamespace as NS
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, Mock, patch

import tg_ascii_watch.app as wear


def sample(count=1, **look):
    state = NS(screen='chat', phone_look=look, use_phone_style=False, active_account='a',
               open_peer=5, open_kind='group', core=NS(account='a', locked=False),
               topic={'id': 42}, navigation=6, translations={}, translating=False,
               messages=[dict(id=i, text=f'm{i}', translatable=True) for i in range(1, count+1)],
               toast=Mock(), page=Mock(), loop=asyncio.get_running_loop(), call=AsyncMock(),
               label=lambda text, *_: text, button=lambda text, action, *_: (text, action))
    state.show_chat = Mock(side_effect=lambda **_: setattr(state, 'screen', 'chat'))
    state.translate_chat = lambda ids, chat=False: wear.TgAsciiWatch.translate_chat(state, ids, chat)
    return state


class WearTranslationTargets(IsolatedAsyncioTestCase):
    def test_language_aliases_and_exclusion(self):
        rows = [('de', 'DE'), ('an', 'AN'), ('es', 'ES'), ('es-419', 'LA'), ('ca', 'CA'),
                ('oc-aran', 'Aran'), ('zh-Hans', 'ZH'), ('zh-Hant', 'ZH')]
        with patch('tg_ascii_mobile.languages.choices', return_value=rows):
            self.assertEqual(wear.translation_choices(), [('es', 'ES'), ('ca', 'CA'), ('zh', 'ZH')])
        for look in (None, {}, {'translation_mode': 'ask', 'translation_language': 'ja'},
                     {'translation_mode': 'fixed', 'translation_language': 'de'},
                     {'translation_mode': 'fixed', 'translation_language': []}):
            self.assertIsNone(wear.translation_target(look))

    async def test_old_phone_asks_each_time_and_cancel_does_not_send(self):
        state = sample()
        with patch.object(wear, 'translation_choices', return_value=[('ja', '日本語')]):
            state.translate_chat([1])
            self.assertEqual(state.screen, 'translation_language')
            cancel, _, first = state.page.call_args.args
            cancel[1]()
            state.translate_chat([1])
        first[1]()  # queued tap from a dismissed picker
        await asyncio.sleep(0)
        state.call.assert_not_awaited()
        state.call.return_value = {'1': 'translated'}
        state.page.call_args.args[2][1]()
        await asyncio.sleep(0)
        state.call.assert_awaited_once_with('watch', request=dict(op='translate', account='a', peer=5,
            ids=[1], chat=False, language='ja', topic_id=42))
        self.assertEqual(state.translations, {'1': 'translated'})
        wear.TgAsciiWatch.toggle_translation(state, '1')
        self.assertEqual(state.translations, {})
        self.assertFalse(state.translating)

    async def test_fixed_and_auto_work_even_with_custom_watch_colours(self):
        for mode in ('fixed', 'auto'):
            state = sample(54, translation_mode=mode, translation_language='uk')
            state.messages[5].update(protected=True)
            state.messages[-1].update(service=True)
            async def answer(method, request):
                self.assertEqual(request['language'], 'uk')
                self.assertTrue(request['chat'])
                return {str(i): 'answer' for i in request['ids'] + [902]}
            state.call.side_effect = answer
            state.translate_chat(list(range(1, 55)), chat=True)
            state.translate_chat([2])
            await asyncio.sleep(0)
            state.page.assert_not_called()
            self.assertEqual([len(c.kwargs['request']['ids']) for c in state.call.await_args_list], [25, 25, 2])
            self.assertEqual(set(state.translations), {str(i) for i in range(1, 54) if i != 6})

    async def test_changed_account_topic_chat_and_lock_discard_result_and_cancel_remaining_batches(self):
        for change in (lambda s: setattr(s.core, 'account', 'b'), lambda s: setattr(s, 'open_peer', 8),
                       lambda s: setattr(s, 'navigation', 9), lambda s: s.topic.update(id=52),
                       lambda s: setattr(s.core, 'locked', True)):
            state = sample(40, translation_mode='auto', translation_language='ja')
            async def changed(*_, **kw):
                change(state)
                return {'1': 'discard'}
            state.call.side_effect = changed
            state.translate_chat(list(range(1, 41)), chat=True)
            await asyncio.sleep(0)
            state.call.assert_awaited_once()
            self.assertEqual(state.translations, {})
            state.show_chat.assert_not_called()
            state.toast.assert_not_called()

    async def test_stale_picker_cannot_send(self):
        state = sample(translation_mode='ask')
        with patch.object(wear, 'translation_choices', return_value=[('ja', '日本語')]):
            state.translate_chat([1])
        state.active_account = 'other'
        state.page.call_args.args[2][1]()
        await asyncio.sleep(0)
        state.call.assert_not_awaited()

    async def test_secret_and_protected_messages_are_skipped(self):
        state = sample()
        state.open_kind = 'secret'
        state.translate_chat([1])
        state.open_kind = 'user'
        state.messages[0]['protected'] = True
        state.translate_chat([1])
        await asyncio.sleep(0)
        state.page.assert_not_called()
        state.call.assert_not_awaited()

    async def test_late_answer_after_edit_or_deletion_is_filtered(self):
        state = sample(3, translation_mode='fixed', translation_language='fr')
        async def edit(*_, **kw):
            state.messages[0]['text'] = 'edited'
            state.messages.pop()
            return {'1': 'old', '2': 'new', '3': 'deleted'}
        state.call.side_effect = edit
        state.translate_chat([1, 2, 3], chat=True)
        await asyncio.sleep(0)
        self.assertEqual(state.translations, {'2': 'new'})
