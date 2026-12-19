"""Phase 4a: the wide view of the native interface (iPad, tablets and foldables).

The list beside the chat as the web's render() lays it out (#app.wide), the divider
that keeps `side_width`, «Vista» and the screen changing shape while the app runs.
"""
import importlib.util
from pathlib import Path
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / 'src' / 'tg_ascii_mobile' / 'web' / 'app.js'
IOS = ROOT / 'native' / 'ios' / 'App'
ANDROID = ROOT / 'native' / 'android' / 'App'

sys.path.insert(0, str(ROOT / 'tools' / 'android'))
from fold_config import CHANGES, keep_running_on_fold  # noqa: E402


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def read(path):
    return path.read_text('utf-8')


class SameRulesAsTheWeb(unittest.TestCase):
    """The widths that decide the layout are the web's (app.js WIDE() and listCoversAll())."""

    def test_wide_thresholds(self):
        web = read(WEB)
        self.assertIn("innerWidth >= (layout === 'double' ? 560 : 760)", web)
        self.assertIn('width >= 2 && width >= innerWidth - 160', web)
        ios = read(IOS / 'TGWindows.swift')
        self.assertIn('layout == "double" ? 560 : 760', ios)
        # 5.1: the iPad home decides with its own width (the docked windows' column is not counted).
        self.assertIn('width / windows.textScale >= (windows.layout == "double" ? 560 : 760)', read(IOS / 'TGWide.swift'))
        android = read(ANDROID / 'TGWindowsViews.kt')
        self.assertIn('if (state.layout == "double") 560 else 760', android)
        self.assertIn('windows.sideWidth >= 2 && windows.sideWidth >= width - 160 * windows.textScale',
                      read(IOS / 'TGWide.swift'))
        self.assertIn('sideWidth >= 2 && sideWidth >= viewport - 160 * text', read(ANDROID / 'TGWide.kt'))

    def test_default_width_and_hiding(self):
        """clamp(300px, 34vw, 430px) by default; under 80 hides the list (side_width 1)."""
        for path in (IOS / 'TGWide.swift', ANDROID / 'TGWide.kt'):
            text = read(path)
            with self.subTest(path.name):
                self.assertRegex(text, r'0\.34')
                self.assertRegex(text, r'\b300f?\b')
                self.assertRegex(text, r'\b430f?\b')
                self.assertRegex(text, r'< 80')

    def test_widths_grow_with_the_text(self):
        """Browser zoom grows the web's px and narrows its window: the native widths follow the text size."""
        ios = read(IOS / 'TGWindows.swift')
        self.assertIn('viewportWidth / textScale >= (layout == "double" ? 560 : 760)', ios)
        self.assertIn('UIFontMetrics(forTextStyle: .body).scaledValue(for: 17, compatibleWith: traits) / 17', ios)
        self.assertIn('windows.measure(text: size)', read(IOS / 'TGWindowsViews.swift'))
        self.assertIn('min(max(300 * text, total * 0.34), 430 * text, total - grip)', read(IOS / 'TGWide.swift'))
        self.assertIn('width / tgTextScale() >= if (state.layout == "double") 560 else 760', read(ANDROID / 'TGWindowsViews.kt'))
        android = read(ANDROID / 'TGWide.kt')
        self.assertIn('LocalDensity.current.fontScale.coerceAtLeast(1f)', android)
        self.assertIn('minOf(maxOf(300f * text, viewport * 0.34f), 430f * text, total - grip)', android)
        for path in (ANDROID / 'TGChatList.kt', ANDROID / 'TGModernChatList.kt'):
            self.assertIn('tgListCoversAll(windows.sideWidth, viewport, tgTextScale())', read(path))

    def test_resizing_redraws_only_what_changes(self):
        """5.1.1: a window resized on a Mac (or in Stage Manager) changes its width on every frame. Only what the
        width decides is published: the raw width redrew the whole home, every row of the list, on each frame."""
        windows = read(IOS / 'TGWindows.swift')
        self.assertNotIn('@Published private(set) var viewportWidth', windows)
        self.assertIn('@Published private(set) var wide = false', windows)
        self.assertIn('if next != wide { wide = next }', windows)
        wide = read(IOS / 'TGWide.swift')
        self.assertNotIn('@State private var measuredWidth', wide)
        self.assertIn('@State private var measured = TGMeasuredWidth()', wide)
        self.assertIn('before != (canBeWide(width), coversAll(width))', wide)
        # The split makes its panes outside its GeometryReader, so a new width only lays them out again.
        split = wide[wide.index('struct TGWideSplit'):]
        body = split[split.index('var body: some View {'):]
        self.assertLess(body.index('let sidePane = side(), mainPane = main()'), body.index('GeometryReader { geo in'))
        reader = body[body.index('GeometryReader { geo in'):body.index('.ignoresSafeArea(.container')]
        self.assertNotIn('side()', reader)
        self.assertNotIn('main()', reader)

    def test_both_designs_use_the_split(self):
        self.assertIn('TGHomeStacks(store: store, router: router, modern: false', read(IOS / 'TGChatListView.swift'))
        self.assertIn('TGHomeStacks(store: store, router: router, modern: true', read(IOS / 'TGModern.swift'))
        self.assertIn('TGWideSplit(store, modern = false', read(ANDROID / 'TGChatList.kt'))
        self.assertIn('TGWideSplit(store, modern = true', read(ANDROID / 'TGModernChatList.kt'))


class SideWidth(unittest.IsolatedAsyncioTestCase):
    async def test_preview_keeps_the_divider_like_the_core(self):
        preview = load('native_preview_wide', ROOT / 'tools' / 'native_preview.py')
        core = preview.PreviewCore('wide-test')
        core.command('ready')
        self.assertEqual(core.appearance_record()['side_width'], 0)
        look = await core.call('appearance', {'account': core.account, 'values': {'side_width': 5000}})
        self.assertEqual(look['side_width'], 4000)
        look = await core.call('appearance', {'account': core.account, 'values': {'side_width': -3}})
        self.assertEqual(look['side_width'], 0)
        look = await core.call('appearance', {'account': core.account, 'values': {'side_width': 1}})
        self.assertEqual(look['side_width'], 1)
        # «Restablecer tamaños de paneles» puts the divider back where it starts.
        look = await core.call('appearance', {'account': core.account, 'values': {'side_width': 0, 'windows': []}})
        self.assertEqual(look['side_width'], 0)

    def test_core_and_reset_know_side_width(self):
        core = read(ROOT / 'src' / 'tg_ascii_mobile' / 'core.py')
        self.assertIn("'side_width'", core)
        from tg_ascii_mobile.settings_reset import APPEARANCE_LOOK
        self.assertIn('side_width', APPEARANCE_LOOK)


class ShapeChanges(unittest.TestCase):
    MANIFEST = ('<application>\n        <activity android:windowSoftInputMode="adjustResize"\n'
                '            android:configChanges="orientation|screenSize|screenLayout|keyboardHidden"\n'
                '            android:name="org.beeware.android.MainActivity"\n'
                '            android:exported="true" >\n        </activity>\n'
                '        <activity android:name="org.tgas.windows.ChatWindowActivity" android:configChanges="orientation" />\n'
                '</application>')

    def test_folding_does_not_start_the_app_over(self):
        patched = keep_running_on_fold(self.MANIFEST)
        main = re.search(r'<activity\b[^>]*MainActivity[^>]*>', patched).group(0)
        changes = re.search(r'android:configChanges="([^"]*)"', main).group(1).split('|')
        self.assertEqual(sorted(changes), sorted(CHANGES))
        self.assertIn('smallestScreenSize', changes)
        # Only TeleGraph's activity, and once.
        self.assertIn('ChatWindowActivity" android:configChanges="orientation" />', patched)
        self.assertEqual(keep_running_on_fold(patched), patched)

    def test_activity_without_config_changes(self):
        patched = keep_running_on_fold('<activity android:name="org.beeware.android.MainActivity">')
        self.assertIn('android:configChanges="' + '|'.join(CHANGES) + '"', patched)

    def test_build_and_preview_take_the_changes(self):
        self.assertIn('keep_running_on_fold(text)', read(ROOT / 'tools' / 'patch_ids.py'))
        preview = read(ROOT / 'native' / 'android' / 'Preview' / 'AndroidManifest.xml')
        activity = re.search(r'<activity\s+android:name="\.TGPreviewActivity"[^>]*>', preview).group(0)
        self.assertIn('smallestScreenSize', activity)

    def test_regrouped_chat_stays_open(self):
        """A chat screen that moves between the panes keeps its conversation (iOS opens the new one first)."""
        chat = read(IOS / 'TGChatView.swift')
        self.assertEqual(chat.count('TGConversationHold('), 2)
        wide = read(IOS / 'TGWide.swift')
        self.assertIn('Self.holders[key]?.remove(id)', wide)
        self.assertIn('if opened, Self.holders[key] == nil {', wide)
        self.assertIn('if !covered { close() } else {', wide)
        # 5.1: a covered screen closes it once SwiftUI lets the screen go for good.
        self.assertIn('life.ended = { if Self.holders[key] == nil { close() } }', wide)
        # 5.1: a screen that comes back under a newer one of another chat (a back swipe) waits for it to go.
        self.assertIn('if Self.beneath(id) { Self.waiting[id] = open } else { open() }', wide)

    def test_panes_clip_what_slides_under_them(self):
        self.assertIn('Box(Modifier.weight(1f).fillMaxHeight().clipToBounds(), content = content)',
                      read(ANDROID / 'TGWindowsViews.kt'))
        self.assertIn('.systemGestureExclusion()', read(ANDROID / 'TGWide.kt'))


class LargeText(unittest.TestCase):
    def test_avatar_initials_stay_inside_the_circle(self):
        """Android's sp grow with the text size and the circle does not: the initials are a share of the circle."""
        for name in ('TGChatList.kt', 'TGModernChatList.kt', 'TGProfileDetails.kt'):
            text = read(ANDROID / name)
            with self.subTest(name):
                self.assertNotRegex(text, r'Text\(chat\.initials[^\n]*size\.value \* 0\.3\df\)\.sp')
                self.assertRegex(text, r'with\(LocalDensity\.current\) \{ \(size \* 0\.3\df\)\.toSp\(\) \}')


if __name__ == '__main__':
    unittest.main()
