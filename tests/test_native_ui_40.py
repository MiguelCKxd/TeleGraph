"""4.0, phase 1: what the core and the app shell give the native interface. Synthetic doubles only."""
import asyncio
from pathlib import Path
import re
import sys
import tempfile
from types import SimpleNamespace as NS
from unittest import IsolatedAsyncioTestCase, TestCase
from unittest.mock import Mock, patch

from tg_ascii_mobile.core import UNLOCKED_METHODS
from tg_ascii_mobile.native_ui import MARKER, WELCOME, NativeInterface, qr_matrix

ROOT = Path(__file__).resolve().parents[1]
NATIVE = ROOT / 'native'


class Core(NativeInterface):
    def __init__(self, root, system='iOS'):
        self.root = Path(root)
        self.system = system
        self.prefs = NS(values={'theme': 'light'})

    def watch_appearance(self):
        return {'bg': '#f4f8f3', 'text': '#14532d', 'name': 'QA'}

    def appearance(self):
        return dict(self.looks)

    looks = {}


class CoreSide(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.core = Core(self.folder.name)

    async def asyncTearDown(self):
        self.folder.cleanup()

    async def test_designs_keep_a_private_marker_and_tell_the_shell(self):
        self.assertEqual(self.core.design(), 'web')
        self.assertFalse(self.core.native_interface_enabled())
        # Without the app shell (desktop, tests) only «Web» can be shown.
        listed = await self.core.api_designs()
        self.assertEqual([(item['id'], item['available']) for item in listed['designs']],
                         [('web', True), ('classic', False), ('modern', False)])
        with self.assertRaises(ValueError):
            await self.core.api_design('classic')
        changed = Mock()
        self.core.native_interface_changed = changed
        self.core.emit = Mock()
        self.assertEqual((await self.core.api_design('classic'))['current'], 'classic')
        changed.assert_called_once_with(True)
        marker = Path(self.folder.name) / MARKER
        self.assertEqual(marker.read_text('utf-8'), 'classic')
        self.assertEqual(marker.stat().st_mode & 0o077, 0)
        self.assertEqual((await self.core.api_native_look())['design'], 'classic')
        # Between two native designs the native interface follows the appearance event.
        await self.core.api_design('modern')
        changed.assert_called_once()
        self.core.emit.assert_called_once()
        self.assertEqual(self.core.emit.call_args[0][0], 'appearance')
        self.assertTrue(self.core.native_interface_enabled())
        await self.core.api_design('web')
        changed.assert_called_with(False)
        self.assertFalse(marker.exists())
        for wrong in ('yes', None, 'custom'):
            with self.assertRaises(ValueError):
                await self.core.api_design(wrong)
        # The hidden test switch of earlier builds left an empty marker: the classic design.
        marker.touch()
        self.assertEqual(self.core.design(), 'classic')

    async def test_native_size_is_independent_of_watch_limits_and_message_override(self):
        from tg_ascii.preferences import DEFAULT_FONT_SIZE, FONT_SIZE_RANGE
        self.core.watch_appearance = lambda: {'scale': 1.6}
        default = (await self.core.api_native_look())['scale']
        low, high = FONT_SIZE_RANGE
        scales = {}
        for step in range(low, high + 1):
            self.core.prefs.values['font_size'] = step
            look = await self.core.api_native_look()
            scales[step] = look['scale']
            self.assertEqual(look['presentation']['message_font_size'], 0)
            if step > low:
                self.assertGreater(scales[step], scales[step - 1])
        self.assertEqual(scales[DEFAULT_FONT_SIZE], default)
        self.assertEqual(scales[12], 1)
        self.assertLess(scales[8], .8)
        self.assertGreater(scales[40], 1.6)
        for override in (8, 24, 72, 0):
            self.core.looks = {'presentation': {'message_font_size': override}}
            look = await self.core.api_native_look()
            self.assertEqual(look['scale'], scales[high])
            self.assertEqual(look['presentation']['message_font_size'], override)

    async def test_products_without_native_designs_offer_only_what_they_draw(self):
        for system in ('macOS', 'Linux', 'watchOS', 'tvOS', 'Wear OS'):
            core = Core(self.folder.name, system)
            core.native_interface_changed = Mock()
            available = [item['id'] for item in (await core.api_designs())['designs'] if item['available']]
            self.assertEqual(available, [] if system in ('watchOS', 'tvOS', 'Wear OS') else ['web'], system)
            with self.assertRaises(ValueError):
                await core.api_design('classic')

    async def test_welcome_screen_comes_once_where_there_is_a_design_to_choose(self):
        # Without the app shell only «Web» can be shown: nothing to choose, no welcome screen.
        self.assertFalse((await self.core.api_designs())['welcome'])
        changed = Mock()
        self.core.native_interface_changed = changed
        self.core.emit = Mock()
        self.assertTrue((await self.core.api_designs())['welcome'])
        marker = Path(self.folder.name) / WELCOME
        for wrong in ('yes', None, 'custom'):
            with self.assertRaises(ValueError):
                await self.core.api_welcome(wrong)
        self.assertFalse(marker.exists())
        result = await self.core.api_welcome('modern')
        self.assertEqual((result['current'], result['welcome']), ('modern', False))
        changed.assert_called_once_with(True)
        self.assertTrue(marker.exists())
        self.assertEqual(marker.stat().st_mode & 0o077, 0)
        self.assertFalse((await self.core.api_designs())['welcome'])
        # Choosing «Web» there only closes the welcome screen.
        marker.unlink()
        await self.core.api_design('web')
        changed.reset_mock()
        self.assertEqual((await self.core.api_welcome('web'))['current'], 'web')
        changed.assert_not_called()
        self.assertTrue(marker.exists())

    async def test_look_is_the_watch_palette_with_the_theme_and_works_while_locked(self):
        look = await self.core.api_native_look()
        self.assertEqual({key: look[key] for key in ('bg', 'text', 'name', 'theme')},
                         {'bg': '#f4f8f3', 'text': '#14532d', 'name': 'QA', 'theme': 'light'})
        # The web interface's defaults: light palette lines, square corners, right swipe reads, left opens the menu.
        self.assertEqual((look['line'], look['selected'], look['danger']), ('#b2c9b7', '#d4ebd9', '#b42318'))
        self.assertEqual((look['button_radius'], look['menu_radius'], look['swipe_right'], look['swipe_left']),
                         (0, 0, 'read', 'menu'))
        self.assertEqual(look['presentation']['controls'], 'brackets')
        self.assertEqual(look['presentation']['separators'], 'dashed')
        self.assertTrue(look['list_activity'])
        self.assertIn('native_look', UNLOCKED_METHODS)
        self.assertNotIn('design', UNLOCKED_METHODS)



class Catalogue(TestCase):
    """designs.py is the one catalogue of every TeleGraph 4 product."""

    def test_builtin_designs_their_names_and_texts(self):
        from tg_ascii_mobile import designs, strings
        self.assertEqual([(item.id, item.name, item.native) for item in designs.BUILTIN],
                         [('web', 'Web', False), ('classic', 'Clásico', True), ('modern', 'Moderno', True)])
        self.assertEqual(designs.DEFAULT, 'web')
        for item in designs.BUILTIN:
            self.assertIn(item.name, strings.MOBILE)
            self.assertIn(item.note, strings.MOBILE)
        for system, offered in designs.PRODUCTS.items():
            self.assertTrue(set(offered) <= set(designs.BY_ID), system)
        # The module stays standard-library only, so other products can take it as it is.
        imports = re.findall(r'^(?:from|import) (\S+)', (ROOT / 'src/tg_ascii_mobile/designs.py').read_text(), re.M)
        self.assertEqual(imports, ['dataclasses'])


class InterfaceLook(TestCase):
    """native_look follows Personalization the same way web/app.js applySettings does."""

    def test_custom_colours_corners_presentation_and_swipes(self):
        from tg_ascii_mobile.native_ui import interface_look
        values = {'text_color': '#ffffff', 'background_color': '#000000', 'accent_color': '#ff0000',
                  'button_radius': 12, 'menu_radius': 'x', 'mobile_features': {'chat_list_activity': False}}
        appearance = {'swipe_right': 'archive', 'swipe_left': 'bogus', 'effects': {'text_uppercase': True},
                      'presentation': {'controls': 'icons', 'separators': 'none', 'row_height': 999}, 'background': 'b.jpg', 'dim': 40}
        look = interface_look(values, appearance, 'dark')
        self.assertEqual(look['line'], '#4d4d4d')        # 30 % of the text over the background
        self.assertEqual(look['selected'], '#590000')    # 35 % of the accent
        self.assertEqual((look['button_radius'], look['menu_radius']), (12, 0))
        self.assertEqual((look['swipe_right'], look['swipe_left']), ('archive', 'menu'))
        self.assertEqual((look['presentation']['controls'], look['presentation']['separators']), ('icons', 'none'))
        self.assertEqual(look['presentation']['row_height'], 0)
        self.assertTrue(look['uppercase'])
        self.assertEqual(look['effects'], {'text_uppercase': True})
        self.assertFalse(look['list_activity'])
        # 4.1: the bottom tabs follow Appearance's «Navegación» (the menu here).
        self.assertEqual(look['native'], {'material': 'solid', 'haptics': True, 'motion': 'normal', 'floating_button': True, 'close_picker': True, 'folder_tags': False, 'transparent': False, 'tab_bar': False})
        self.assertEqual((look['background'], look['dim']), ('b.jpg', 40))


    def test_native_options_keep_valid_choices_only(self):
        from tg_ascii_mobile.native_ui import native_options
        self.assertEqual(native_options({'material': 'translucent', 'haptics': False, 'motion': 'fast', 'floating_button': 0}),
                         {'material': 'translucent', 'haptics': False, 'motion': 'fast', 'floating_button': True, 'close_picker': True, 'folder_tags': False, 'transparent': False})
        self.assertEqual(native_options({'material': 'glass', 'haptics': 'no', 'motion': None}),
                         {'material': 'solid', 'haptics': True, 'motion': 'normal', 'floating_button': True, 'close_picker': True, 'folder_tags': False, 'transparent': False})
        self.assertEqual(native_options(None)['motion'], 'normal')


class QRMatrix(TestCase):
    def test_square_with_quiet_zone(self):
        matrix = qr_matrix('tg://login?token=' + 'a' * 43)
        self.assertGreaterEqual(len(matrix), 25)
        self.assertTrue(all(len(row) == len(matrix) for row in matrix))
        self.assertFalse(any(matrix[0]) or any(row[0] for row in matrix))  # border of two light modules
        self.assertTrue(matrix[2][2])  # the finder pattern starts right after it

    def test_qr_event_carries_the_matrix(self):
        source = (ROOT / 'src' / 'tg_ascii_mobile' / 'core.py').read_text('utf-8')
        self.assertIn("self.emit('qr', {'url': url, 'svg': qr_svg(url), 'matrix': qr_matrix(url)})", source)


class StockContrast(IsolatedAsyncioTestCase):
    async def test_stock_text_contrast_on_native_surfaces(self):
        from tg_ascii_mobile.core import Core as ShippingCore

        class StockCore(Core):
            watch_appearance = ShippingCore.watch_appearance
            looks = {'effects': {}, 'brand_logo': {}, 'font': '', 'icon': ''}

        def luminance(rgb):
            values = [int(rgb[i:i + 2], 16) / 255 for i in (1, 3, 5)]
            linear = [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in values]
            return sum(c * w for c, w in zip(linear, (.2126, .7152, .0722)))

        with tempfile.TemporaryDirectory() as root:
            core = StockCore(root)
            for design in ('classic', 'modern'):
                (core.root / MARKER).write_text(design)
                for theme in ('light', 'dark'):
                    core.prefs.values['theme'] = theme
                    look = await core.api_native_look()
                    self.assertEqual(look['design'], design)
                    for fg in ('text', 'strong', 'muted', 'danger'):
                        for bg in ('bg', 'panel', 'selected'):
                            high, low = sorted((luminance(look[fg]), luminance(look[bg])), reverse=True)
                            self.assertGreaterEqual((high + .05) / (low + .05), 4.5, (design, theme, fg, bg))


class NativeAccessibility(TestCase):
    """Check icon-only native controls without confusing a neighbouring button's label for their own."""

    @staticmethod
    def group(source, start):
        """End of a balanced argument list or trailing closure, ignoring quoted delimiters."""
        pairs = {'(': ')', '{': '}', '[': ']'}
        stack = [pairs[source[start]]]
        tokens = re.compile(r'"(?:\\.|[^"\\])*"|//[^\n]*|/\*.*?\*/|[(){}\[\]]', re.S)
        for token in tokens.finditer(source, start + 1):
            value = token[0]
            if value in pairs:
                stack.append(pairs[value])
            elif value == stack[-1]:
                stack.pop()
                if not stack:
                    return token.end()
        raise AssertionError('Unclosed native control near ' + source[start:start + 80])

    def test_icon_only_buttons_have_accessible_names(self):
        issues = []
        for ios in (True, False):
            folder = NATIVE / ('ios' if ios else 'android') / 'App'
            pattern = r'\bButton\s*(?=[({])' if ios else r'\bIconButton\s*(?=\()'
            for path in folder.glob('*.swift' if ios else '*.kt'):
                source = path.read_text()
                for match in re.finditer(pattern, source):
                    first = match.end()
                    end = self.group(source, first)
                    args = source[first:end]
                    label = re.match(r'\s*(?:label:\s*)?\{', source[end:])
                    if not label:
                        continue
                    start = end + label.end() - 1
                    end = self.group(source, start)
                    face = source[start + 1:end - 1].strip()
                    if ios:
                        if not face.startswith('Image(systemName:'):
                            continue
                        # Include only modifiers attached to this button, e.g. .disabled(...).accessibilityLabel(...).
                        tail = end
                        while modifier := re.match(r'\s*\.\w+\s*(?=[({])', source[tail:]):
                            tail = self.group(source, tail + modifier.end())
                        named = 'accessibilityLabel(' in face + source[end:tail]
                    else:
                        if not face.startswith('Icon('):
                            continue
                        named = not re.search(r',\s*(?:contentDescription\s*=\s*)?null\b', face) or 'contentDescription =' in args
                    if not named:
                        issues.append(f'{path.name}:{source.count(chr(10), 0, first) + 1}')
        self.assertEqual(issues, [])

    def test_symbol_buttons_have_a_label_in_all_presentations(self):
        for folder, suffix in (('ios', 'swift'), ('android', 'kt')):
            for path in (NATIVE / folder / 'App').glob('*.' + suffix):
                source = path.read_text()
                for match in re.finditer(r'\bTGButton\s*\(\s*"([^\w\s"]+)"\s*[,)]', source):
                    start = source.index('(', match.start())
                    args = source[start:self.group(source, start)]
                    self.assertRegex(args, r'\blabel\s*[:=]', (path.name, match[1]))

    def test_chat_actions_and_reflow_in_both_designs(self):
        for name in ('TGChatListView.swift', 'TGModern.swift', 'TGChatList.kt', 'TGModernChatList.kt'):
            ios = name.endswith('.swift')
            source = (NATIVE / ('ios' if ios else 'android') / 'App' / name).read_text()
            for label in ('Move pin up', 'Move pin down', 'Marcar como leido', 'Desarchivar', 'Activar sonido'):
                self.assertIn(label, source)
            if ios:
                self.assertIn('accessibilityAdjustableAction', source)
            else:
                self.assertIn('TGMovableComposeButton(label, moveLabel, visible, action,', source)
                common = (NATIVE / 'android/App/TGChatList.kt').read_text().split('internal fun TGMovableComposeButton(', 1)[1]
                self.assertIn('CustomAccessibilityAction(moveLabel)', common)
            self.assertIn('typeSize.isAccessibilitySize' if ios else 'fontScale', source)

class NativeLargeText(TestCase):
    """Phase 4b, checked on the devices with the largest text, reduced motion and the screen readers' trees."""

    def source(self, folder, name):
        return (NATIVE / folder / 'App' / name).read_text()

    def test_em_sizes_follow_a_limited_text_size(self):
        theme = self.source('ios', 'TGTheme.swift')
        self.assertIn('public var textFactor: CGFloat?', theme)
        self.assertIn('theme.textFactor = TGTheme.textFactors[dynamicTypeSize]', theme)
        self.assertIn('public var em: CGFloat { scaled(17 * scale) }', theme)

    def test_bars_stop_at_the_largest_standard_size(self):
        bars = self.source('ios', 'TGTerminal.swift')
        self.assertIn('TGBarRow(chat: chat, content: content).dynamicTypeSize(...DynamicTypeSize.xxxLarge)', bars)
        self.assertIn('TGStandardSizeContent(content: content).dynamicTypeSize(...DynamicTypeSize.xxxLarge)', bars)
        # A symbol held shows the large content viewer, with its name.
        self.assertIn('.modifier(TGLargeSymbol(symbol: symbol, label: label ?? text))', bars)
        self.assertIn('accessibilityShowsLargeContentViewer', bars)
        # The pinned messages' bars, in both designs.
        for name in ('TGChatView.swift', 'TGModernChatView.swift'):
            source = self.source('ios', name)
            bar = source[source.index('private func pinnedBar'):]
            bar = bar[:bar.index('\n    }\n')]
            self.assertIn('accessibilityShowsLargeContentViewer', bar, name)
            self.assertRegex(bar, r'TGStandardSize|dynamicTypeSize\(\.\.\.DynamicTypeSize\.xxxLarge\)', name)

    def test_rows_and_composer_make_room_for_large_text(self):
        composer = self.source('ios', 'TGChatView.swift')
        composer = composer[composer.index('struct TGChatComposer'):]
        self.assertRegex(composer, r'if typeSize\.isAccessibilitySize \{\s*VStack')
        self.assertIn('.dynamicTypeSize(...DynamicTypeSize.accessibility1)', composer)
        # The time goes under the name instead of breaking it in the middle of its words.
        for name in ('TGChatListView.swift', 'TGModern.swift'):
            source = self.source('ios', name)
            self.assertIn('if !typeSize.isAccessibilitySize { metadata', source, name)
            self.assertRegex(source, r'if typeSize\.isAccessibilitySize \{\s*HStack\(spacing: [^\n]*?\) \{ metadata', name)
        prompt = self.source('android', 'TGModernChatView.kt')
        self.assertRegex(prompt, r'if \(field\.text\.isEmpty\(\)\) Text\(prompt, [^\n]*\s*textAlign = theme\.presentation\.composerAlign\.text, maxLines = 1,\s*overflow = TextOverflow\.Ellipsis\)')

    def test_the_conversation_reaches_its_end_with_large_text(self):
        # Both designs' conversation list: its scroll view behind a boundary SwiftUI does not see through (with
        # the accessibility sizes a chat with tall media opened past its last row and drew nothing).
        source = self.source('ios', 'TGChatView.swift')
        self.assertIn('private struct TGScrollBoundary: ViewModifier {\n'
                      '    func body(content: Content) -> some View { AnyView(content) }', source)
        # 5.1: the anchor is its own modifier (iOS 18 holds the bottom for a reader there or at the top, and the
        # top message in place for one reading history).
        # 5.1: and on iOS 17 an anchor of its own (the bottom while there or gliding, else the top message).
        self.assertIn('.modifier(TGBottomAnchor(follow: sizeAnchor, legacy: legacyAnchor))', source)
        self.assertIn('content.defaultScrollAnchor(legacy)', source)
        self.assertLess(source.index('.modifier(TGBottomAnchor(follow: sizeAnchor, legacy: legacyAnchor))'),
                        source.index('.modifier(TGScrollBoundary())'))
        self.assertIn('.defaultScrollAnchor(follow, for: .sizeChanges)', source)
        self.assertEqual(source.count('TGScrollBoundary()'), 1)

    def test_drags_on_a_message_still_scroll_and_go_back(self):
        # From iOS 18 the swipe to answer is a UIKit pan that begins only sideways towards the message's start: a
        # SwiftUI drag there kept the drags that began on a message from the scroll view and the back swipe.
        source = self.source('ios', 'TGChatView.swift')
        self.assertIn('private struct TGReplyPan: UIGestureRecognizerRepresentable {', source)
        self.assertIn('return abs(speed.x) > abs(speed.y) * 1.2 && speed.x * direction > 0', source)
        self.assertIn('.gesture(TGReplyPan(enabled: enabled, direction: direction, changed: follow, ended: finish))', source)
        self.assertEqual(source.count('.simultaneousGesture(DragGesture('), 1)
        # 5.1: off while choosing messages (the row keeps its structure; flags turn its gestures off), and where
        # nothing can be written.
        self.assertIn('let replies = !message.service && !selecting && conversation.canReply', source)
        self.assertIn('.tgSwipeToReply(replies, rtl: store.rtl) { conversation.reply(message.id) }', source)
        self.assertIn('.tgSwipeToReply(!message.service && !selecting && conversation.canReply, rtl: store.rtl) { conversation.reply(message.id) }',
                      self.source('ios', 'TGModernChatView.swift'))

    def test_classic_goes_back_with_a_swipe_from_anywhere(self):
        # From iOS 26 the system's swipe from anywhere goes back, but not with its bar hidden, as in Clásico: a delegate
        # stands in for the system's, asks it first and leaves it the rest.
        source = self.source('ios', 'TGTerminal.swift')
        self.assertIn('if #available(iOS 26.0, *), let swipe = interactiveContentPopGestureRecognizer {\n'
                      '            TGContentSwipe.stand(in: swipe, for: self)', source)
        self.assertIn('{ navigation?.isNavigationBarHidden == false ? system : nil }', source)
        self.assertIn('if let systems { return systems.gestureRecognizerShouldBegin?(swipe) ?? true }', source)
        self.assertIn('return !Self.scrolls(view.hitTest(pan.location(in: view), with: nil), back: back)', source)
        # Only the delegate's public questions: the system's own hidden one refused every touch with the bar hidden.
        self.assertIn('systems?.gestureRecognizer?(swipe, shouldReceive: touch) ?? true', source)
        self.assertNotIn('forwardingTarget', source)

    def test_screen_readers_say_hidden_words_and_ticks_plainly(self):
        # VoiceOver read a hidden spoiler shade by shade and the Classic ticks as marks.
        rich = self.source('ios', 'TGRichText.swift')
        self.assertIn('if !revealed, block.runs.contains(where: \\.spoiler) {', rich)
        self.assertIn('.accessibilityAction(named: store.t("Spoiler")) { reveal(theme.spring) }', rich)
        self.assertIn('run.spoiler ? "[\\(store.t("Spoiler"))]"', rich)
        chat = self.source('ios', 'TGChatView.swift')
        # 5.1: the ticks sit apart from the time, in a slot of their own, and stay unsaid.
        # 5.1: said as words («5 views, edited, 10:42»), not as the marks drawn («👁 5»).
        self.assertIn('Text(said.joined(separator: " ")).accessibilityLabel(spoken.joined(separator: ", "))', chat)
        self.assertIn('TGClassicTicks(mark: message.read ? "✓✓" : "✓").accessibilityHidden(true)', chat)
        self.assertIn('.accessibilityHidden(said.isEmpty)', chat)
        # The chat lists: «Pendiente de envío» and «No enviado» instead of marks, the rest unsaid (it said «Fijar»
        # and «Silenciar» for a pinned and a muted chat), and the connection without its dot.
        classic = self.source('ios', 'TGChatListView.swift')
        self.assertIn('.accessibilityLabel(store.t(chat.status == "failed" ? "No enviado" : "Pendiente de envio"))\n'
                      '                .accessibilityHidden(chat.status == "sent" || chat.status == "read")', classic)
        self.assertNotIn('store.t("Fijar") : nil', classic)
        modern = self.source('ios', 'TGModern.swift')
        self.assertIn('.accessibilityLabel(store.t("Pendiente de envio"))', modern)
        self.assertIn('.accessibilityLabel(store.t("No enviado"))', modern)
        self.assertIn('.accessibilityLabel(store.t(chat.kind == "group" ? "Group" : "Channel"))', modern)
        self.assertIn('.accessibilityLabel(store.t(online ? "En linea" : "Conectando..."))',
                      self.source('ios', 'TGTerminal.swift'))
        # Android drew the hidden words transparent, so TalkBack read them aloud; the same changes there.
        rich = self.source('android', 'TGRichTextViews.kt')
        self.assertIn('val said = if (revealed || block.runs.none { it.spoiler }) Modifier else {', rich)
        self.assertIn('customActions = listOf(CustomAccessibilityAction(context.spoiler) { revealed = true; true })', rich)
        self.assertEqual(rich.count('TGEffectText(theme, words, style, said'), 2)
        self.assertIn('.clearAndSetSemantics { if (said.isNotEmpty()) text = AnnotatedString(said.joinToString(" ")) })',
                      self.source('android', 'TGChatView.kt'))
        classic = self.source('android', 'TGChatList.kt')
        self.assertIn('text = AnnotatedString(store.t(if (chat.status == "failed") "No enviado" else "Pendiente de envio"))', classic)
        self.assertNotIn('store.t("Fijar").takeIf { chat.pinned }', classic)
        modern = self.source('android', 'TGModernChatList.kt')
        self.assertIn('store.t(if (chat.kind == "group") "Group" else "Channel"), tint = theme.muted,', modern)
        self.assertIn('"failed" -> store.t("No enviado")', modern)
        self.assertIn('modifier = Modifier.clearAndSetSemantics { text = AnnotatedString(label) })',
                      self.source('android', 'TGTerminal.kt'))

    def test_covered_screens_are_out_of_talkbacks_reach(self):
        shared = self.source('android', 'TGChatList.kt')
        self.assertIn('internal fun Modifier.tgCovered(covered: Boolean): Modifier = if (covered) clearAndSetSemantics {} else this', shared)
        motion = self.source('android', 'TGLayerMotion.kt')
        self.assertIn('val covered by derivedStateOf { gone == 0f }', motion)
        self.assertIn('.tgCovered(top?.covered == true)) { base() }', motion)
        for name in ('TGChatList.kt', 'TGModernChatList.kt'):
            source = self.source('android', name)
            self.assertIn('TGPaneBase(paneTop,', source, name)
            self.assertIn('covered = paneTop?.covered == true && layer !== paneTop', source, name)
            self.assertIn('.tgCovered(covered)', source, name)


class NativeTexts(TestCase):
    """Every text of the native screens comes from the catalogues the web interface already loads;
    SwiftUI and Compose ask for the same list."""

    def keys(self):
        source = (NATIVE / 'ios' / 'App' / 'TGStore.swift').read_text('utf-8')
        block = re.search(r'static let keys = \[(.*?)\n    \]', source, re.S)[1]
        return re.findall(r'"((?:[^"\\]|\\.)*)"', block)

    def kotlin_keys(self):
        source = (NATIVE / 'android' / 'App' / 'TGStore.kt').read_text('utf-8')
        block = re.search(r'val KEYS = listOf\((.*?)\n        \)', source, re.S)[1]
        return re.findall(r'"((?:[^"\\]|\\.)*)"', block)

    def test_every_used_text_is_declared(self):
        for folder, pattern, keys in ((NATIVE / 'ios' / 'App', '*.swift', self.keys()),
                                      (NATIVE / 'android' / 'App', '*.kt', self.kotlin_keys())):
            used = set()
            for path in folder.glob(pattern):
                used |= set(re.findall(r'\.t\("((?:[^"\\]|\\.)*)"\)', path.read_text('utf-8')))
            self.assertTrue(used)
            self.assertEqual(sorted(used - set(keys)), [], folder)

    def test_both_interfaces_ask_for_the_same_texts(self):
        self.assertEqual(self.kotlin_keys(), self.keys())

    def test_profile_list_labels_have_the_same_order_in_all_three_catalogues(self):
        from tg_ascii_mobile.strings import NATIVE_PROFILE_LIST_KEYS, web_keys
        block = list(NATIVE_PROFILE_LIST_KEYS)
        for catalogue in (self.keys(), self.kotlin_keys(), web_keys()):
            self.assertEqual([key for key in catalogue if key in block], block)

    def test_window_and_compose_ai_keys_in_the_three_catalogues(self):
        from tg_ascii_mobile.strings import (NATIVE_ACCESSIBILITY_KEYS, NATIVE_COMPOSE_AI_KEYS, NATIVE_LIST_KEYS,
                                             NATIVE_WINDOW_KEYS, web_keys)
        block = list(NATIVE_COMPOSE_AI_KEYS)
        tail = [*NATIVE_ACCESSIBILITY_KEYS, *NATIVE_LIST_KEYS]
        for catalogue in (self.keys(), self.kotlin_keys(), web_keys()):
            self.assertEqual([k for k in catalogue if k in NATIVE_WINDOW_KEYS], list(NATIVE_WINDOW_KEYS))
            self.assertEqual(list(catalogue[-len(tail):]), tail)
            self.assertEqual([key for key in catalogue if key in block], block)

    def test_every_web_key_has_its_own_text_in_every_supported_language(self):
        from tg_ascii import i18n
        from tg_ascii.translations import CATALOGUES
        from tg_ascii_mobile import strings

        # Exact English spellings also used in these languages: cognates (e.g. French
        # "message"), units and established UI loanwords. A match in a different locale fails.
        identical = {
            'es': 'Alias|Audio|Bot|Chat|Chats|Color|Error|Mono|Normal|Spoiler|Stickers|Web|%d chats|1 chat',
            'pl': 'Administrator|Album|Alias|Audio|Bot|Link|Menu|Offline|Online|Quiz|Spoiler|Status|Web|Emoji',
            'ca': 'Article|Articles|Bot|Color|Error|Format|Modern|Normal|Participants|Text|Web|Colors',
            'it': 'Account|Album|Alias|Audio|Bot|Cache|Chat|File|Menu|Privacy|Quiz|SD · Standard|Spoiler|Video|Volume (%)|Web|1 chat|Emoji',
            'pt': 'Bot|Cache|Menu|Normal|Offline|Online|Spoiler|Stickers|Volume (%)|Web',
            'el': 'Bot|Emoji', 'gl': 'Bot|Chat|Normal|Spoiler|Volume (%)|Web',
            'oc-aran': 'Album|Article|Articles|Automatic|Bot|Chat|Chats|Classic|Color|Error|Format|Participants|Version|Web|%d chats|1 chat|Colors',
            'an': 'Album|Alias|Audio|Bot|Chat|Chats|Color|Error|Normal|Video|Videos|Web|%d chats|1 chat|Colors',
            'fr': ('1 minute|5 minutes|Actions|Album|Alias|Article|Articles|Audience|Audio|Bio|Bot|Cache|Contact|'
                   'Contacts|Date|Description|Exceptions|Format|Image|Menu|Message|Messages|Monochrome|Navigation|'
                   'Notifications|Opaque|Orange|Participants|Pause|Photo|Photos|Question|Quiz|Rotation|SD · Standard|'
                   'Sections|Spoiler|Stickers|Type|Version|Vibration|Volume (%)|Web|Emoji'),
            'nl': ('1 week|Account|Accounts|Album|Alias|Audio|Bio|Bot|Cache|Camera|Chat|Chats|Code: {code}.|Compact|'
                   'Contact|Downloads|Link|Links|Menu|Modern|Monospace|Offline|Online|Privacy|Quiz|Recent|Spoiler|'
                   'Status|Stickers|Type|Video|Web|%d chats|1 chat|Emoji'),
            'fi': 'Alias|Video|Emoji', 'ro': 'Administrator|Album|Alias|Audio|Bio|Bot|Cache|Contact|Format|Link|Modern|Offline|Online|Recent|Spoiler|Text|Video|Web|1 chat|Emoji',
            'sv': ('Album|Alias|Bio|Bot|Cache|Format|Information|Modern|Normal|Online|Orange|Rotation|SD · Standard|'
                   'Spoiler|Status|System|Text|Version|Vibration|Video|Emoji'),
            'nb': 'Administrator|Album|Alias|Bio|Bot|Chat|Format|Normal|Pause|SD · Standard|Send|Send >|Spoiler|Status|System|Type|Video|1 chat|Emoji',
            'fil': 'Album|Audio|Bot|Cache|Chat|Link|Menu|Normal|Spoiler|Video|Web|1 chat|QR code|Emoji',
            'vi': 'Album|Menu|Video|Web',
            'af': 'Album|Alias|Bot|Open|Spoiler|Status|Stop|Stories|Video|Web|{count} stories|Emoji',
            'az': 'Audio|Bot|Format|Normal|Status|Video',
            'bs': 'Administrator|Album|Audio|Bot|Format|Offline|Online|Spoiler|Status|Video|Web',
            'cs': 'Album|Alias|Audio|Bot|Chat|Offline|Online|Spoiler|Text|Video|Web|1 chat',
            'cy': 'Bot|Camera|Logos|Modern|Spoiler',
            'da': ('Administrator|Album|Alias|Bot|Cache|Chat|Chats|Design|Downloads|Format|Information|Link|Links|Menu|'
                   'Navigation|Normal|Offline|Online|Orange|Pause|Pink|Quiz|Rotation|SD · Standard|Send|Send >|Spoiler|Status|Stop|System|Type|Version|Vibration|Video|Web|%d chats|1 chat|Emoji'),
            'et': 'Album|Bot|Link|Number|Spoiler|Video',
            'ga': 'Bot|Spoiler|Stop',
            'hr': 'Administrator|Album|Audio|Bot|Format|Spoiler|Status|Video|Web',
            'hu': 'Album|Alias|Bot|Link|Modern|Offline|Online|Spoiler|Web|Emoji',
            'id': 'Album|Alias|Audio|Bot|Cache|Format|Menu|Modern|Normal|Spoiler|Status|Video|Volume (%)|Web|Emoji',
            'is': 'Sent.|Spoiler',
            'lv': 'Audio|Video',
            'ms': 'Album|Alias|Audio|Bot|Cache|Format|Menu|Normal|Spoiler|Status|Video|Web|Emoji',
            'mt': 'Album|Bot|Chat|Chats|Format|Logos|Menu|Spoiler|Status|Web',
            'nn': 'Administrator|Album|Alias|Bot|Format|Normal|Pause|Send|Send >|Spoiler|Status|System|Type|Video',
            'sk': 'Album|Alias|Audio|Bot|Menu|Offline|Online|Spoiler|Stop|Text|Video|Web',
            'sl': 'Album|Bot|Spoiler|Video',
            'sq': 'Audio|Bot|Spoiler|Video|Web|Emoji',
            'sw': 'Video|Emoji',
            'tr': 'Bot|Modern|Normal|Spoiler|Video|Web|Emoji',
            'uz': 'Administrator|Bot|Video',
        }
        # Exact cognates and established camera/editor terms in the new native tools.
        for term, locales in {
            'Original': 'es ca pt fr da nn',
            'Radial': 'es ca pt gl an fr da id nn',
            # Chat-folder categories already translated in the native catalogues.
            'Bots': 'es ca pt gl oc-aran an fr nl af da mt nn',
            'Non-contacts': 'fr',
            'Flash': 'es it pt gl fr mt',
            'Neon': 'pl it pt oc-aran nl fi da ga hr hu id is ms mt nn',
            'Marker': 'pl ro az bs cs et mt sq sw tr uz',
            'Emoji': 'pl it el fr nl fi ro sv nb fil af da hu id ms sq sw tr',
            'Tint': 'ca oc-aran nl',
            'Contrast': 'ca oc-aran nl ro fil',
            'Linear': 'pt id ms',
            'Vignette': 'fr',
            'Grain': 'fr',
            'Saturation': 'fr fil',
            'Font': 'et hr',
            'Prompt': 'es',
            'Emojify': 'es',
            'Style': 'fr',
            'Neutral': 'sq ms sv fil cbk da',
        }.items():
            for language in locales.split():
                identical[language] = identical.get(language, '') + '|' + term
        identical['ro-MD'] = identical['ro']
        identical['ca-valencia'] = identical['ca']
        identical['es-x-chileno'] = identical['es-x-andaluz'] = identical['es']
        identical['es-419'] = identical['es'] + '|Video|Videos'
        brands = {'Telegram Premium', 'Telegram AI'}
        self.addCleanup(i18n.set_language, i18n.get_language())
        strings.install()
        self.assertEqual(len(i18n.LANGUAGES), 80)
        for language in i18n.LANGUAGES:
            i18n.set_language(language)
            allowed = set(identical.get(language, '').split('|')) | brands
            for key in strings.web_keys():
                canonical = i18n.TRANSLATIONS.get(key, key)
                text = i18n.tr(key)
                self.assertTrue(text.strip(), (language, key))
                if language == 'en':
                    continue
                if canonical not in brands:
                    # Spain and Latin America also use the Spanish source in the reverse catalogue.
                    local = CATALOGUES['es' if language == 'es-419' else language].get(canonical)
                    if language in ('es', 'es-419') and not local:
                        local = i18n._SPANISH_FALLBACK.get(canonical)
                    self.assertTrue(local, (language, key, 'missing catalogue entry'))
                if canonical not in allowed:
                    self.assertNotEqual(text, i18n.brand(canonical), (language, key))

    def test_declared_texts_are_catalogue_keys(self):
        from tg_ascii_mobile.strings import web_keys
        self.assertEqual(sorted(set(self.keys()) - set(web_keys())), [])


class Shell(TestCase):
    """app.py with stand-ins for TGNativeRoot: the Swift class (rubicon) and the Kotlin object (Chaquopy)."""

    def shell(self, system='iOS', supported=True, attached=True):
        from tg_ascii_mobile.app import TgAsciiMobile
        calls = []

        class Apple:
            def __init__(self):
                self.supported = supported
                self.attached = False

            def attachToWindow_port_token_(self, window, port, token):
                calls.append(('attach', window, port, token))
                self.attached = attached
                return attached

            def detachFromWindow_(self, window):
                calls.append(('detach', window))
                self.attached = False

            def setPort_token_(self, port, token):
                calls.append(('port', port, token))

        class Android:
            shown = False

            def isSupported(self, activity):
                return supported

            def isAttached(self):
                return self.shown

            def attach(self, activity, port, token):
                calls.append(('attach', activity, port, token))
                self.shown = attached
                return attached

            def detach(self, activity):
                calls.append(('detach', activity))
                self.shown = False

            def setPort(self, port, token):
                calls.append(('port', port, token))

        apple, android = Apple(), Android()
        modules = {'rubicon.objc': NS(ObjCClass=lambda name: apple if name == 'TGNativeRoot' else None),
                   'java': NS(jclass=lambda name: android if name == 'org.tgas.nativeui.TGNativeRoot' else None)}
        # Toga's main_window is a property that wants a real window: a plain attribute here.
        shell = type('ShellApp', (TgAsciiMobile,), {'main_window': None})
        app = shell.__new__(shell)
        app._system, app._port, app._page_query = system, 4321, '?t=x'
        app.core = NS(token='tok')
        app.main_window = NS(_impl=NS(native='window'))
        app._impl = NS(native='activity')
        app.webview = NS(url=None)
        return app, calls, modules

    def test_attach_and_back_to_the_page(self):
        for system, host in (('iOS', 'window'), ('Android', 'activity')):
            app, calls, modules = self.shell(system)
            with patch.dict(sys.modules, modules):
                self.assertTrue(app.attach_native_interface())
                self.assertTrue(app.native_interface_attached())
                app.native_root().set_port(5555, 'tok')
                app.switch_interface(False)
                self.assertFalse(app.native_interface_attached())
            self.assertEqual(calls, [('attach', host, 4321, 'tok'), ('port', 5555, 'tok'), ('detach', host)], system)
            self.assertEqual(app.webview.url, 'http://127.0.0.1:4321/?t=x')

    def test_page_stays_where_the_native_interface_cannot_show(self):
        for system, supported in (('Android', False), ('iOS', False), ('macOS', True)):
            app, calls, modules = self.shell(system, supported)
            with patch.dict(sys.modules, modules):
                self.assertFalse(app.attach_native_interface())
            self.assertEqual(calls, [])

    def test_failed_attach_loads_the_page(self):
        for system in ('iOS', 'Android'):
            app, calls, modules = self.shell(system, attached=False)
            with patch.dict(sys.modules, modules):
                app.switch_interface(True)
            self.assertEqual(app.webview.url, 'http://127.0.0.1:4321/?t=x')


class AndroidBuild(TestCase):
    """tools/android/native_interface.py: Compose in briefcase's Gradle project of the phone app."""

    def tool(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        try:
            from android import native_interface
        finally:
            sys.path.remove(str(ROOT / 'tools'))
        return native_interface

    ROOT_GRADLE = """buildscript {
    dependencies {
        classpath 'com.google.gms:google-services:4.5.0'
        classpath 'com.android.tools.build:gradle:9.3.1'
        classpath 'com.chaquo.python:gradle:17.2.0'
    }
}
"""
    APP_GRADLE = """apply plugin: 'com.android.application'
apply plugin: 'com.chaquo.python'

android {
    compileSdkVersion 36
    compileOptions {
      sourceCompatibility JavaVersion.VERSION_1_8
      targetCompatibility JavaVersion.VERSION_1_8
    }
}

dependencies {
    implementation "androidx.appcompat:appcompat:1.7.1"
}
"""

    def test_gradle_changes_are_applied_once(self):
        tool = self.tool()
        root = tool.root_gradle(self.ROOT_GRADLE)
        self.assertEqual(tool.root_gradle(root), root)
        self.assertIn("gradle:9.3.1'\n        " + tool.COMPOSE_PLUGIN + "\n", root)
        app = tool.app_gradle(self.APP_GRADLE)
        self.assertEqual(tool.app_gradle(app), app)
        self.assertTrue(app.startswith("apply plugin: 'com.android.application'\n" + tool.APPLY_PLUGIN + '\n'))
        self.assertIn('buildFeatures {\n        compose true', app)
        self.assertNotIn('VERSION_1_8', app)
        self.assertEqual(app.count('JavaVersion.VERSION_17'), 2)
        self.assertTrue(app.endswith(tool.APPLY_DEPENDENCIES + '\n'))

    def test_preview_and_app_use_the_same_compose_compiler(self):
        tool = self.tool()
        preview = (NATIVE / 'android' / 'Preview' / 'build.gradle').read_text('utf-8')
        self.assertIn(tool.COMPOSE_PLUGIN, preview)
        self.assertIn("apply from: 'compose-dependencies.gradle'", preview)

    def test_every_interface_file_reaches_the_app_and_the_preview_stays_out(self):
        tool = self.tool()
        names = [path.name for path in tool.sources()]
        self.assertEqual(sorted(names[2:]), sorted(path.name for path in (NATIVE / 'android' / 'App').glob('*.kt')))
        self.assertNotIn('TGPreviewActivity.kt', names)
        with tempfile.TemporaryDirectory() as folder:
            app = Path(folder)
            stale = app / tool.PACKAGE / 'Old.kt'
            stale.parent.mkdir(parents=True)
            stale.write_text('')
            tool.install(app)
            self.assertEqual(sorted(path.name for path in (app / tool.PACKAGE).iterdir()), sorted(names))
            self.assertTrue((app / 'compose-dependencies.gradle').is_file())


class XcodeSources(TestCase):
    def test_every_native_swift_file_reaches_the_project(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location('configure_glass_40', ROOT / 'tools' / 'configure_glass.py')
        tool = importlib.util.module_from_spec(spec)
        sys.path.insert(0, str(ROOT / 'tools'))
        try:
            spec.loader.exec_module(tool)
        finally:
            sys.path.remove(str(ROOT / 'tools'))
        self.assertEqual(sorted(tool.NATIVE_APP), sorted(path.name for path in (NATIVE / 'ios' / 'App').glob('*.swift')))


class SwiftInterface(TestCase):
    def test_native_interface_typechecks_for_ios_17(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        try:
            import native_clients
        finally:
            sys.path.remove(str(ROOT / 'tools'))
        if not native_clients.swift_available():
            self.skipTest('swiftc not available')
        native_clients.typecheck_swift_ios()

    def test_archive_builds_for_the_minimum_ios(self):
        # 4.0 (5b): the App Store archive targets iOS 15, so every iOS 17 type must carry @available.
        sys.path.insert(0, str(ROOT / 'tools'))
        try:
            import native_clients
        finally:
            sys.path.remove(str(ROOT / 'tools'))
        if not native_clients.swift_available():
            self.skipTest('swiftc not available')
        native_clients.typecheck_swift_ios_release()


if __name__ == '__main__':
    import unittest
    unittest.main()
