"""The native list header may draw into side insets only when it occupies a single pane."""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


WIDE = (Path(__file__).resolve().parents[1] / 'native/ios/App/TGWide.swift').read_text()


class LandscapeList(unittest.TestCase):
    def test_only_the_single_pane_mask_extends_sideways(self):
        split = WIDE.split('struct TGWideSplit', 1)[1].split('private func divider', 1)[0]
        side, detail = split.split('mainPane\n', 1)
        self.assertIn('.includingSides(wide ? EdgeInsets() : geo.safeAreaInsets)', side)
        self.assertNotIn('.includingSides(', detail)
        self.assertIn('.allowsHitTesting(width >= 1)', side)
        for pane in (side, detail):
            self.assertIn('TGSidesClip(top: theme.presentation.bandTop, bottom: theme.presentation.bandBottom)', pane)
        self.assertIn('var layoutDirectionBehavior: LayoutDirectionBehavior { .mirrors }', WIDE)

    @unittest.skipUnless(sys.platform == 'darwin' and shutil.which('swift'), 'Requires SwiftUI')
    def test_mask_bounds_for_safe_insets_split_and_bands(self):
        shape = 'struct TGSidesClip' + WIDE.split('struct TGSidesClip', 1)[1].split('\n}', 1)[0] + '\n}'
        script = 'import SwiftUI\n' + shape + r"""
let rect = CGRect(x: 0, y: 0, width: 750, height: 381)
for top in [false, true] {
    for bottom in [false, true] {
        let clip = TGSidesClip(top: top, bottom: bottom)
        for wide in [false, true] {
            for (leading, trailing): (CGFloat, CGFloat) in [(0, 0), (62, 62), (62, 0), (0, 62)] {
                let edges = EdgeInsets(top: 42, leading: leading, bottom: 21, trailing: trailing)
                let mask = clip.includingSides(wide ? EdgeInsets() : edges)
                let bounds = mask.path(in: rect).boundingRect
                precondition(bounds.minX == (wide ? 0 : -leading))
                precondition(bounds.maxX == rect.maxX + (wide ? 0 : trailing))
                precondition(top ? bounds.minY == rect.minY : bounds.minY <= rect.minY - edges.top)
                precondition(bottom ? bounds.maxY == rect.maxY : bounds.maxY >= rect.maxY + edges.bottom)
                precondition(clip.path(in: rect).boundingRect.width == rect.width)
            }
        }
    }
}
"""
        with tempfile.TemporaryDirectory() as work:
            source = Path(work) / 'main.swift'
            source.write_text(script)
            subprocess.run(['swift', str(source)], cwd=work, check=True, timeout=60)
