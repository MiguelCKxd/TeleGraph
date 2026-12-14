"""4.3, points 16 and 17: the contact card grows from the chat header's photo, takes no touches once it starts to
go, and its emoji status opens the pack it comes from."""
from pathlib import Path
from unittest import TestCase

ROOT = Path(__file__).resolve().parents[1]


def read(path):
    return (ROOT / path).read_text(encoding='utf-8')


class GrowsFromTheHeaderPhoto(TestCase):
    def test_ios_source_is_outside_the_system_bar(self):
        chat = read('native/ios/App/TGModernChatView.swift')
        # The photo inside the toolbar only reports where it is; the zoom's source is its copy over the chat.
        self.assertIn('photoFrame.rect = $0', chat)
        self.assertIn('.overlay(alignment: .topLeading) { photoSource }', chat)
        self.assertIn('tgZoomSource(whole.id, in: hero, true, circle: photoFrame.width)', chat)
        title = chat[chat.index('TGModernChatAvatar(store: store, chat: whole, size: 34)'):][:200]
        self.assertNotIn('tgZoomSource', title)

    def test_android_marks_the_header_photo(self):
        chat = read('native/android/App/TGModernChatView.kt')
        self.assertIn('hero?.markAt(channel.id, it)', chat)
        self.assertIn('fun markAt(id: Long, rect: Rect)', read('native/android/App/TGTabs.kt'))
        # Cards opened from a chat grow too now (they were left out before).
        listing = read('native/android/App/TGModernChatList.kt')
        self.assertNotIn('takeIf { !it.fromChat }?.let { hero?.take', listing)


class StopsTakingTouchesWhenLeaving(TestCase):
    def test_ios(self):
        wide = read('native/ios/App/TGWide.swift')
        self.assertIn('struct TGLeavingStopsTouches', wide)
        self.assertIn('override func viewWillDisappear', wide)
        self.assertIn('if context.isCancelled { self?.changed(false) }', wide)
        self.assertIn('.modifier(TGLeavingStopsTouches())', read('native/ios/App/TGModernChatView.swift'))

    def test_android(self):
        motion = read('native/android/App/TGLayerMotion.kt')
        self.assertIn('val leaving by derivedStateOf { closing || back > 0f }', motion)
        self.assertIn('if (layer.leaving) {', motion)
        for name in ('TGChatList.kt', 'TGModernChatList.kt'):
            self.assertIn('TGLeavingShield(layer)', read('native/android/App/' + name))


class StatusOpensItsPack(TestCase):
    def test_ios_both_designs(self):
        self.assertIn('struct TGStatusPackButton', read('native/ios/App/TGReactors.swift'))
        for path in ('native/ios/App/TGModernProfile.swift', 'native/ios/App/TGProfile.swift'):
            source = read(path)
            self.assertIn('TGStatusPackButton(store: store, status: badge', source)
            # The name keeps the status only when there is no button for it.
            self.assertIn('TGStatusPackButton.live(badge, store) == nil ? badge : nil', source)

    def test_android(self):
        details = read('native/android/App/TGProfileDetails.kt')
        self.assertIn('TGPackSheetHost(store, id, modern)', details)
        self.assertIn('badge?.active()', details)
        self.assertIn('internal fun TGPackSheetHost(', read('native/android/App/TGMessageTools.kt'))
