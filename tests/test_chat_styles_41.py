"""4.1: author colours, quoted authors and link previews in the four native chat layouts."""
from pathlib import Path
from types import SimpleNamespace
import unittest

from tg_ascii_mobile.core import Core


NATIVE = Path(__file__).resolve().parents[1] / 'native'


class ChatStyles(unittest.TestCase):
    def test_preview_payload_is_the_one_from_telegram(self):
        page = SimpleNamespace(url='https://example.test/a', site_name='Example', title='Story',
                               description='A' * 620, photo=object())
        core = SimpleNamespace(text=lambda text: text)
        self.assertEqual(Core.webpage_json(core, page), {
            'url': page.url, 'site': 'Example', 'title': 'Story', 'description': 'A' * 600, 'photo': True,
            'w': 0, 'h': 0,  # 5.1: the photo's size, unknown here (its sizes do not say)
        })
        page.url = ''
        self.assertIsNone(Core.webpage_json(core, page))

    def test_layouts_share_the_message_author_but_resolve_the_quote_separately(self):
        for platform, extension in [('ios', 'swift'), ('android', 'kt')]:
            app = NATIVE / platform / 'App'
            for layout in ['TGChatView', 'TGModernChatView']:
                with self.subTest(platform=platform, layout=layout):
                    screen = (app / f'{layout}.{extension}').read_text('utf-8')
                    self.assertIn('message.authorStyle(', screen)
                    self.assertIn('author.nameColor(', screen)
                    self.assertIn('TGReplyPreview(', screen)
                    self.assertIn('TGReplyTarget(', screen)
                    self.assertIn('TGLinkPreviewCard(', screen)
                    self.assertRegex(screen, r'quoteStyle[: =]+author')
            with self.subTest(platform=platform):
                rich = (app / ('TGRichText.swift' if platform == 'ios' else 'TGRichTextViews.kt')).read_text('utf-8')
                self.assertIn('original?.authorStyle(', rich)
                self.assertIn('reply.replyStyle', rich)
                self.assertIn('reply.replySender', rich)
                self.assertIn('original.emoji', rich)
                self.assertIn('target.emoji', rich)
                self.assertIn('TGPeerStripe(', rich)
                self.assertIn('TGPeerPattern(', rich)
                self.assertRegex(rich, r'TGPeerBlock\(store[^\n]+quoteStyle')
                self.assertIn('Go to message', rich)
                body = (app / f'TGWallpaperViews.{extension}').read_text('utf-8')
                self.assertGreaterEqual(body.count('quoteStyle: quoteStyle' if platform == 'ios' else
                                                   'quoteStyle = quoteStyle'), 2)

    def test_previews_use_the_existing_url_policy_and_late_updates_target_originals(self):
        for platform, extension in [('ios', 'swift'), ('android', 'kt')]:
            with self.subTest(platform=platform):
                model = (NATIVE / platform / 'App' / f'TGConversation.{extension}').read_text('utf-8')
                self.assertIn('TGTextLink.browserUrl(' if platform == 'android' else 'TGTextLink.browserURL(', model)
                for field in ('peer_style', 'reply_style', 'reply_sender', 'webpage'):
                    self.assertIn(f'"{field}"', model)
                self.assertIn('"reply_styles"', model)
                self.assertIn('message.replyTo', model)
                self.assertIn('originals[', model)
                self.assertIn('applyPeerPalette(', model)
                self.assertRegex(model, r'palette.apply\(\w+\.peerStyle\)')
                self.assertRegex(model, r'palette.apply\(\w+\.replyStyle\)')
