"""Native chat: the local core preserves exact custom emoji entities across edits."""
from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, Mock

from telethon.tl.types import MessageEntityCustomEmoji
from tg_ascii_mobile.core import Core, message_emoji_spans


class ChatEdit(IsolatedAsyncioTestCase):
    def test_exact_fallback_and_utf16_positions(self):
        message = SimpleNamespace(raw_text='😀a😀', entities=[MessageEntityCustomEmoji(3, 2, 8502)],
                                  custom_emojis=[(8502, '😀')])
        self.assertEqual(message_emoji_spans(message, message.raw_text, False), [[2, 3, '8502', '😀']])
        self.assertEqual(message_emoji_spans(message, 'Foto', True), [[2, 3, '8502', '😀']])
        self.assertEqual(message_emoji_spans(message, 'Unrelated', False), [])

    async def test_edit_preserves_the_surviving_document(self):
        core = SimpleNamespace(backend=Mock(), outgoing_format=Core.outgoing_format, _action=AsyncMock())
        await Core.api_edit(core, 201, 7, '😀a😀!', custom=[[2, 3, '8502', '😀']])
        entities = core.backend.edit_existing.call_args.kwargs['entities']
        self.assertEqual([(e.document_id, e.offset, e.length) for e in entities], [(8502, 3, 2)])
        await Core.api_edit(core, 201, 7, 'plain')
        core.backend.edit_existing.assert_called_with(201, 7, 'plain')
        with self.assertRaises(ValueError):
            await Core.api_edit(core, 201, 7, 'changed', custom=[[0, 1, '8502', '😀']])
        self.assertEqual(core.backend.edit_existing.call_count, 2)
