"""Per-chat AI writing. Serialize real TL requests and keep the outbox entirely in memory."""
import asyncio
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace as NS
from unittest import IsolatedAsyncioTestCase
from unittest.mock import Mock, patch

from telethon import functions as f, types as t
from tg_ascii_mobile.ai_writer import AIWriter, prepare_delivery
from tg_ascii_mobile.ai_writer_rich import rich_draft
from tg_ascii_mobile.core import Core


class Client:
    def __init__(self):
        self.sent, self.queue, self.handlers = [], [], []

    def add_event_handler(self, handler, _event):
        self.handlers.append(handler)

    async def get_input_entity(self, peer):
        return t.InputPeerUser(peer, -1234)

    async def __call__(self, request):
        bytes(request)
        self.sent.append(request)
        response = self.queue.pop(0)
        if isinstance(response, asyncio.Future):
            return await response
        if isinstance(response, Exception):
            raise response
        return response


def dialogs(peer=42, **flags):
    style = t.InputAiComposeStyle(**flags) if flags else None
    draft = t.DraftMessageEmpty(ai_style=style)
    return NS(dialogs=[t.Dialog(t.PeerUser(peer), 0, 0, 0, 0, 0, 0, 0, t.PeerNotifySettings(), draft=draft)])


def reply(text):
    return t.messages.ComposedMessageWithAI(t.TextWithEntities(text, []), None)


class ChatStyles(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.client = Client()
        self.core = core = Core.__new__(Core)
        core.locked = False
        core.loop = asyncio.get_running_loop()
        core.accounts = NS(current='one', services={'one': NS(backend=NS(client=self.client)),
                                                    'two': NS(backend=NS(client=Client()))})
        self.pending = []
        core.outbox = NS(add=lambda item, require_persistence: self.pending.append(item),
                         backend_for=lambda key: core.accounts.services[key].backend, save=Mock(), changed=Mock())
        core.draft_record = Mock(return_value={'text': 'Hola'})
        core.set_draft = Mock()

    async def deliver(self):
        item = self.pending[-1]
        await prepare_delivery(self.core.outbox, item, self.core.outbox.backend_for(item.account))

    async def style(self, action='set_chat_style', peer=42, **options):
        return await self.core.api_ai_tone('one', action, values=dict(peer=peer, **options))

    async def test_empty_draft_and_scope_of_remote_updates(self):
        self.client.queue.append(dialogs(to_lang='af', emojify=True))
        result = await self.style('chat_style')
        self.assertEqual(result, dict(enabled=True, language='af', emojify=True, tone='', proofread=False))
        self.assertIsInstance(self.client.sent[0], f.messages.GetPeerDialogsRequest)
        self.assertEqual(self.client.sent[0].peers[0].peer.user_id, 42)
        changed = self.client.handlers[-1]
        for extra in [dict(top_msg_id=2), dict(saved_peer_id=t.PeerUser(4))]:
            await changed(t.UpdateDraftMessage(t.PeerUser(42), t.DraftMessageEmpty(), **extra))
        self.client.queue.append(reply('Hallo'))
        await self.core.api_send(42, 'Hola', reply_to=33, account='one', silent=True)
        self.assertEqual(len(self.client.sent), 1)
        await self.deliver()
        request = self.client.sent[-1]
        self.assertEqual((request.emojify, request.translate_to_lang), (True, 'af'))
        item, = self.pending
        self.assertEqual((item.text, item.peer, item.reply_to, item.silent), ('Hallo', 42, 33, True))
        await changed(t.UpdateDraftMessage(t.PeerUser(42), t.DraftMessageEmpty()))
        await self.core.api_send(42, 'Hola')
        self.assertEqual(self.pending[-1].text, 'Hola')
        self.assertEqual(len(self.client.sent), 2)

    async def test_server_writes_only_saved_tones_and_preserves_hash_privacy(self):
        self.client.queue.append(t.aicompose.Tones(5, [
            t.AiComposeTone(33, -991, 'slug', 'Personal'), t.AiComposeToneDefault('zen', 44, 'Zen')], []))
        await self.core.api_ai_tones('one')
        for key, cls in [('default:zen', t.InputAiComposeToneDefault), ('id:33', t.InputAiComposeToneID)]:
            self.client.queue.append(True)
            data = await self.style(enabled=True, tone=key, language='pt-BR', emojify=True)
            sent = self.client.sent[-1]
            self.assertIsInstance(sent, f.aicompose.SetChatStyleRequest)
            self.assertIsInstance(sent.style.tone, cls)
            self.assertEqual((sent.style.to_lang, sent.style.emojify), ('pt-BR', True))
            self.assertEqual(data['tone'], key)
            self.assertNotIn('-991', json.dumps(data))
        self.client.queue.extend([dialogs(tone=t.InputAiComposeToneSlug('slug')), True])
        self.assertEqual((await self.style('chat_style'))['tone'], 'id:33')
        self.assertFalse((await self.style(enabled=False))['enabled'])
        self.assertIsNone(self.client.sent[-1].style)
        self.assertFalse(any(isinstance(r, f.messages.SaveDraftRequest) for r in self.client.sent))

    async def test_invalid_selections_never_contact_telegram(self):
        for fields in [dict(enabled=1), dict(enabled=True), dict(enabled=True, tone='id:4'),
                       dict(enabled=True, prompt='one-off', emojify=True), dict(enabled=True, emojify='yes'),
                       dict(enabled=True, language='xx!!!!!'), dict(enabled=True, proofread=True, tone='id:15'),
                       dict(enabled=True, proofread=True, language='en')]:
            with self.assertRaises(ValueError):
                await self.style(**fields)
        for peer in [0, True, -2_000_000_000_003]:
            with self.assertRaises(ValueError):
                await self.style('chat_style', peer)
        self.assertEqual(self.client.sent, [])

    async def test_apply_is_local_and_exempts_only_the_next_identical_result_in_that_chat(self):
        self.client.queue.extend([True, reply('Hola 👋'), reply('Nuevo')])
        await self.style(enabled=True, emojify=True)
        answer = await self.core.api_ai_write('one', 'Hola', emojify=True)
        await self.style('applied', text=answer['text'])
        self.assertFalse(self.pending)
        await self.core.api_send(41, 'Hola 👋')
        await self.core.api_send(42, 'Hola 👋')
        self.assertEqual(len(self.client.sent), 2)
        await self.core.api_send(42, 'Hola 👋')
        await self.deliver()
        self.assertEqual([x.text for x in self.pending], ['Hola 👋', 'Hola 👋', 'Nuevo'])

    async def test_unstyled_and_offline_sends_keep_the_original_queue_path(self):
        for peer in [41, 42]:
            await self.core.api_send(peer, 'Hola', spans=[[0, 4, 'bold', '']], reply_to=10)
        self.assertFalse(self.client.sent)
        self.assertEqual([x.format_spans for x in self.pending], [[[0, 4, 'bold', '']]] * 2)
        self.client.queue.append(True)
        await self.style(enabled=True, proofread=True)
        self.core.accounts.current = 'two'
        await self.core.api_send(42, 'Hola')
        self.assertEqual(self.pending[-1].account, 'two')
        self.assertFalse(self.core.backend.client.sent)

    async def test_automatic_rich_rewrite_preserves_custom_emoji_and_positions(self):
        spans = [[0, 4, 'bold', '']]
        emoji = [[5, 6, 4567, '😀']]
        blocks = rich_draft('Hola 😀', spans, emoji).blocks
        self.client.queue.extend([True, t.messages.ComposedRichMessageWithAI(t.RichMessage(blocks, [], []))])
        await self.style(enabled=True, proofread=True)
        await self.core.api_send(42, 'Hpla 😀', spans=spans, custom=emoji)
        await self.deliver()
        req = self.client.sent[-1]
        self.assertIsInstance(req, f.messages.ComposeRichMessageWithAIRequest)
        self.assertTrue(req.proofread)
        item, = self.pending
        self.assertEqual((item.text, item.format_spans, item.custom_spans), ('Hola 😀', spans, emoji))

    async def test_definitive_and_transient_failures_keep_the_original(self):
        self.client.queue.extend([True, TimeoutError(), ValueError('bad language'), False])
        await self.style(enabled=True, language='en')
        await self.core.api_send(42, 'Hola')
        for error in [TimeoutError, ValueError]:
            with self.assertRaises(error):
                await self.deliver()
            self.assertEqual(self.pending[0].text, 'Hola')
            self.assertEqual(self.pending[0].ai_style['language'], 'en')
        with self.assertRaises(ValueError):
            await self.style(enabled=False)
        self.assertEqual(len(self.client.sent), 4)

    async def test_change_account_and_edit_draft_while_rewriting_does_not_redirect_or_clear(self):
        self.client.queue.append(True)
        await self.style(enabled=True, language='en')
        future = self.core.loop.create_future()
        self.client.queue.append(future)
        await self.core.api_send(42, 'Hola')
        self.core.set_draft.reset_mock()
        task = asyncio.create_task(self.deliver())
        while self.client.queue and not task.done():
            await asyncio.sleep(0)
        self.core.draft_record.return_value = {'text': 'editado'}
        self.core.accounts.current = 'two'
        future.set_result(reply('Hello'))
        await task
        self.core.set_draft.assert_not_called()
        self.assertFalse(self.core.backend.client.sent)
        self.assertEqual((self.pending[0].account, self.pending[0].text), ('one', 'Hello'))

    async def test_open_preload_never_overwrites_a_newer_update(self):
        future = self.core.loop.create_future()
        self.client.queue.append(future)
        with patch('tg_ascii_mobile.ai_writer.TelegramClient', Client):
            AIWriter._prepare_chat_style(self.core, 42)
            AIWriter._prepare_chat_style(self.core, 42)
        task = self.core.backend._ai_tones.loading[42]
        while self.client.queue and not task.done():
            await asyncio.sleep(0)
        new = t.DraftMessage('Texto', None, ai_style=t.InputAiComposeStyle(to_lang='it'))
        await self.client.handlers[-1](t.UpdateDraftMessage(t.PeerUser(42), new))
        future.set_result(dialogs(to_lang='en'))
        await task
        self.client.queue.append(reply('Ciao'))
        await self.core.api_send(42, 'Hola')
        await self.deliver()
        self.assertEqual(self.client.sent[-1].translate_to_lang, 'it')
        self.assertEqual(len(self.client.sent), 2)

    async def test_accept_when_off_does_not_exempt_a_later_message(self):
        await self.style('applied', text='Hola')
        self.assertFalse(self.client.sent)
        self.client.queue.extend([True, reply('Hello')])
        await self.style(enabled=True, language='en')
        await self.core.api_send(42, 'Hola')
        await self.deliver()
        self.assertEqual(self.pending[0].text, 'Hello')

    async def test_failed_preference_load_cannot_double_rewrite_an_accepted_result(self):
        self.client.queue.extend([True, TimeoutError()])
        await self.style(enabled=True, language='en')
        with self.assertRaises(TimeoutError):
            await self.style('chat_style')
        await self.style('applied', text='Hello  ')
        await self.core.api_send(42, 'Hello')
        await self.deliver()
        self.assertEqual(self.pending[0].text, 'Hello')
        self.assertEqual(len(self.client.sent), 2)

    async def test_unrelated_dialog_and_topic_drafts_do_not_install_style(self):
        self.client.queue.append(dialogs(peer=19, to_lang='it'))
        self.assertFalse((await self.style('chat_style'))['enabled'])
        await self.core.api_send(42, 'Hola')
        self.assertEqual(self.pending[0].text, 'Hola')
        self.assertEqual(len(self.client.sent), 1)

    async def test_offline_restart_and_a_different_identity_in_the_same_slot(self):
        with TemporaryDirectory() as folder:
            self.core.root = Path(folder)
            self.core.accounts.identities = {'one': 12345}
            self.client.queue.append(True)
            await self.style(enabled=True, language='af')
            self.core.accounts.services['one'].backend = None
            del self.core._writing_preferences
            await self.core.api_send(42, 'Hola')
            self.assertEqual(self.pending[0].ai_style['language'], 'af')
            self.assertEqual(self.pending[0].text, 'Hola')
            self.core.accounts.identities['one'] = 99999
            await self.core.api_send(42, 'Hola')
            self.assertIsNone(self.pending[1].ai_style)

    async def test_saved_custom_tone_resolves_without_serializing_its_secret_fields(self):
        catalogue = t.aicompose.Tones(5, [t.AiComposeTone(33, -991, 'slug', 'Personal')], [])
        self.client.queue.extend([catalogue, True])
        await self.core.api_ai_tones('one')
        await self.style(enabled=True, tone='id:33')
        await self.core.api_send(42, 'Hola')
        self.assertNotIn('-991', json.dumps(self.pending[0].ai_style))
        del self.core.backend._ai_tones
        self.client.queue.extend([catalogue, reply('Buenas')])
        await self.deliver()
        self.assertEqual(self.client.sent[-1].tone.access_hash, -991)
        self.assertEqual(self.pending[0].text, 'Buenas')

    async def test_offline_send_takes_an_immutable_snapshot_without_waiting_for_ai(self):
        self.client.queue.extend([True, True])
        await self.style(enabled=True, language='en')
        key = await self.core.api_send(42, 'Hola', reply_to=33, account='one')
        self.assertEqual(self.pending[0].key, key['key'])
        self.assertEqual(len(self.client.sent), 1)
        await self.style(enabled=False)
        self.client.queue.append(reply('Hello'))
        await self.deliver()
        await self.deliver()
        self.assertEqual(self.pending[0].text, 'Hello')
        self.assertEqual(len(self.client.sent), 3)
        await self.core.api_send(42, 'Hola', account='one', reply_to=33)
        self.assertIsNone(self.pending[1].ai_style)
        self.assertNotEqual(self.pending[0].key, self.pending[1].key)

    async def test_queue_failure_does_not_consume_the_accepted_text(self):
        self.client.queue.append(True)
        await self.style(enabled=True, language='en')
        await self.style('applied', text='Hello')
        previous = self.core.outbox.add
        self.core.outbox.add = Mock(side_effect=OSError('full'))
        with self.assertRaises(OSError):
            await self.core.api_send(42, 'Hello')
        self.core.outbox.add = previous
        await self.core.api_send(42, 'Hello')
        await self.deliver()
        self.assertEqual(self.pending[0].text, 'Hello')
        self.assertEqual(len(self.client.sent), 1)
