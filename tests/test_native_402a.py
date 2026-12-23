"""4.0.2, points of PLAN-4.0.2.md: the tab bar, the glass chat, News, the photo editor and the reply bar.

SwiftUI and Compose cannot run here; these tests check that the pieces the screens rely on are still in place.
"""
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
IOS = ROOT / 'native' / 'ios' / 'App'
ANDROID = ROOT / 'native' / 'android' / 'App'


def read(path):
    return path.read_text('utf-8')


class TabBarRoom(unittest.TestCase):
    """Point 2: the end of a tab is never left under the bottom bar."""

    def test_ios_lists_get_the_measured_height_of_the_bar(self):
        wide = read(IOS / 'TGWide.swift')
        self.assertIn('.safeAreaInset(edge: .bottom, spacing: 0) { Color.clear.frame(height: barSpace)', wide)
        # 5.0: the room follows the bar itself, not the keyboard or a pushed screen, so lists do not jump.
        self.assertIn('return tabs.count > 1 && !barHidden ? barHeight : 0', wide)
        self.assertIn('barHeight = $0', wide)

    def test_android_bases_leave_the_measured_height_of_the_bar(self):
        tabs = read(ANDROID / 'TGTabs.kt')
        self.assertIn('fun tgTabBarSpace(modern: Boolean, measured: Dp): Dp = maxOf(measured, tgTabBarHeight(modern))', tabs)
        self.assertIn('onSizeChanged { onHeight(', tabs)
        for name in ('TGChatList.kt', 'TGModernChatList.kt'):
            text = read(ANDROID / name)
            self.assertIn('tgTabBarSpace(', text, name)
            self.assertIn('onHeight = { measuredBar = it }', text, name)


class ReplyBar(unittest.TestCase):
    """The «x» that drops the reply: a finger-sized target in Moderno (the bare icon was easy to miss)."""

    def test_ios_modern_cancel_is_44_points(self):
        text = read(IOS / 'TGModernChatView.swift')
        start = text.index('conversation.reply(nil)')
        button = text[start:start + 500]
        self.assertIn('.frame(width: 44, height: 44).contentShape(Rectangle())', button)

    def test_android_modern_cancel_is_an_icon_button(self):
        text = read(ANDROID / 'TGModernChatView.kt')
        self.assertRegex(text, r'IconButton\(\{ if \(conversation\.editing != null\) store\.conversation\.cancelEditing\(\) '
                               r'else store\.conversation\.reply\(null\) \}\)')


class PhotoAgain(unittest.TestCase):
    """Point 14: a photo already in the chat can be edited and sent again."""

    def test_the_editor_takes_any_picture_and_where_it_goes(self):
        editor = read(IOS / 'TGPhotoEditor.swift')
        self.assertIn('init(store: TGStore, source: URL, apply: @escaping (URL) async -> Bool)', editor)
        self.assertIn('init(store: TGStore, photo: TGAttachment)', editor)
        self.assertIn('if written, await apply(url) { dismiss() }', editor)

    def test_the_viewer_offers_it_only_for_photos_that_may_be_kept(self):
        viewer = read(IOS / 'TGViewer.swift')
        self.assertIn('item.kind == "image" && !item.protected', viewer)
        self.assertIn('store.conversation.attach(file, name: "photo.png")', viewer)
        self.assertRegex(viewer, re.escape('"thumb": "0"'))


class News(unittest.TestCase):
    """Point 5: a post's picture opens the viewer."""

    def test_ios_news_opens_the_viewer(self):
        views = read(IOS / 'TGNewsViews.swift')
        self.assertIn('TGViewer', views)
        self.assertIn('viewable', read(IOS / 'TGNews.swift'))


class GlassChat(unittest.TestCase):
    """Moderno with «Transparente» and «Translúcido»: pill, circle and no blurred band."""

    def test_the_theme_names_it_and_the_chat_uses_it(self):
        self.assertIn('public var glassChat: Bool { glassBars && translucent }', read(IOS / 'TGTheme.swift'))
        chat = read(IOS / 'TGModernChatView.swift')
        for piece in ('tgGlassPill(theme)', 'tgGlassCircle(theme)', 'tgNoTopBlur(theme)', 'tgGlassIsland(theme)'):
            self.assertIn(piece, chat)


if __name__ == '__main__':
    unittest.main()


class AndroidPieces(unittest.TestCase):
    """The same points on Android: the drop, the chat of glass, News' viewer and editing a photo again."""

    def test_the_tab_bar_carries_a_drop_under_the_finger(self):
        tabs = read(ANDROID / 'TGTabs.kt')
        self.assertIn('awaitEachGesture {', tabs)
        # Default lift at 450 * 5 / 9 = 250 ms, then the menu after another 200 ms.
        self.assertIn('if (look.longPressMs == 0) 450L else viewConfiguration.longPressTimeoutMillis', tabs)
        self.assertIn('val lift = holdMillis * 5 / 9', tabs)
        self.assertIn('withTimeoutOrNull(lift)', tabs)
        self.assertIn('withTimeoutOrNull(holdMillis - lift)', tabs)
        self.assertIn('val dropHeight = height * 1.55f', tabs)  # larger than the bar, as the system's glass
        self.assertIn('over?.let { if (it != chosen) choose(it) }', tabs)
        self.assertIn('val lit = over ?: chosen', tabs)

    def test_the_chat_of_glass_runs_under_a_pill_and_circles(self):
        theme = read(ANDROID / 'TGTheme.kt')
        self.assertIn('val glassChat: Boolean get() = modern && transparent && translucent', theme)
        chat = read(ANDROID / 'TGModernChatView.kt')
        self.assertIn('if (!glassChat) top()', chat)
        self.assertIn('top = 8.dp + if (glassChat) glassTop else 0.dp', chat)
        self.assertIn('if (saved?.history == true) saved.back() else close()', chat)
        self.assertIn('IconButton(goBack, if (glassChat) Modifier.tgGlass(theme, CircleShape, backdrop) else Modifier)', chat)
        self.assertIn('.tgGlassSource(backdrop)', chat)

    def test_news_opens_the_viewer(self):
        news = read(ANDROID / 'TGNews.kt')
        self.assertIn('fun channelMedia(post: TGNewsPost): List<TGMessage>', news)
        self.assertIn('val viewable: TGMessage?', news)
        views = read(ANDROID / 'TGNewsViews.kt')
        self.assertIn('viewer = news.viewer(post)', views)
        self.assertIn('TGViewer(store, request, modern) { viewer = null }', views)

    def test_a_photo_of_the_chat_is_edited_into_the_composer(self):
        conversation = read(ANDROID / 'TGConversation.kt')
        self.assertIn('suspend fun attachFile(file: java.io.File, name: String): Boolean', conversation)
        editor = read(ANDROID / 'TGPhotoEditor.kt')
        self.assertIn('internal fun TGPhotoEditor(store: TGStore, source: String, close: () -> Unit, apply: suspend (File) -> Boolean)', editor)
        viewer = read(ANDROID / 'TGViewer.kt')
        self.assertIn('Icons.Filled.Edit', viewer)
        self.assertIn('attachFile(', viewer)


class OwnPhotoReplaced(unittest.TestCase):
    """Point 14, as Telegram: one's own photo edited again can replace the picture in its own message."""

    def test_both_apps_ask_and_replace(self):
        ios = read(IOS / 'TGViewer.swift')
        self.assertIn('Button(store.t("Replace it in the message")) { replacing = true; editing = item }', ios)
        self.assertIn('store.conversation.replaceMedia(item, file: file)', ios)
        self.assertIn('public func replaceMedia(_ message: TGMessage, file: URL) async -> Bool', read(IOS / 'TGConversation.swift'))
        android = read(ANDROID / 'TGViewer.kt')
        self.assertIn('"Replace it in the message" to true', android)
        self.assertIn('store.conversation.replaceMedia(photo, file)', android)
        self.assertIn('suspend fun replaceMedia(message: TGMessage, file: java.io.File): Boolean', read(ANDROID / 'TGConversation.kt'))

    def test_an_edited_photo_has_a_new_address(self):
        self.assertIn('query["v"] = String(Int64(', read(IOS / 'TGMedia.swift'))
        self.assertIn('query["v"] = String(Int64(edited))', read(IOS / 'TGViewer.swift'))
        media = read(ANDROID / 'TGMedia.kt')
        self.assertIn('mapOf("v" to it.toString())', media)
        self.assertIn('val cached = mediaCache.get(url)', media)


class FolderTagColours(unittest.TestCase):
    """Point 3, as changed in 4.2: a folder tag uses the colour chosen in Telegram; without one it is grey, and
    «No colour» (-1) hides it."""

    def test_a_folder_without_a_colour_is_grey(self):
        ios = read(IOS / 'TGChats.swift')
        self.assertIn('guard let raw, (0..<tagColors.count).contains(raw) else { return nil }', ios)
        self.assertNotIn('UInt64(bitPattern: id) % UInt64(tagColors.count)', ios)
        self.assertIn('hidesTag: item["color"]?.int == -1', ios)
        self.assertIn('!$0.hidesTag', ios)
        self.assertIn('folder.color.map { TGFolder.tagColor($0) } ?? theme.muted', read(IOS / 'TGChatListView.swift'))
        android = read(ANDROID / 'TGChats.kt')
        self.assertIn('fun tagColor(id: Long, raw: Int?): Int? = raw?.takeIf { it in tagColors.indices }', android)
        self.assertNotIn('remainderUnsigned(id, tagColors.size', android)
        self.assertIn('hidesTag = !item.isNull("color") && item.optInt("color") == -1', android)
        self.assertIn('!it.hidesTag', android)
        self.assertIn('folder.color?.let { Color(TGFolder.tagColors[it]) } ?: theme.muted',
                      read(ANDROID / 'TGChatList.kt'))


class SystemTabBar(unittest.TestCase):
    """Point 1 on iPhone: Moderno on iOS 26 uses SwiftUI's own TabView (Apple's Liquid Glass and its drop), five tabs."""

    def test_the_system_tab_view(self):
        wide = read(IOS / 'TGWide.swift')
        self.assertIn('TabView(selection: Binding<TGSystemTab>(get: {', wide)
        self.assertIn('Tab(value: TGSystemTab.destination(tab)) {', wide)
        # 5.2.1: Search occupies a system slot, separate from the main pill.
        self.assertIn('Tab(value: TGSystemTab.search, role: .search)', wide)
        self.assertIn('.tabViewSearchActivation(.searchTabSelection)', wide)
        self.assertIn('count + (search ? 1 : 0) > systemRoom', wide)
        self.assertIn('systemHost && (!overflow || store.listOptions.tabOverflow == "more")', wide)
        self.assertIn('.toolbar(!systemTabs || barHidden || !router.atRoot ? .hidden : .visible, for: .tabBar)', wide)
        self.assertIn('if #available(iOS 26.0, *), systemTabs { return false }', wide)  # 4.3: dual view too

    def test_stories_leaves_a_full_bar(self):
        wide = read(IOS / 'TGWide.swift')
        self.assertIn('static let systemRoom = 5', wide)
        self.assertIn('all.filter { $0 != .stories }', wide)
        self.assertIn('if store.storiesOn && !tabs.contains(.stories)', read(IOS / 'TGModern.swift'))


class NoBounce(unittest.TestCase):
    """Point 4: nothing overshoots, and a sent message takes its outbox line's place in one step."""

    def test_the_shared_spring_is_fully_damped(self):
        self.assertNotIn('dampingFraction: 0.', read(IOS / 'TGTheme.swift'))
        self.assertEqual(read(ANDROID / 'TGTheme.kt').count('dampingRatio = Spring.DampingRatioNoBouncy'), 3)

    def test_the_sent_copy_replaces_its_outbox_line(self):
        ios = read(IOS / 'TGConversation.swift')
        self.assertIn('adoptOutbox(TGPending.list(data, thread: threadRoot))', ios)
        # 5.1: the lingering line whose words match (or, without words, one with files), not the oldest one.
        self.assertIn('if message.out, !lingering.isEmpty, let key = lingeringMatch(message)', ios)
        android = read(ANDROID / 'TGConversation.kt')
        self.assertRegex(android, r'"outbox" -> if \(mine\) \{\s+receivedOutbox = true\s+'
                                  r'adoptOutbox\(TGPending.list\(data, state.threadRoot\)\)\s+\}')
        self.assertIn('if (receivedOutbox) this else copy(pending =', android)
        self.assertIn('if !receivedOutbox { pending = TGPending.list(', ios)
        # 5.1: only the lingering line this message is (its words, and files if it had them), not the oldest one.
        self.assertIn('line.full.trim() == message.body.trim() && (!line.files || message.kind != null)', android)


class TabMenus(unittest.TestCase):
    """4.0.2: a bottom tab held down opens Telegram's menu (a plain dropdown), and «Settings» shows one's photo."""

    def test_ios_menu_is_a_button_menu_not_a_context_menu(self):
        text = (ROOT / 'native/ios/App/TGWide.swift').read_text()
        self.assertIn('struct TGTabBarMenus', text)
        self.assertIn('button.performPrimaryAction()', text)
        self.assertIn('preferredMenuElementOrder = .fixed', text)
        self.assertNotIn('UIContextMenuInteraction', text)
        for key in ('"New call"', '"Hide tab"', '"Show hidden tabs"', '"Añadir cuenta"', '"Todos los chats"'):
            self.assertIn(key, text)
        # 4.1: the account's photo or Telegram's default one (TGAccountAvatar).
        self.assertIn('let photo = await tgAccountAvatarImage(store)', text)
        self.assertIn('myPhoto = photo', text)

    def test_android_menu_and_photo(self):
        text = (ROOT / 'native/android/App/TGTabs.kt').read_text()
        self.assertIn('private fun TGTabMenu(', text)
        self.assertIn('DropdownMenu(open, close', text)
        self.assertIn('onLongClick = { hold(tab) }', text)
        self.assertIn('object TGHiddenTabs', text)
        self.assertIn('it.name !in TGHiddenTabs.names', text)
        self.assertIn('TGAccountAvatar(store, 26.dp)', text)
        self.assertIn('tgNewsCommands', (ROOT / 'native/android/App/TGNewsViews.kt').read_text())

    def test_hidden_tabs_leave_the_bar(self):
        text = (ROOT / 'native/ios/App/TGWide.swift').read_text()
        self.assertIn('!store.hiddenTabs.contains($0.rawValue)', text)
        self.assertIn('"tg.hiddenTabs"', (ROOT / 'native/ios/App/TGStore.swift').read_text())


class NewsAtOnce(unittest.TestCase):
    """Point 5: «Noticias» opens with what it already had, and starts loading before it is opened."""

    def test_both_apps_keep_one_feed_per_account_and_seed_it_from_the_core(self):
        swift = read(IOS / 'TGNews.swift')
        kotlin = read(ANDROID / 'TGNews.kt')
        self.assertIn('api.newsKept(account: .string(account), section: .string(key))', swift)
        self.assertIn('api.newsKept(account = account, section = key)', kotlin)
        self.assertIn('static func feed(_ store: TGStore) -> TGNews', swift)
        self.assertIn('fun feed(store: TGStore): TGNews', kotlin)
        self.assertIn('TGNews.feed(store)', read(IOS / 'TGNewsViews.swift'))
        self.assertIn('TGNews.feed(store)', read(ANDROID / 'TGNewsViews.kt'))

    def test_the_tab_bar_warms_the_feed_and_posts_show_their_blurred_preview(self):
        self.assertIn('await TGNews.prefetch(store)', read(IOS / 'TGWide.swift'))
        self.assertIn('await warm(store)', read(IOS / 'TGNews.swift'))
        self.assertIn('TGNews.warm(store)', read(ANDROID / 'TGTabs.kt'))
        self.assertIn('.blur(radius: 6)', read(IOS / 'TGNewsViews.swift'))
        self.assertIn('.blur(6.dp)', read(ANDROID / 'TGNewsViews.kt'))


class HistoriesShowWhat(unittest.TestCase):
    """Point 6: the notification and download histories show what each entry was."""

    def test_ios_entries_carry_the_message_the_chat_and_a_picture(self):
        settings = read(IOS / 'TGSettings.swift')
        self.assertIn('var content = ""', settings)
        self.assertIn('content.split(separator: ":", maxSplits: 1)', settings)
        self.assertIn('entry.content = store.chats.chat(peer)?.name ?? ""', settings)
        self.assertIn('"thumb": "1"', settings)
        self.assertIn('private func picture(_ row: TGHistoryRow)', read(IOS / 'TGSettingsViews.swift'))

    def test_android_entries_carry_the_message_the_chat_and_a_picture(self):
        settings = read(ANDROID / 'TGSettings.kt')
        self.assertIn('val content: String = ""', settings)
        self.assertIn('content.split(":", limit = 2)', settings)
        self.assertIn('content = store.chats.state.value.chat(peer)?.name ?: ""', settings)
        self.assertIn('private fun TGHistoryPicture(row: TGHistoryRow, modern: Boolean)', read(ANDROID / 'TGSettingsViews.kt'))


class WallpaperPictures(unittest.TestCase):
    """Point 7: «Fondos de Telegram» as small pictures, light and dark, not their names."""

    def test_ios_shows_a_grid_of_pictures_split_into_light_and_dark(self):
        views = read(IOS / 'TGWallpaperViews.swift')
        self.assertIn('TGWallpaperGallery(store: store, wallpapers: wallpapers, chat: chat, records: records, modern: modern)', views)
        self.assertIn('Text(store.t("Dark")).tag(true)', views)
        self.assertIn('await wallpapers.preview(record)', views)
        self.assertIn('api.wallpaperPreview(account: .string(owner), id: .string(record.id))', read(IOS / 'TGWallpapers.swift'))

    def test_android_shows_a_grid_of_pictures_split_into_light_and_dark(self):
        views = read(ANDROID / 'TGWallpaperViews.kt')
        self.assertIn('TGWallpaperGallery(store, modern, records,', views)
        self.assertIn('val sections = listOf(false to "Light", true to "Dark")', views)
        self.assertIn('store.wallpapers.preview(record)', views)
        self.assertIn('api.wallpaperPreview(account = owner, id = record.id)', read(ANDROID / 'TGWallpapers.kt'))

    def test_the_words_are_native_keys(self):
        for path in (IOS / 'TGStore.swift', ANDROID / 'TGStore.kt', ROOT / 'src' / 'tg_ascii_mobile' / 'strings.py'):
            self.assertIn('"Light", "Dark"', read(path))


class StickerProfilePhoto(unittest.TestCase):
    """Point 17b: the photo builder has Telegram's «Stickers» tab; a sticker goes with its pack (no gifts)."""

    def test_ios_builder_has_the_stickers_tab(self):
        edit = read(IOS / 'TGAccountEdit.swift')
        self.assertIn('Text(t("Stickers")).tag(true)', edit)
        self.assertIn('sticker: sticker ? .bool(true) : nil', edit)
        self.assertIn('custom: !sticker', edit)
        self.assertIn('chosen?.docID == doc.docID', edit)

    def test_android_builder_has_the_stickers_tab(self):
        edit = read(ANDROID / 'TGAccountEdit.kt')
        self.assertIn('false to "Custom emoji", true to "Stickers"', edit)
        self.assertIn('sticker = if (sticker) true else Unset', edit)
        self.assertIn('TGMessageTool.Stickers(custom = !sticker)', edit)

    def test_picking_keeps_stickers_in_the_sheet(self):
        self.assertIn('custom: custom || reactTo != nil', read(IOS / 'TGStickers.swift'))
        views = read(ANDROID / 'TGStickerViews.kt')
        self.assertIn('TGStickerPicker(store, tool.custom || tool.reactTo != null, scope, docs)', views)
        # A new id shows its own picture, not the last one.
        self.assertIn('value = stickerCache.get(url) ?: fetchImage(url)', views)


class ListSmoothness(unittest.TestCase):
    """4.2, point 5: list photos kept in memory on iOS; rows of one shape reused on Android."""

    def test_ios_list_photos_come_from_the_memory_cache(self):
        rows = read(IOS / 'TGChatListView.swift')
        modern = read(IOS / 'TGModern.swift')
        for source in (rows, modern):
            self.assertIn('TGCachedImage(url: store.client.resource("/avatar"', source)
        self.assertNotIn('AsyncImage(url: store.client.resource("/avatar"', rows + modern)
        # Not observed: a change of the store does not draw every photo again.
        self.assertIn('struct TGChatAvatar: View {\n    /// 4.2', rows)
        self.assertIn('struct TGModernChatAvatar: View {\n    /// 4.2', modern)

    def test_ios_failed_photo_keeps_the_initials(self):
        rows = read(IOS / 'TGChatListView.swift')
        # A failed download or an error status gives no picture (the initials stay) and is not kept.
        self.assertIn('guard let (data, response) = try? await URLSession.shared.data(from: url)', rows)
        self.assertIn('statusCode ?? 200) < 400', rows)
        # Account for the decoded bitmap's actual footprint, including any padding in each row.
        self.assertIn('if let image { pictures.setObject(image, forKey: name, cost: '
                      'image.cgImage.map { $0.bytesPerRow * $0.height } ?? 0) }', rows)
        self.assertIn('cache.totalCostLimit = ProcessInfo.processInfo.physicalMemory', rows)
        # Two rows asking for one photo at the same time share one download.
        self.assertIn('await loading.value(for: Request(url: url, side: side, scale: scale))', rows)
        pool = read(IOS / 'TGMedia.swift')
        self.assertIn('if let existing = running[key]?.task', pool)
        self.assertIn('running[key]?.readers.insert(reader)', pool)

    def test_android_lists_name_their_row_types(self):
        for name in ('TGChatList.kt', 'TGModernChatList.kt'):
            self.assertIn('items(shown, key = { it.id }, contentType = { "chat" })', read(ANDROID / name))
        for name in ('TGChatView.kt', 'TGModernChatView.kt'):
            self.assertIn('items(lines.size, key = lines::key, contentType = lines::type)', read(ANDROID / name))
        self.assertIn('if (it.service) "service" else it.kind ?: "text"', read(ANDROID / 'TGChatView.kt'))


class FinalOptimization(unittest.TestCase):
    """4.2, «Optimización final»: list rows that do not redraw with every change, and a smaller phone APK."""

    TOOLS = ROOT / 'tools'
    SHRUNK = ('androidx.compose', 'androidx.camera', 'androidx.media3', 'com.google.common', 'okio', 'kotlin', 'kotlinx')

    def test_ios_rows_redraw_with_their_chat_texts_and_name_colours_only(self):
        store = read(IOS / 'TGStore.swift')
        self.assertIn('var rowLooks: Int { texts &* 1_000_003 &+ paletteRevision }', store)
        self.assertIn('var peerPalette = TGPeerPalette() { didSet { paletteRevision &+= 1 } }', store)
        for name, row in (('TGChatListView.swift', 'TGChatRow'), ('TGModern.swift', 'TGModernChatRow')):
            source = read(IOS / name)
            self.assertIn(f'struct {row}: View {{\n    /// 4.2', source)
            self.assertNotIn(f'struct {row}: View {{\n    @ObservedObject var store', source)
            calls = re.findall(rf'\b{row}\(store: store,[^\n]*', source)
            self.assertTrue(calls)
            for call in calls:
                self.assertIn('looks: store.rowLooks', call)

    def test_phone_apk_shrinks_only_the_libraries_kotlin_reaches(self):
        rules = read(self.TOOLS / 'android' / 'phone-shrink.pro')
        keep = next(line for line in rules.splitlines() if line.startswith('-keep class !'))
        self.assertEqual(sorted(self.SHRUNK), sorted(part[1:-3] for part in keep.split()[2].split(',') if part.startswith('!')))
        # Names are kept for everything Python, Toga and JNI find by name, and nothing is renamed.
        self.assertIn('-dontobfuscate', rules)
        self.assertIn('-keep class org.tgas.** { *; }', rules)
        ids = read(self.TOOLS / 'patch_ids.py')
        self.assertIn("text = text.replace(\"'proguard-rules.pro'\", \"'proguard-rules.pro', 'phone-shrink.pro'\")", ids)
        self.assertIn("    if not WATCH:\n        # 4.2", ids)

    def test_ios_release_builds_optimize_the_whole_module_and_keep_python_symbols(self):
        source = read(self.TOOLS / 'patch_ids.py')
        body = source[source.index('def ios_release_optimizations('):source.index('def ios_phone_privacy(')]
        names = {'re': re}
        exec(body, names)
        optimize = names['ios_release_optimizations']
        project = ('A /* Debug */ = {\n isa = XCBuildConfiguration;\n buildSettings = {\n SWIFT_VERSION = 5.0;\n'
                   ' ENABLE_TESTABILITY = YES;\n };\n name = Debug;\n };\n'
                   'B /* Release */ = {\n isa = XCBuildConfiguration;\n buildSettings = {\n SWIFT_VERSION = 5.0;\n'
                   ' ENABLE_TESTABILITY = YES;\n };\n name = Release;\n };\n')
        result = optimize(project)
        debug, release = result.split('B /* Release */')
        self.assertIn('ENABLE_TESTABILITY = YES;', debug)
        self.assertNotIn('wholemodule', debug)
        # Testability links with -rdynamic: rubicon and ctypes find the native classes and functions by name.
        self.assertIn('ENABLE_TESTABILITY = YES;', release)
        self.assertNotIn('ENABLE_TESTABILITY = NO;', result)
        self.assertEqual(release.count('SWIFT_COMPILATION_MODE = wholemodule;'), 1)
        self.assertEqual(optimize(result), result)
        # A project an earlier 4.2 build left without testability gets it back.
        self.assertEqual(optimize(debug + 'B /* Release */' + release.replace('YES', 'NO')), result)
        self.assertIn('text = ios_release_optimizations(text)', source)
        # 5.0.1: Release products drop their local symbols only; Debug keeps them all.
        target = project.replace(' SWIFT_VERSION = 5.0;\n', ' SWIFT_VERSION = 5.0;\n PRODUCT_NAME = App;\n')
        stripped = optimize(target)
        debug, release = stripped.split('B /* Release */')
        self.assertNotIn('STRIP_', debug)
        self.assertEqual(release.count('STRIP_STYLE = non-global;'), 1)
        self.assertIn('STRIP_INSTALLED_PRODUCT = YES;', release)
        self.assertEqual(optimize(stripped), stripped)
        calls = read(self.TOOLS / 'ios/embed_calls.sh')
        self.assertLess(calls.index('strip -x "$destination/TeleGraphCalls"'), calls.index('codesign --force'))

    def test_android_pictures_cannot_hang_on_a_stalled_read(self):
        # Noted on 13/12: a connection limit alone lets a stalled photo wait forever.
        for path in sorted(ANDROID.glob('*.kt')):
            source = read(path)
            self.assertEqual(source.count('connectTimeout = 5_000'), source.count('readTimeout = 15_000'), path.name)
