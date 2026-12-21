"""Desktop final features on synthetic peers, Telegram requests and real Tk controls."""
import asyncio
import tkinter as tk
from tkinter import ttk
from types import SimpleNamespace as NS
import unittest
from unittest.mock import AsyncMock, Mock, patch

from telethon import functions, types
from tg_ascii import desktop_composition as comp, desktop_cloud as cloud, outbox
from tg_ascii.backend import Message
from tg_ascii.desktop_modern import DesktopModern
import test_desktop_cloud_531 as fixture


class TestRendering(unittest.TestCase):
    def test_tool_labels_use_catalogues_without_changing_spanish_or_english(self):
        from tg_ascii.i18n import LANGUAGES, get_language, set_language, tr
        from tg_ascii.interface_layout import caption, _TOOL_KEYS
        self.addCleanup(set_language, get_language())
        for lang in LANGUAGES:
            set_language(lang)
            with self.subTest(lang=lang):
                for page, (en, es) in cloud.TITLES.items():
                    expected = caption(en, es) if lang == 'en' or lang.startswith('es') else tr(_TOOL_KEYS.get(en, en))
                    self.assertEqual(cloud.title(page), expected)
                if not lang.startswith('es') and lang != 'en':
                    self.assertEqual(comp.caption('Quote selection', ''), tr('Quote selection'))
                    self.assertEqual(comp.caption('Inline bot', ''), tr('Inline bot'))
                    self.assertIn('GIF',comp.caption('GIF change failed.', ''))
        set_language('ca')
        self.assertEqual(comp.caption('Quote fragment…', 'Citar fragmento…'), 'Cita la selecció')
        self.assertEqual(comp.caption('Inline bot', 'Bot integrado'), 'Bot en línia')

    def test_fragment_uses_utf16_and_checks_original_text(self):
        self.assertEqual(comp.fragment('🌼a🌼a', '🌼a🌼', 'a'), dict(quote='a', quote_offset=5))
        self.assertIsNone(comp.fragment('b', 'a', 'b'))
        self.assertIsNone(comp.fragment(' ', '', ' '))

    def test_author_and_caption_layout(self):
        row = Message(8, 'Alex', 'hello', '', media=object(), media_kind='image', member_tag='A\nB',
                      via_username='bot', effect_id='17', effect_emoji='🌻')
        self.assertEqual(comp.author(row), 'Alex · ‹A B› · via @bot · 🌻')
        self.assertTrue(comp.media_first(row))
        row.caption_above = True
        self.assertFalse(comp.media_first(row))

    def test_server_preview_is_compact_by_choice_and_non_web_urls_do_not_open(self):
        page = NS(url='https://example.org/',site_name='Site',title='Title',description='Body')
        row = Message(8, 'Alex', 'hello', '', webpage=page, preview_size='small')
        self.assertNotIn('Body', comp.web_preview(row)[0])
        row.preview_size = 'large'
        self.assertIn('Body', comp.web_preview(row)[0])
        page.url = 'file:///path'
        self.assertIsNone(comp.web_preview(row))

    def test_status_only_special_packs_use_highlight(self):
        view = NS(preferences=NS(values={}), _emoji_text_color={('a', 8): (False, True)})
        with patch('tg_ascii.appearance.app_palette', return_value={'strong':'#aa4488'}):
            self.assertEqual(DesktopModern.status_tint(view,8,'a'), '#aa4488')
            self.assertIsNone(DesktopModern.emoji_tint(view,8,'a'))
            self.assertIsNone(DesktopModern.status_tint(view,8,'b'))

    def test_direct_album_flag_is_reset_after_cancel(self):
        async def send():
            request = functions.messages.SendMultiMediaRequest(types.InputPeerSelf(), [])
            self.assertTrue(request.invert_media)
            raise asyncio.CancelledError
        async def run():
            deliver = cloud.direct_sender(NS(), 9)
            with self.assertRaises(asyncio.CancelledError):
                await deliver(send, caption_above=True)
            self.assertFalse(outbox._ABOVE.get())
            self.assertFalse(functions.messages.SendMultiMediaRequest(types.InputPeerSelf(), []).invert_media)
        asyncio.run(run())


class TestWindows(unittest.TestCase):
    dialog = fixture.NativeTools.dialog
    close = fixture.NativeTools.close
    click = fixture.NativeTools.click

    def setUp(self):
        fixture.NativeTools.setUp(self)
        self.app.editor = tk.Text(self.root)
        self.app.snapshot_formats = lambda: []
        self.app.snapshot_custom = lambda: []
        self.app.editor.insert('end', 'draft')

    def test_send_does_not_remove_new_text_or_replace_other_draft_on_inline_search(self):
        self.panel.side_effect = [dict(title='Composer'), dict(sent=True, done=True)]
        window = comp.compose(self.app, 'effects')
        self.assertEqual(self.panel.await_args.args[-1]['text'], 'draft')
        self.app.editor.insert('end','changed')
        window.invoke(dict(page='compose_send'))
        self.assertTrue(window.closed)
        self.assertEqual(self.app.editor.get('1.0','end-1c'), 'draftchanged')
        self.panel.side_effect = [dict(title='Bot'), dict(sent=True,done=True)]
        window = comp.compose(self.app,'bot')
        window.invoke(dict(page='inline_send'))
        self.assertEqual(self.app.editor.get('1.0','end-1c'), 'draftchanged')

    def test_linked_forum_window_reads_editor_custom_emoji_in_selected_topic(self):
        self.app.topic_id = 43
        del self.app.snapshot_custom
        self.app.editor.snapshot_custom = lambda: [(0,2,123,'🌸')]
        self.panel.return_value = dict(title='Preview')
        win = comp.compose(self.app, 'preview')
        self.assertEqual(self.panel.await_args.args[3], 43)
        self.assertEqual(self.panel.await_args.args[-1]['custom'], [(0,2,123,'🌸')])
        self.app.topic_id = 45
        self.assertFalse(win.valid())

    def test_affirmed_send_clears_only_current_draft(self):
        self.panel.side_effect = [dict(title='Preview'), dict(sent=True, done=True)]
        self.app.drafts = {fixture.PEER:'draft', -55:'other'}
        window = comp.compose(self.app, 'preview')
        window.invoke(dict(page='compose_send'))
        self.assertEqual(self.app.editor.get('1.0','end-1c'),'')
        self.assertEqual(self.app.drafts, {-55:'other'})

    def test_protection_closes_message_window_and_blocks_copy(self):
        self.app.history = history = tk.Text(self.root)
        row = Message(40, 'Alex', '🌟okok', '')
        self.app.messages = [row]
        history.insert('end', row.text, ('msg_40',))
        history.tag_add('sel','1.0','end-1c')
        self.assertEqual(comp.history_fragment(self.app,row), dict(quote=row.text,quote_offset=0))
        comp.guard_history(self.app)
        popup = tk.Toplevel(self.root)
        popup._message_scope = ('a',fixture.PEER)
        self.app.popups = [popup]
        cloud.update_peer(self.app, fixture.PEER,'a',self.backend,dict(protected=True))
        self.assertFalse(popup.winfo_exists())
        self.assertTrue(comp.blocked(self.app,row))
        self.assertFalse(history.cget('exportselection'))
        with patch.object(comp,'compose') as open_preview:
            comp.quote(self.app,row,selected={'quote':row.text})
            open_preview.assert_not_called()

    def test_invite_qr_is_local(self):
        self.panel.return_value = dict(title='Invitation', qr='https://t.me/+Synthetic')
        panel = cloud.show(self.app, 'invites', fixture.PEER)
        self.assertTrue(any(getattr(w, 'image', None) for w in fixture.widgets(panel.body)))
        self.assertEqual(self.panel.await_count, 1)

    def test_caption_control_is_draft_specific_and_avoids_file_mode(self):
        self.app.attachment_bar = ttk.Frame(self.root)
        paths = ('sample.png',)
        comp.update_caption(self.app, paths)
        self.app._caption_toggle.invoke()
        self.assertEqual(comp.caption_options(self.app, paths), {'caption_above':True})
        self.app.preferences.values['default_photo_quality']='original'
        comp.update_caption(self.app, paths)
        self.assertFalse(comp.caption_options(self.app, paths))
        self.assertTrue(self.app._caption_toggle.instate(['disabled']))
        self.app.preferences.values.clear()
        self.app.topic_id = 17
        self.assertFalse(comp.caption_options(self.app, paths))

    def test_gif_remove_requires_confirmation_and_fresh_document(self):
        document = types.Document(17, 18, b'ref', None, 'video/mp4', 42, 2, [])
        self.backend.client = AsyncMock(side_effect=[NS(gifs=[document]),NS(gifs=[document]), True])
        self.app.call = lambda request,done,label: done(asyncio.run(request))
        refresh = Mock()
        with patch('tg_ascii.app_dialogs.messagebox.askyesno', side_effect=[False, True]):
            for _ in range(2):
                comp.manage_picker_gif(self.app, self.root, document, lambda:True, refresh)
        refresh.assert_called_once()
        last = self.backend.client.await_args.args[0]
        self.assertIsInstance(last,functions.messages.SaveGifRequest)
        self.assertTrue(last.unsave)
        self.assertEqual(last.id.id,17)
