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


class PhotoReplaced(IsolatedAsyncioTestCase):
    """4.0.2: one's own photo edited again replaces the picture in its message."""

    def core(self, folder, queued=False):
        from pathlib import Path
        staged = Path(folder) / 'k-photo.png'
        staged.write_bytes(b'png')
        core = SimpleNamespace(backend=Mock(), outgoing_format=Core.outgoing_format,
                               _action=AsyncMock(return_value={'queued': queued}),
                               staged=lambda key: Path(folder) / key)
        core.backend.checked_message = AsyncMock(return_value=SimpleNamespace(raw_text='La terraza'))
        return core, staged

    async def test_the_caption_stays_and_the_staged_file_goes(self):
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            core, staged = self.core(folder)
            await Core.api_edit(core, 201, 7, media='k-photo.png')
            core.backend.edit_existing.assert_called_with(201, 7, 'La terraza', file=str(staged))
            self.assertFalse(staged.exists())

    async def test_an_edit_kept_for_later_keeps_its_file(self):
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            core, staged = self.core(folder, queued=True)
            await Core.api_edit(core, 201, 7, 'Nuevo pie', media='k-photo.png')
            core.backend.edit_existing.assert_called_with(201, 7, 'Nuevo pie', file=str(staged))
            core.backend.checked_message.assert_not_called()
            self.assertTrue(staged.exists())

    async def test_nothing_to_change_is_refused(self):
        core = SimpleNamespace(backend=Mock(), _action=AsyncMock())
        with self.assertRaises(ValueError):
            await Core.api_edit(core, 201, 7)
