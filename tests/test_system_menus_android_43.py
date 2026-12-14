"""System action/choice menus: native controls share the same ordered options and callbacks."""
import importlib.util
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / 'native/android/App'
spec = importlib.util.spec_from_file_location('native_clients', ROOT / 'tools/native_clients.py')
native = importlib.util.module_from_spec(spec)
spec.loader.exec_module(native)


def view(name):
    return (APP / f'TG{name}.kt').read_text('utf-8')


class SystemMenusAndroid(unittest.TestCase):
    @unittest.skipUnless(native.kotlin_toolchain(), 'Requires Kotlin')
    def test_native_selection_observes_live_options_and_closes_once(self):
        java, compiler, libs = native.kotlin_toolchain()
        source = view('SystemMenus')
        models = source[source.index('internal class TGSystemItem'):source.index('@Composable\ninternal fun BoxScope.')]
        program = '''
class ImageVector
''' + models + '''
fun main() {
    val calls = mutableListOf<String>()
    val icon = ImageVector()
    val menu = TGMenuEntries().apply {
        item("Loading", enabled = false) { error("Disabled") }
        divider()
        item("A", icon, checked = true) { calls += "A" }
        item("B", danger = true, checked = false) { calls += "B" }
    }
    check(menu.items.map { it.text } == listOf("Loading", "A", "B"))
    check(menu.items[1].icon === icon && menu.items[1].dividerBefore && menu.items[1].checked == true)
    check(!menu.items[2].dividerBefore && menu.items[2].danger && menu.items[2].checked == false)
    var live = menu.items.toList()
    val selection = TGSystemSelection({ live }) { calls += "dismiss" }
    selection.choose(-1)
    selection.choose(3)
    selection.choose(0)
    check(calls.isEmpty())
    // The request finished while the popup was open. Its old callback must not fire.
    live = listOf(TGSystemItem("Current", icon, checked = true, note = "status", fontFamily = "monospace") {
        calls += "current"
    })
    selection.choose(0)
    selection.choose(0)
    selection.dismiss()
    check(calls == listOf("dismiss", "current"))
    val outside = TGSystemSelection({ live }) { calls += "cancel" }
    outside.dismiss()
    outside.choose(0)
    outside.dismiss()
    val disposed = TGSystemSelection({ live }) { calls += "stale" }
    disposed.dispose()
    disposed.dismiss()
    disposed.choose(0)
    check(calls == listOf("dismiss", "current", "cancel"))
}
'''
        with tempfile.TemporaryDirectory() as work:
            runner = Path(work) / 'NativeMenuChecks.kt'
            runner.write_text(program, encoding='utf-8')
            subprocess.run([java, '-cp', compiler, 'org.jetbrains.kotlin.cli.jvm.K2JVMCompiler',
                            '-no-stdlib', '-no-reflect', '-classpath', libs, '-d', work, runner], check=True)
            subprocess.run([java, '-cp', f'{work}:{libs}', 'NativeMenuChecksKt'], check=True)

    def test_native_controls_preserve_icons_state_and_descriptions(self):
        self.assertIn('get() = modern && nativeDialogs', view('Theme'))
        src = view('SystemMenus')
        for part in ('PopupMenu(context, anchor)', 'setForceShowIcon', 'ImageSpan(icon)', 'rememberVectorPainter',
                     'menu.setGroupDividerEnabled', 'isEnabled = row.enabled', 'isChecked = row.checked',
                     'AlertDialog.Builder(context)', 'ListView(context)', 'TypefaceSpan(fontFamily)',
                     'RelativeSizeSpan', 'FLAG_ALT_FOCUSABLE_IM', 'setViewTreeLifecycleOwner',
                     'setViewTreeSavedStateRegistryOwner', 'setOnDismissListener(null)', 'body.disposeComposition()'):
            self.assertIn(part, src)
        self.assertGreaterEqual(src.count('if (theme.systemMenus)'), 2)
        self.assertGreaterEqual(src.count('else DropdownMenu('), 2)
        self.assertIn('TGModernMenuItem(option.text, option.icon, option.danger, option.action)', src)
        self.assertIn('multiple -> android.R.layout.simple_list_item_multiple_choice', src)
        self.assertIn('TGSystemList(items, Modifier.fillMaxWidth(), multiple = true)', view('ChatListActions'))
        chat = view('ModernChatView')
        self.assertIn('conversation.pinned.any { it.emoji.isNotEmpty() }', chat)
        self.assertIn('TGSystemDialog(richTitle, dismiss)', chat)
        self.assertIn('TGInlineLabel(store, text, conversation.pinned[index].emoji', chat)

    def test_chat_preview_and_folder_state_stay_attached_to_the_choices(self):
        chat = view('ModernChatList')
        for part in ('TGActionDropdown(menu', 'if (designs)', 'TGDesign.BUILTIN', 'TGHiddenTabs.set(emptySet())',
                     'TGSystemDialog(null, onDismiss)', 'TGModernChatAvatar(store, chat', 'TGModernBubble(chat.preview',
                     'chat.nameEmoji, chat.emojiStatus', 'TGSystemList(actions(muting)', 'actions(durations).forEach',
                     'store.chatTools(chat)', 'store.endings(chat)', 'store.chats.movePin(chat, -1)',
                     'store.chats.movePin(chat, 1)', 'store.chats.mute(chat, true, seconds)'):
            self.assertIn(part, chat)
        selection = view('ChatListActions')
        for part in ('TGSystemList(items', 'cancelable = !saving', 'checked = ids.singleOrNull() in folder.chats',
                     'store.chats.changeFolder(account, ids, folder)', 'item(store.t("Reintentar"))'):
            self.assertIn(part, selection)
        folders = view('FolderEditor')
        for part in ('TGSystemActions(', 'Leave folder and its chats', 'Leave folder, keep the chats',
                     'TGSystemDialog(title', 'selected = icon == chosen'):
            self.assertIn(part, folders)

    def test_other_menus_have_a_system_path(self):
        for name, calls in {
            'ModernProfile': ['TGSystemDialog(', 'TGSystemActions(', 'TGModernChatAvatar('],
            'AccountEdit': ['TGPlainDropdown(', 'checked = current?.first == base'],
            'ContactsViews': ['TGActionDropdown(adding', 'TGActionDropdown(menu == contact.id'],
            'ForumViews': ['TGActionDropdown(', 'topicIcon(choice.icon)'],
            'StoriesViews': ['TGActionDropdown(', 'TGSystemActions(', 'tgStoryActions('],
            'DevicesViews': ['TGSystemPopup(', 'checked = days == state.ttl'],
            'QRCode': ['TGPlainDropdown(sharing', 'TGSystemActions('],
            'CallsViews': ['TGSystemPopup(', 'group.canShareScreen', 'group.canPip'],
            'DownloadsViews': ['TGSystemPopup(', 'TGSystemActions(', 'action.danger'],
            'SecretExportViews': ['TGSystemPopup(', 'checked = seconds == info.ttl'],
            'WindowsViews': ['TGSystemDialog(', 'TGSystemActions(', 'win.chat.nameEmoji'],
            'CommunityViews': ['TGSystemActions(', 'danger = item.danger'],
            'MiniAppViews': ['TGSystemDialog(page.title', 'page.dismissPopup(null)', 'page.dismissPopup(item.optString("id"))'],
            'WallpaperViews': ['TGToolChoices(', 'if (system) store.launch(work)'],
        }.items():
            for call in calls:
                self.assertIn(call, view(name), name)
