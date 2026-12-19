"""5.0.1: fluidity fixes in the native apps (shared image loads, fewer redraws, cached formatters)."""
import pathlib
import unittest

APP = pathlib.Path(__file__).resolve().parents[1] / 'native'


def read(path):
    return (APP / path).read_text(encoding='utf-8')


class AndroidFluidity(unittest.TestCase):
    def test_images_share_downloads_are_limited_and_downsampled(self):
        loader = read('android/App/TGImageCache.kt')
        self.assertIn('running.getOrPut(key)', loader)
        self.assertIn('kotlinx.coroutines.sync.Semaphore(4)', loader)
        self.assertIn('else if (shared.waiting == 0) { running.remove(key); shared.job.cancel() }', loader)
        self.assertIn('inSampleSize = sample', loader)
        self.assertNotIn('BitmapFactory.decodeStream', loader)

    def test_typing_publishes_only_starts_and_stops(self):
        chats = read('android/App/TGChats.kt')
        self.assertIn('if (peer in old.typing && old.actions[peer] == doing) old', chats)
        self.assertIn('typingUntil[peer] = until', chats)

    def test_rows_share_date_formatters(self):
        self.assertIn('formatters.get()!!.getOrPut(', read('android/App/TGChatList.kt'))
        self.assertNotIn('SimpleDateFormat(', read('android/App/TGModernChatList.kt'))

    def test_link_preview_photos_use_the_media_cache(self):
        # 5.1: decoded at the size it is drawn, and kept only when it cannot empty the cache by itself.
        self.assertIn('fetchImage(url, decodeSide, fit = true)?.also { mediaCache.keep(url, it) }', read('android/App/TGRichTextViews.kt'))

    def test_unchanged_messages_keep_their_object_on_catch_up(self):
        self.assertIn('known[m.id]?.takeIf { old -> old == m } ?: m', read('android/App/TGConversation.kt'))

    def test_media_previews_observe_only_their_fields(self):
        media = read('android/App/TGMedia.kt')
        self.assertNotIn('val shell by store.state.collectAsState()', media)
        # 5.1: the connection too, so a picture that failed is asked for again when it comes back.
        self.assertIn('TGMediaShell(it.inlineMedia, it.resourceKey, it.account, it.connection == "online")', media)


class IOSFluidity(unittest.TestCase):
    def test_news_excerpt_measures_one_line_more_only(self):
        self.assertIn('Text(text).font(font).lineLimit(11).fixedSize(horizontal: false, vertical: true)',
                      read('ios/App/TGNewsViews.swift'))


if __name__ == '__main__':
    unittest.main()


class AppleFluidity(unittest.TestCase):
    """5.0.1: the iOS speed batch (animations, fewer redraws, messages read off the main thread, picture caches)."""

    def test_animated_stickers_and_emoji_play_at_24_fps(self):
        frames = (APP.parent / 'src/tg_ascii_mobile/web/sticker_frames.js').read_text(encoding='utf-8')
        self.assertIn('Math.ceil(seconds * 24)', frames)
        self.assertIn('image.decode()', frames)
        motion = read('ios/App/TGStickerMotion.swift')
        self.assertIn('2...72', motion)
        self.assertIn('nonisolated static func decoded(', motion)
        self.assertIn('2..72', read('android/App/TGStickerMotion.kt'))

    def test_inline_emoji_load_together_and_tick_at_their_own_pace(self):
        emoji = read('ios/App/TGInlineEmoji.swift')
        self.assertIn('withTaskCancellationHandler', emoji)
        self.assertNotIn('withTaskGroup', emoji)  # the -O build rejects it there (region isolation)
        self.assertIn('max(0.033,', emoji)
        self.assertIn('private struct TGStatusBadge', emoji)

    def test_busy_and_notices_do_not_redraw_the_whole_store(self):
        store = read('ios/App/TGStore.swift')
        self.assertIn('public final class TGStoreStatus: ObservableObject', store)
        self.assertIn('public let status = TGStoreStatus()', store)
        self.assertIn('    public var toast: String? {', store)  # the store forwards it, without publishing
        for name in ('TGRootView.swift', 'TGModern.swift', 'TGQRCode.swift'):
            self.assertNotIn('value: store.toast', read('ios/App/' + name))

    def test_open_chat_watches_only_its_own_row(self):
        self.assertIn('final class TGChatWatch: ObservableObject', read('ios/App/TGChats.swift'))
        for name in ('TGChatView.swift', 'TGModernChatView.swift'):
            source = read('ios/App/' + name)
            self.assertIn('@StateObject private var watch', source)
            self.assertIn('watch.follow(peer)', source)

    def test_message_pages_are_read_off_the_main_thread(self):
        self.assertIn('Task.detached(priority: .userInitiated) { TGMessage.list(value) }',
                      read('ios/App/TGConversation.swift'))

    def test_story_and_viewer_photos_are_cached_and_the_next_preloaded(self):
        stories = read('ios/App/TGStoriesViews.swift')
        self.assertIn('enum TGLargePictures', stories)
        self.assertIn('CGImageSourceCreateThumbnailAtIndex', stories)
        self.assertIn('TGLargePictures.cached(key)', stories)
        self.assertIn('TGLargePictures', read('ios/App/TGViewer.swift'))
        android = read('android/App/TGStoriesViews.kt')
        self.assertIn('internal object TGStoryPictures', android)
        self.assertIn('maxSide = 2560', android)
