"""News uses a channel's own palette independently of the rest of the interface."""
from types import SimpleNamespace
import unittest

from tg_ascii_mobile.news_controls import present
from tg_ascii_mobile.peer_style import PeerStyles
from tg_ascii_mobile.presentation import validated


class NewsColors(unittest.TestCase):
    def test_default_and_accent_are_independent(self):
        self.assertTrue(validated({})['news_peer_colors'])
        self.assertTrue(validated({'peer_colors': False})['news_peer_colors'])
        self.assertFalse(validated({'news_peer_colors': False})['news_peer_colors'])

    def test_recommendations_use_account_local_light_and_dark_without_requests(self):
        styles = PeerStyles()
        styles.names[0] = {'light': ['#aabbcc'], 'dark': ['#112233']}
        core = SimpleNamespace(peer_styles=styles, text=lambda value: value)
        channel = {'id': 42, 'peer': -1000000000007, 'color': 0, 'channel': 'QA'}
        result = present(core, None, [channel.copy()])[0]
        self.assertEqual(result['peer_style'], {'color': 0, **styles.names[0]})
        core.peer_styles = PeerStyles()
        self.assertEqual(present(core, None, [channel.copy()])[0]['peer_style'], {'color': 0})
        self.assertNotIn('peer_style', present(core, None, [{'peer': -1000000000007, 'id': 42}])[0])
