"""Telegram-native AI drafts and tones. All requests are serialized locally, never sent."""
import asyncio
import json
from types import SimpleNamespace as NS
from unittest import IsolatedAsyncioTestCase, TestCase

from telethon import functions as f, types as t
from tg_ascii.message_tools import formatted_entities
from tg_ascii_mobile.ai_writer import _slug
from tg_ascii_mobile.ai_writer_rich import read_rich, rich_draft
from tg_ascii_mobile.core import Core, UNLOCKED_METHODS

DOC = 7_000_000_000_000_015_699
TONE = 6_000_000_000_000_001_765
RPC = f.aicompose


def custom(creator=True, title='Conversación'):
    return t.AiComposeTone(TONE, -559, 'ab_C1', title, creator=creator, emoji_id=DOC, author_id=41, prompt='Informal')


class Client:
    def __init__(self):
        self.sent = []
        self.queue = []
        self.watchers = []

    def add_event_handler(self, fn, event):
        self.watchers.append(fn)

    async def __call__(self, request):
        bytes(request)  # exercise the actual installed Telethon layer, including long IDs and optional TL flags
        self.sent.append(request)
        reply = self.queue.pop(0)
        if isinstance(reply, BaseException):
            raise reply
        if isinstance(reply, asyncio.Future):
            return await reply
        return reply


class Writer(IsolatedAsyncioTestCase):
    def setUp(self):
        self.client = Client()
        self.backend = NS(client=self.client)
        self.core = Core.__new__(Core)
        self.core.locked = False
        self.core.accounts = NS(current='a', services={'a': NS(backend=self.backend), 'b': NS(backend=NS(client=Client()))})

    async def tones(self, creator=True):
        self.client.queue.append(t.aicompose.Tones(-111, [t.AiComposeToneDefault('concise', DOC, 'Breve'),
                                                          custom(creator)], [t.User(41, first_name='Ada')]))
        return await self.core.api_ai_tones('a')

    async def test_hash_not_modified_and_per_account_isolation(self):
        data = await self.tones()
        self.assertEqual(self.client.sent[0].hash, 0)
        self.assertEqual(data['tones'][0]['key'], 'default:concise')
        self.assertEqual(data['tones'][1]['key'], f'id:{TONE}')
        self.assertEqual(data['tones'][1]['author'], 'Ada')
        self.assertNotIn('access_hash', json.dumps(data))
        self.client.queue.append(t.aicompose.TonesNotModified())
        self.assertEqual(await self.core.api_ai_tones('a'), data)
        self.assertEqual(self.client.sent[-1].hash, -111)
        self.core.accounts.current = 'b'
        with self.assertRaises(ValueError):
            await self.core.api_ai_write('b', 'a', f'id:{TONE}')
        with self.assertRaises(ValueError):
            await self.core.api_ai_tones('a')
        self.assertFalse(self.core.backend.client.sent)

    async def test_remote_tone_update_refreshes_only_the_original_unlocked_account(self):
        await self.tones()
        self.client.queue.append(t.aicompose.Tones(-222, [], []))
        changed, = self.client.watchers
        await changed(t.UpdateAiComposeTones())
        self.assertEqual(self.client.sent[-1].hash, -111)
        self.assertEqual(self.backend._ai_tones.saved, {})
        self.core.locked = True
        await changed(t.UpdateAiComposeTones())
        self.assertEqual(len(self.client.sent), 2)
        self.assertIsNone(self.backend._ai_tones.hash)

    async def test_config_and_create_update_display_author_and_delete(self):
        self.backend._capability_config = {'aicompose_tone_title_length_max': 4, 'aicompose_tone_prompt_length_max': 6,
                                           'aicompose_tone_examples_num': 2}
        data = await self.tones()
        self.assertEqual((data['title_max'], data['prompt_max'], data['examples']), (4, 6, 2))
        values = dict(emoji_id=str(DOC), title='🙂🙂🙂🙂', prompt='Ágil', display_author=True)
        for key, bad in [('title', 'Largo'), ('prompt', 'Demasiado'), ('emoji_id', '0'), ('emoji_id', str(2**63))]:
            with self.assertRaises(ValueError):
                await self.core.api_ai_tone('a', 'create', values=dict(values, **{key: bad}))
        self.client.queue.extend([custom(), custom(title='Otro'), True])
        tone = (await self.core.api_ai_tone('a', 'create', values=values))['tone']
        req = self.client.sent[-1]
        self.assertIsInstance(req, RPC.CreateToneRequest)
        self.assertEqual((req.emoji_id, req.display_author), (DOC, True))
        result = await self.core.api_ai_tone('a', 'update', tone['key'], dict(values, title='Otro', display_author=False))
        self.assertEqual(result['tone']['title'], 'Otro')
        self.assertIsInstance(self.client.sent[-1], RPC.UpdateToneRequest)
        self.assertIs(self.client.sent[-1].display_author, False)
        await self.core.api_ai_tone('a', 'delete', tone['key'])
        self.assertIsInstance(self.client.sent[-1], RPC.DeleteToneRequest)
        with self.assertRaises(ValueError):
            await self.core.api_ai_tone('a', 'delete', tone['key'])
        await self.tones()
        self.assertEqual(self.client.sent[-1].hash, 0)

    async def test_resolve_example_and_install_do_not_imply_ownership(self):
        sample = t.TextWithEntities('Hi 😎', [t.MessageEntityCustomEmoji(3, 2, DOC)])
        self.client.queue.extend([t.aicompose.Tones(5, [custom(False)], []),
                                  t.AiComposeToneExample(t.TextWithEntities('Hi', []), sample), True, True])
        row = (await self.core.api_ai_tone('a', 'resolve', 'https://t.me/addstyle/ab_C1'))['tone']
        self.assertIsInstance(self.client.sent[-1].tone, t.InputAiComposeToneSlug)
        self.assertFalse(row['creator'] or row['saved'] or row['prompt'])
        for action in ('update', 'delete'):
            with self.assertRaises(ValueError):
                await self.core.api_ai_tone('a', action, row['key'])
        example = await self.core.api_ai_tone('a', 'example', row['key'], {'num': 1})
        self.assertEqual(example['after']['custom'], [[3, 4, str(DOC), '😎']])
        self.assertEqual(self.client.sent[-1].num, 1)
        for action, unsave in [('save', False), ('remove', True)]:
            await self.core.api_ai_tone('a', action, row['key'])
            req = self.client.sent[-1]
            self.assertIsInstance(req, RPC.SaveToneRequest)
            self.assertEqual((req.tone.id, req.tone.access_hash, req.unsave), (TONE, -559, unsave))

    async def test_shared_tone_uses_slug_until_saved_and_can_be_deleted_elsewhere(self):
        reply = t.messages.ComposedMessageWithAI(t.TextWithEntities('Hi', []))
        self.client.queue.extend([t.aicompose.Tones(5, [custom(False)], []), reply, True, reply,
                                  t.aicompose.Tones(6, [], [])])
        key = (await self.core.api_ai_tone('a', 'resolve', 'ab_C1'))['tone']['key']
        await self.core.api_ai_write('a', 'hey', tone=key)
        self.assertEqual(self.client.sent[-1].tone, t.InputAiComposeToneSlug('ab_C1'))
        await self.core.api_ai_tone('a', 'save', key)
        await self.core.api_ai_write('a', 'hey', tone=key)
        self.assertEqual(self.client.sent[-1].tone, t.InputAiComposeToneID(TONE, -559))
        await self.core.api_ai_tones('a')
        with self.assertRaises(ValueError):
            await self.core.api_ai_write('a', 'hey', tone=key)

    async def test_tones_are_combinable_and_plain_preview_has_exact_positions_and_diff(self):
        await self.tones()
        original = '😎 😀 😎'
        answer = t.TextWithEntities(original, [t.MessageEntityCustomEmoji(6, 2, DOC)])
        changes = t.TextWithEntities('ok', [t.MessageEntityDiffReplace(0, 2, 'ko')])
        for tone, prompt, expected in [('default:concise', '', t.InputAiComposeToneDefault),
                                       (f'id:{TONE}', '', t.InputAiComposeToneID),
                                       ('', 'Una sola vez', t.InputAiComposeToneSingleUse)]:
            self.client.queue.append(t.messages.ComposedMessageWithAI(answer, changes))
            reply = await self.core.api_ai_write('a', original, tone=tone, proofread=True, emojify=True,
                                                language='ca', custom=[[4, 5, str(DOC), '😎']], prompt=prompt)
            req = self.client.sent[-1]
            self.assertIsInstance(req, f.messages.ComposeMessageWithAIRequest)
            self.assertIsInstance(req.tone, expected)
            self.assertTrue(req.proofread and req.emojify)
            self.assertEqual((req.translate_to_lang, req.text.entities[0].offset), ('ca', 6))
            self.assertEqual(reply['custom'], [[4, 5, str(DOC), '😎']])
            self.assertEqual(reply['diff']['changes'], [[0, 2, 'replace', 'ko']])

    async def test_rich_request_roundtrip_keeps_styling_emoji_and_links(self):
        text = '😎 uno 😎\ndos\ntres'
        formats = [[0, 7, 'bold', ''], [2, 5, 'italic', ''], [8, 11, 'link', 'https://t.me/telegram'],
                   [12, 16, 'collapsed_quote', '']]
        emoji = [[6, 7, str(DOC), '😎']]
        blocks = rich_draft(text, formats, [[6, 7, DOC, '😎']]).blocks
        self.client.queue.append(t.messages.ComposedRichMessageWithAI(t.RichMessage(blocks, [], [])))
        data = await self.core.api_ai_write('a', text, proofread=True, formats=formats, custom=emoji)
        req = self.client.sent[-1]
        self.assertIsInstance(req, f.messages.ComposeRichMessageWithAIRequest)
        self.assertIsInstance(req.text, t.InputRichMessage)
        self.assertIsInstance(req.text.blocks[-1], t.PageBlockBlockquote)
        self.assertTrue(req.text.blocks[-1].collapsed)
        self.assertEqual((data['text'], data['draft_formats'], data['custom']), (text, formats, emoji))
        self.assertEqual(data['formats'][0][:2], [0, 9])

    async def test_no_retry_after_mutation_or_late_result_after_lock(self):
        await self.tones()
        self.client.queue.append(TimeoutError())
        with self.assertRaises(TimeoutError):
            await self.core.api_ai_tone('a', 'delete', f'id:{TONE}')
        self.assertEqual(len(self.client.sent), 2)
        pending = asyncio.get_running_loop().create_future()
        self.client.queue.append(pending)
        task = asyncio.create_task(self.core.api_ai_write('a', 'Hi', proofread=True))
        while len(self.client.sent) < 3 and not task.done():
            await asyncio.sleep(0)
        self.core.locked = True
        pending.set_result(t.messages.ComposedMessageWithAI(t.TextWithEntities('Hello', [])))
        with self.assertRaises(ValueError):
            await task
        self.assertTrue(UNLOCKED_METHODS.isdisjoint({'ai_tone', 'ai_tones', 'ai_write'}))

    async def test_no_request_for_invalid_drafts(self):
        for args in [{}, {'tone': 'id:1'}, {'tone': 'default:x', 'prompt': 'test'},
                     {'language': 'en#>'}, {'language': 'en', 'formats': [[0, 10, 'bold', '']]},
                     {'proofread': True, 'custom': [[0, 1, str(DOC), 'b']]},
                     {'proofread': True, 'formats': [[0, 1, 'link', 'javascript:foo']]}]:
            with self.assertRaises(ValueError):
                await self.core.api_ai_write('a', 'abc', **args)
        self.assertEqual(self.client.sent, [])


class Rich(TestCase):
    def test_tone_links(self):
        for link in ['Ab_15', 'https://t.me/addstyle/Ab_15', 't.me/addstyle/Ab_15', 'tg://addstyle?slug=Ab_15']:
            self.assertEqual(_slug(link), 'Ab_15')
        for link in ['https://t.me.evil.org/addstyle/foo', 'tg://addstyle?slug=x&slug=y', 'https://t.me/other/x',
                     'https://t.me/addstyle/a/b', 'tg://resolve?slug=a', 'https://x@t.me/addstyle/x', '']:
            with self.assertRaises(ValueError):
                _slug(link)

    def test_no_partial_or_unrepresentable_answers(self):
        for blocks, partial in [([t.PageBlockDivider()], False), ([t.PageBlockParagraph(t.TextPlain('a'))], True)]:
            with self.assertRaises(ValueError):
                read_rich(t.RichMessage(blocks, [], [], part=partial))

    def test_text_syntax_is_literal(self):
        text = '🪐<a> *abc*'
        for style in ('bold', 'italic', 'underline', 'spoiler', 'code', 'strike', 'quote', 'collapsed_quote'):
            spans = [(0, len(text), style, '')]
            draft = rich_draft(text, spans, [])
            self.assertTrue(bytes(draft))
            value = read_rich(t.RichMessage(draft.blocks, [], []))
            self.assertEqual(value.text, text)
            self.assertEqual(value.entities, formatted_entities(text, spans))

    def test_quote_boundaries_and_caption(self):
        for text, quotes in [('uno dos tres', [(4, 7)]), ('A\nB', [(0, 2)]), ('A\nB', [(1, 3)]),
                             ('\nA\n', [(1, 2)]), ('A\nB', [(0, 1), (2, 3)]), ('A\n\nB', [(0, 1), (3, 4)])]:
            spans = [(a, b, 'quote', '') for a, b in quotes]
            boundaries = []
            draft = rich_draft(text, spans, [], boundaries=boundaries)
            result = read_rich(t.RichMessage(draft.blocks, [], []), boundaries=boundaries)
            self.assertEqual(result.text, text)
            self.assertEqual(result.entities, formatted_entities(text, spans))
        block = t.PageBlockBlockquote(t.TextPlain('Hola'), t.TextPlain('Ana'))
        result = read_rich(t.RichMessage([block], [], []))
        self.assertEqual(result.text, 'Hola\nAna')
        self.assertEqual(result.entities[0].length, 4)

    def test_language_coverage(self):
        from tg_ascii_mobile import translations_mobile_43d as table, strings
        self.assertLessEqual(set(table.KEYS), set(strings.web_keys()))
        from tg_ascii.i18n import LANGUAGES
        from tg_ascii.translations import CATALOGUES
        strings.install()
        for language in set(LANGUAGES) - {'en'}:
            self.assertTrue(all(CATALOGUES[language].get(key) for key in table.KEYS), language)
        for words in table.LABELS.values():
            self.assertEqual(len(words), len(table.KEYS))
            self.assertTrue(all(word.strip() for word in words))
