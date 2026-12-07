"""3.5.1: story viewer layout & menu layering regression tests."""
from pathlib import Path
import re
import unittest

WEB = Path(__file__).resolve().parents[1] / 'src' / 'tg_ascii_mobile' / 'web'


def _z_index(css, selector):
    pattern = re.escape(selector) + r'\s*\{[^}]*\bz-index:\s*(\d+)'
    match = re.search(pattern, css)
    if not match:
        raise AssertionError(f'Missing z-index for {selector}')
    return int(match.group(1))


class StoryViewer351Tests(unittest.TestCase):
    def test_no_top_layer_show_modal_traps_sheets_or_toasts(self):
        for name in ('stories.js', 'media_gallery.js', 'app.js'):
            source = (WEB / name).read_text('utf-8')
            self.assertNotIn('showModal(', source, f'{name} still calls showModal()')
        self.assertIn('function openMediaDialog(layer)', (WEB / 'app.js').read_text('utf-8'))

    def test_z_index_stacking_order_places_sheets_and_toasts_above_media_viewer(self):
        css = (WEB / 'app.css').read_text('utf-8')
        viewer_z = _z_index(css, '.media-viewer[open]')
        sheet_z = _z_index(css, '#sheet-layer')
        toast_z = _z_index(css, '#toast')
        group_call_z = _z_index(css, '#group-call-layer')
        call_z = _z_index(css, '#call-layer')
        self.assertLess(viewer_z, sheet_z)
        self.assertLess(sheet_z, toast_z)
        self.assertLess(toast_z, group_call_z)
        self.assertLess(group_call_z, call_z)

    def test_story_viewer_safe_area_and_navigation_bars(self):
        css = (WEB / 'app.css').read_text('utf-8')
        stories = (WEB / 'stories.js').read_text('utf-8')
        progress = re.search(r'\.story-progress\s*\{([^}]*)\}', css)
        self.assertIsNotNone(progress)
        self.assertIn('var(--top)', progress.group(1))
        head = re.search(r'\.story-viewer\s+\.story-head\s*\{([^}]*)\}', css)
        self.assertIsNotNone(head)
        self.assertNotIn('var(--top)', head.group(1))
        self.assertNotIn('bar story-nav', stories)
        self.assertIn("class: 'story-nav'", stories)
        self.assertIn("symbolButton('⋯', t('More')", stories)

    def test_android_back_closes_sheet_before_media_viewer(self):
        app = (WEB / 'app.js').read_text('utf-8')
        match = re.search(r'window\.tgBack\s*=\s*\(\)\s*=>\s*\{([\s\S]*?)\n\};', app)
        self.assertIsNotNone(match)
        body = match.group(1)
        self.assertLess(body.index('closeSheet()'), body.index('shown.close()'))
