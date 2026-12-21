"""Regression for iPhone account entry in optimized SwiftUI builds."""
import re
import unittest
from pathlib import Path


class ModernListStack(unittest.TestCase):
    def test_list_container_limits_generic_depth_and_preserves_lazy_rows(self):
        swift = (Path(__file__).resolve().parents[1] / 'native/ios/App/TGModern.swift').read_text()
        boundary, rest = swift.split('private struct TGModernListLayer: View {', 1)[1].split('struct TGModernChatListView: View {', 1)
        self.assertIn('render = { AnyView(build()) }', boundary)
        table = rest.split('private var chatTable: some View {', 1)[1].split('private var listSurface:', 1)[0]
        self.assertIn('ForEach(rows)', table)
        self.assertNotIn('AnyView(', table)
        self.assertNotIn('TGModernListLayer', table)
        # Each fixed layer starts from a stable, deferred container. Moving all
        # modifiers back to one opaque type recreates the startup crash.
        blocks = rest.split('private var listSurface:', 1)[1].split('private func syncHold()', 1)[0]
        layers = re.split(r'TGModernListLayer \{ self\.(\w+) \}', blocks)
        self.assertEqual(layers[1::2], ['chatTable', 'listSurface', 'listBody', 'listNavigation',
                                         'listSearch', 'listLifecycle'])
        for name, body in zip(layers[1::2], layers[2::2]):
            self.assertLessEqual(len(re.findall(r'^        \.\w+', body, re.M)), 10, name)
