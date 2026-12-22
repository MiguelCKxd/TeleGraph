"""Stories in both native chat lists. No device, account or real stories needed."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / 'native/ios/App'


def source(name):
    return (APP / (name + '.swift')).read_text()


class ChatListStories(unittest.TestCase):
    def test_story_rings_are_independent_of_the_header_preference_and_row_tap(self):
        appearance = source('TGTheme')
        self.assertIn('headerStories = false', appearance)
        self.assertIn('headerStories = value["header_stories"]?.bool == true', appearance)
        for chat_list in ['TGModern', 'TGChatListView']:
            code = source(chat_list)
            self.assertIn('TGCompactStories(deck: storyDeck', code)
            self.assertIn('TGStoryPullProbe(motion: storyDeck.motion)', code)
            self.assertIn('chats.hasUnmutedUnread(in: folder)', code)
            before_ring = code.split('TGListStoryRing(deck: storyDeck', 1)[0].rsplit('.overlay(alignment: .leading)', 1)[1]
            self.assertIn('!archive && theme.presentation.listAvatars && !editingList && chats.selection.isEmpty', before_ring)
            self.assertNotIn('headerStories', before_ring)
        self.assertIn('TGListStories.swift', (ROOT / 'tools/configure_glass.py').read_text())
        story_list = source('TGListStories')
        ring = story_list.split('struct TGListStoryRing:', 1)[1].split('private struct TGStorySegments:', 1)[0]
        self.assertIn('deck.open(chat.id, source: source)', ring)
        self.assertNotIn('push(', ring)
        self.assertNotIn('.read(', story_list)
        self.assertIn('TGStoryViewer(store:', story_list)
        self.assertIn('theme.accentFill(theme.strong)', story_list)

    def test_compact_header_preserves_the_profiles_when_the_title_is_wide(self):
        compact = source('TGListStories').split('struct TGCompactStories:', 1)[1].split('// MARK:', 1)[0]
        self.assertIn('deck.order.prefix(3)', compact)
        self.assertIn('cluster(diameter: 24, step: 14)', compact)
        self.assertIn('.layoutPriority(2)', compact)
        self.assertNotIn('cluster(1)', compact)

    def test_story_author_destination_and_explicit_open_chat(self):
        from tg_ascii_mobile.presentation import validated
        self.assertFalse(validated({})['story_open_profile'])
        self.assertTrue(validated({'story_open_profile': True})['story_open_profile'])
        self.assertFalse(validated({'story_open_profile': 'true'})['story_open_profile'])
        view = source('TGStoriesViews')
        self.assertIn('profile ? .profile(chat) : .chat(chat)', view)
        self.assertIn('stories.currentGroup?.peer == group.peer', view)
        self.assertIn('stories.currentStory?.id == story?.id', view)
        self.assertIn('profile: false, revision: store.revision', view)
        for host in (view, source('TGListStories'), source('TGCloudPanel')):
            self.assertIn('target.valid(stories)', host)
            self.assertIn('onDismiss:', host)

    def test_the_call_history_uses_the_same_photo_shape_as_the_list(self):
        calls = source('TGCallsViews')
        self.assertIn('TGModernChatAvatar(store: store, chat: history.chat(record)', calls.split('private func modernRow', 1)[1])
        self.assertIn('TGChatAvatar(store: store, chat: history.chat(record)', calls.split('private func classicRow', 1)[1])

    def test_manual_ink_precedes_automatic_gradient_and_solid_colours(self):
        theme = source('TGTheme')
        for side in ('incoming', 'outgoing'):
            self.assertIn(f'color("{side}_text_color")', theme)
            self.assertIn(f'color("{side}_metadata_color")', theme)
        ink = theme.split('public func bubbleInk(', 1)[1].split('public init()', 1)[0]
        self.assertLess(ink.index('return manual'), ink.index('guard boxed'))
        self.assertLess(ink.index('guard boxed'), ink.index('return paint.ink'))
        for view in (source('TGChatView'), source('TGModernChatView')):
            self.assertIn('bubbleInk(out: message.out, boxed:', view)
            self.assertIn('messageMetadata(out: message.out)', view)

    def test_expanded_tray_gives_the_whole_search_row_space_in_both_lists(self):
        story_list = source('TGListStories')
        self.assertIn('static let height: CGFloat = 96', story_list)
        self.assertIn('.padding(.top, enabled && reveal ? TGStoryPull.height : 0)', story_list)
        tray = story_list.split('private struct TGExpandedStories:', 1)[1]
        # A horizontal lazy stack can otherwise keep its 16 pt collapsed
        # height and centre 94 pt buttons 39 pt above the search tray.
        self.assertIn('LazyHStack(alignment: .top', tray)
        self.assertIn('.frame(height: TGStoryPull.height - 2, alignment: .top)', tray)
        self.assertIn('.padding(.vertical, 1)', tray)
        self.assertIn('.allowsHitTesting(motion.expanded)', tray)
        self.assertIn('.accessibilityHidden(!motion.expanded)', tray)
        for chat_list in ['TGModern', 'TGChatListView']:
            self.assertIn('TGListStoryRefresh(deck: storyDeck', source(chat_list))

    def test_navigation_edge_is_short_and_does_not_consume_touches(self):
        fade = source('TGListSurface')
        modern = source('TGModern')
        self.assertIn('height = max(offset, proxy.safeAreaInsets.top)', fade)
        self.assertIn('layout.size.height + 8', modern)
        self.assertIn('continuous: folders', fade)
        self.assertIn('visible = (geometry.frame(in: .global).maxY - top)', fade)
        self.assertNotIn('proxy.size.height - first.height', fade)
        self.assertNotIn('presentation.topGradient', fade + modern + source('TGChatListView'))
        self.assertIn('inputSourceSublayerName', fade)
        self.assertIn('inputMaskImage', fade)
        self.assertIn('fallback.mask = nil', fade)
        self.assertIn('mask(TGTopEdge.tintMask', fade)
        self.assertIn('.allowsHitTesting(false)', fade.split('struct TGListFade:', 1)[1].split('struct TGListBarBounds', 1)[0])
        chat = fade.split('struct TGChatTopFade:', 1)[1].split('struct TGListFade:', 1)[0]
        self.assertNotIn('telegramBlur', chat)
        self.assertIn('TGHeaderBlur(length: 80, radius: 1)', chat)
        self.assertIn('max(80, height - 24)', chat)
        self.assertIn('max(100, bar.height + 34)', chat)
        self.assertIn('if reduced {', chat)
        self.assertIn('.frame(height: bar.height)', chat)
        self.assertIn('TGHeaderArtLayer(sample:', chat)
        self.assertIn('frame.intersects(band)', chat)
        self.assertIn('bubble.shape.path(in: frame.offsetBy(dx: 0, dy: -y))', chat)
        self.assertLess(chat.index('.blendMode(.destinationOut)'), chat.index('TGHeaderBlur(length: 80'))
        self.assertNotIn('.opacity(', chat.split('TGHeaderBlur(length: 80', 1)[1])
        view = source('TGModernChatView')
        self.assertIn('if theme.presentation.chatTopGradient { TGChatTopFade(sample: art) }', view)
        self.assertLess(view.index('.tgIncomingSurface('), view.index('TGChatTopFade(sample:'))
        self.assertEqual(view.count('.tgProtectBubble('), 2)
        for layer in (source('TGWallpaperViews'), source('TGTerminal')):
            self.assertIn('TGChatHeaderArt', layer)
            self.assertIn('tgShareChatArt', layer)
        self.assertNotIn('wallpapers.refresh', chat)
        self.assertNotIn('.task(', chat)

    def test_header_and_rebuilt_views_share_one_request_for_the_same_transport(self):
        cache = source('TGWallpaperViews')
        fetch = cache.split('static func fetch(_ url:', 1)[1].split('static func asset(', 1)[0]
        self.assertIn('if let pending = loading[url] { return await pending.value }', fetch)
        self.assertLess(fetch.index('loading[url] = task'), fetch.index('await task.value'))
        self.assertLess(fetch.index('await task.value'), fetch.index('loading[url] = nil'))
        self.assertEqual(fetch.count('URLSession.shared.data('), 1)
        self.assertIn('let key = asset(url)', fetch)
        load = cache.split('private func load() async', 1)[1].split('/// The background moved', 1)[0]
        self.assertNotIn('URLSession', load)
        self.assertIn('guard !Task.isCancelled', load.split('await TGWallpaperCache.fetch', 1)[1])

    def test_story_ring_leaves_the_existing_online_dot_unobscured(self):
        story_list = source('TGListStories')
        self.assertIn('theme.listActivity && chat.online ? TGOnlineDot.diameter(size) : 0', story_list)
        self.assertIn('direction == .rightToLeft', story_list)
        self.assertIn('options: .inverse', story_list)
        self.assertIn('let side = Self.diameter(size)', source('TGChatListView'))
        self.assertNotIn('TGOnlineDot(size:', story_list)

    @unittest.skipUnless(shutil.which('swiftc'), 'Requires Swift 6')
    def test_real_variable_blur_and_tint_curves(self):
        code = source('TGListSurface')
        start = code.index('private enum TGTopEdge')
        end = code.index('/// A live backdrop', start)
        edge = code[start:end]
        edge = edge[:edge.index('    static func tintMask')] + edge[edge.index('    static func blurHeight'):]
        swift = 'import Foundation\n' + edge + '''
for height: CGFloat in [0, 12, 49, 54, 56, 116, 164, 216, 248] {
    let length = min(54, height)
    let blur = TGTopEdge.blurHeight(height, length: length)
    precondition(blur <= height && blur >= length)
    if height >= 68 { precondition(height - blur == 14) }
    let body = TGTopEdge.profile(height: height, length: 0)
    precondition(body.allSatisfy { $0.1 == 1 })
    if length <= 0 { continue }
    let tint = TGTopEdge.profile(height: height, length: length)
    precondition(tint.first!.1 == 1 && tint.last!.1 == 0)
    precondition(abs(tint.first!.0 * height - (height - length)) < 0.0001)
    for (a, b) in zip(tint, tint.dropFirst()) {
        precondition(a.0 < b.0 && a.1 >= b.1)
    }
}
'''
        with tempfile.TemporaryDirectory() as work:
            Path(work, 'Test.swift').write_text(swift)
            subprocess.run(['swiftc', '-swift-version', '6', 'Test.swift', '-o', 'check'],
                           cwd=work, timeout=90, check=True)
            subprocess.run(['./check'], cwd=work, timeout=15, check=True)

    @unittest.skipUnless(shutil.which('swiftc'), 'Requires Swift 6')
    def test_pull_thresholds_refresh_read_state_and_account_changes(self):
        code = source('TGListStories')
        deck = code[code.index('@MainActor\nfinal class TGListStoryDeck'):].split('@available', 1)[0]
        pull = code[code.index('@MainActor\nfinal class TGStoryPull:'):].split('/// Observe', 1)[0]
        swift = '''
import Foundation
protocol ObservableObject {}
struct Namespace { typealias ID = Int }
struct Transaction { var disablesAnimations = false }
func withTransaction(_ tx: Transaction, _ work: () -> Void) { work() }
struct Animation {
    static func spring(response: Double, dampingFraction: Double) -> Animation { Animation() }
}
func withAnimation(_ animation: Animation?, _ work: () -> Void) { work() }
enum UIAccessibility { static let isReduceMotionEnabled = false }
enum TGHaptics { static func tap() {} }
final class UIScrollView {
    var contentOffset = CGPoint(x: 0, y: 200)
    let adjustedContentInset = CGRectInsetStub()
    var isTracking = false, isDragging = false
    func setContentOffset(_ pt: CGPoint, animated: Bool) { contentOffset = pt }
    struct CGRectInsetStub { let top: CGFloat = 212 }
}
struct TGStoryGroup: Equatable {
    let peer: Int64
    var unread = true, hidden = false, own = false
    var stories = [1]
}
@MainActor final class TGStories {
    var account = "A", viewing = false, uploading = false, locked = false, reduceMotion = false
    var store: TGStories { self }
    var theme: TGStories { self }
    var groups: [TGStoryGroup]? = nil
    var opened: Int? = nil
    var requests = 0
    func refresh(passive: Bool = false) async { precondition(passive); requests += 1 }
    func open(_ index: Int) { opened = index; viewing = true }
    func close() { viewing = false }
}
''' + (deck + pull).replace('@Published ', '') + '''
@main struct Run {
    @MainActor static func main() async {
        let deck = TGListStoryDeck(), a = TGStories(), b = TGStories()
        let motion = deck.motion
        a.groups = [.init(peer: 5, own: true), .init(peer: 2, unread: false),
                    .init(peer: 7, hidden: true), .init(peer: 8, stories: []),
                    .init(peer: 3), .init(peer: 3)]
        deck.bind(a)
        precondition(deck.order == [3, 2] && deck.own?.peer == 5 && deck.peers.count == 3)
        await deck.refresh()
        await deck.refresh(force: true)
        precondition(a.requests == 1)
        deck.open(7, source: 0)
        deck.open(8, source: 0)
        precondition(!a.viewing)
        a.locked = true
        deck.open(3, source: 0)
        precondition(!a.viewing)
        a.locked = false
        deck.open(3, source: 0)
        precondition(a.viewing && a.opened == 4)
        a.groups?[4].unread = false
        deck.adopt(a)
        precondition(deck.order == [2,3])
        motion.change(distance: 64)
        motion.end(cancelled: false)
        precondition(!motion.expanded && motion.refreshNonce == 0)
        motion.change(distance: 72)
        motion.change(distance: 60)
        motion.end(cancelled: false)
        precondition(!motion.expanded)
        motion.change(distance: 65)
        motion.change(distance: 62)
        motion.end(cancelled: false)
        precondition(motion.expanded && motion.progress == 1 && motion.refreshNonce == 1)
        let scroll = UIScrollView()
        motion.scroll = scroll
        motion.revealTop()
        precondition(scroll.contentOffset.y == -212)
        motion.change(distance: -65)
        motion.end(cancelled: true)
        precondition(motion.expanded)
        motion.change(distance: -65)
        motion.end(cancelled: false)
        precondition(!motion.expanded)
        motion.toggle()
        deck.bind(b)
        deck.adopt(a)
        precondition(!a.viewing && !motion.expanded && deck.order.isEmpty && deck.peers.isEmpty && deck.own == nil)
        await deck.refresh()
        precondition(b.requests == 1)
    }
}
'''
        with tempfile.TemporaryDirectory() as work:
            Path(work, 'Test.swift').write_text(swift)
            subprocess.run(['swiftc', '-swift-version', '6', '-parse-as-library', 'Test.swift', '-o', 'check'],
                           cwd=work, timeout=90, check=True)
            subprocess.run(['./check'], cwd=work, timeout=15, check=True)


class ReadOnlyMenuPreview(unittest.TestCase):
    def test_native_preview_keeps_history_and_gradient_inside_its_own_frame(self):
        app = Path(__file__).resolve().parents[1] / 'native/ios/App'
        peek = (app / 'TGChatPreview.swift').read_text()
        self.assertIn('TGChatRows(messages: messages, pending: [])', peek)
        self.assertIn('TGModernMessageView(store:', peek)
        self.assertIn('store.wallpapers.look.palette(chat.id', peek)
        self.assertIn('defaultScrollAnchor(.bottom)', peek)
        self.assertIn(r'.environment(\.tgMenuPreview, true)', peek)
        self.assertIn('screenWide && !menuPreview', (app / 'TGChatThemeViews.swift').read_text())
        self.assertIn('!Task.isCancelled, store.account == owner, !store.locked', peek)
        for action in ('.openChat(', '.markRead(', '.readHistory(', '.played(', '.seeReaction('):
            self.assertNotIn(action, peek)
