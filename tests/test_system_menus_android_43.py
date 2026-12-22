"""Android 5.0 keeps one ordered action model for Compose menus."""
import importlib.util
from pathlib import Path
import re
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
    def test_compose_entries_preserve_order_state_and_callbacks(self):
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
    check(!menu.items[0].enabled && menu.items[1].enabled && menu.items[2].enabled)
    check(menu.items[0].checked == null && !menu.items[0].dividerBefore)
    menu.items.filter { it.enabled }.forEach { it.action() }
    check(calls == listOf("A", "B"))
    // Build the entries again with new callbacks and no pending divider.
    val next = TGMenuEntries().apply {
        item("A", checked = false) { calls += "new A" }
        divider()
        divider()
        item("New", checked = true) { calls += "new" }
    }
    check(!next.items.first().dividerBefore && next.items.last().dividerBefore)
    check(next.items.map { it.checked } == listOf(false, true))
    next.items.first().action()
    check(calls == listOf("A", "B", "new A"))
}
'''
        with tempfile.TemporaryDirectory() as work:
            runner = Path(work) / 'NativeMenuChecks.kt'
            runner.write_text(program, encoding='utf-8')
            subprocess.run([java, '-cp', compiler, 'org.jetbrains.kotlin.cli.jvm.K2JVMCompiler',
                            '-no-stdlib', '-no-reflect', '-classpath', libs, '-d', work, runner], check=True)
            subprocess.run([java, '-cp', f'{work}:{libs}', 'NativeMenuChecksKt'], check=True)

    def test_tab_menus_share_the_same_ordered_actions_and_dismissal(self):
        tabs = view('Tabs')
        menu = tabs.split('private fun TGTabMenu(', 1)[1].split('private fun TGTabItems(', 1)[0]
        modern, classic = menu.split('if (!open) return', 1)
        self.assertIn('if (!classic)', modern)
        self.assertIn('material3.DropdownMenu(open, close', modern)
        self.assertIn('classic = false) { run -> close(); run() }', modern)
        self.assertIn('TGSheet(close, sheet, store.t(tab.label))', classic)
        self.assertIn('if (closing) return', classic)
        self.assertRegex(classic, r'sheet\.hide\(\)\s+close\(\)\s+run\(\)')
        self.assertIn('classic = true, pick = ::pick', classic)
        self.assertLess(classic.index('TGTabItems('), classic.index('TGSheetItem(store.t("Cancelar"))'))
        self.assertEqual(menu.count('TGTabItems('), 2)
        actions = tabs.split('private fun TGTabItems(', 1)[1].split('fun TGTabBar(', 1)[0]
        self.assertIn('val label = (if (on) "✓ " else "") + text + (note?.let { " ($it)" } ?: "")', actions)
        self.assertIn('TGSheetItem(label, danger) { pick(run) }', actions)
        self.assertIn('material3.DropdownMenuItem(', actions)
        self.assertIn('HorizontalDivider(', actions)
        self.assertIn('state.folderIds.forEach { id ->', actions)
        self.assertIn('item(folder?.title ?: t("Todos los chats"), on = state.folder == id', actions)
        self.assertIn('on = account.current', actions)
        self.assertEqual(re.findall(r'\bitem\((t\("[^"]+"\)|tgAccountName\(account\)|folder\?\.title|t\(label\))', actions), [
            't("Edit folders")', 'folder?.title', 't("Add contact")', 't("New call")',
            't("Actualizar")', 't(label)', 't("News settings")', 't("Añadir cuenta")', 'tgAccountName(account)',
            't("Chats")', 't("Show hidden tabs")', 't("Hide tab")'])
        bar = tabs.split('fun TGTabBar(', 1)[1]
        calls = [line for line in bar.splitlines() if 'TGTabMenu(' in line]
        self.assertEqual(len(calls), 2)
        self.assertNotIn('classic = true', calls[0])
        self.assertIn('classic = true', calls[1])

    def test_chat_preview_and_folder_state_stay_attached_to_the_choices(self):
        chat = view('ModernChatList')
        for part in ('TGActionDropdown(menu', 'if (designs)', 'TGDesign.BUILTIN', 'TGHiddenTabs.set(emptySet())',
                     'ModalBottomSheet(onDismissRequest = onDismiss', 'TGModernChatAvatar(store, chat',
                     'TGModernBubble(chat.preview', 'chat.nameEmoji, chat.emojiStatus', 'actions(durations).forEachIndexed',
                     'TGModernSheetAction(option.text, option.icon, option.danger, checked = option.checked == true',
                     'if (option.dividerBefore && index > 0) HorizontalDivider', 'TGModernIcons.FolderAdd',
                     'store.chatTools(chat)', 'store.endings(chat)', 'store.chats.movePin(chat, -1)',
                     'store.chats.movePin(chat, 1)', 'store.chats.mute(chat, true, seconds)'):
            self.assertIn(part, chat)
        selection = view('ChatListActions')
        for part in ('if (!saving) selection.foldersFor = null', 'choices == null || saving',
                     'checked = ids.singleOrNull() in folder.chats', 'if (!option.enabled)', 'option.checked == true',
                     'store.chats.changeFolder(account, ids, folder)', 'item(store.t("Reintentar"))'):
            self.assertIn(part, selection)
        folders = view('FolderEditor')
        for part in ('Leave folder and its chats', 'Leave folder, keep the chats', 'selected = icon == chosen'):
            self.assertIn(part, folders)

    def test_compose_menus_keep_their_actions_and_state(self):
        for file in APP.glob('*.kt'):
            self.assertNotIn('systemMenus', file.read_text('utf-8'), file.name)
        for name, calls in {
            'SystemMenus': ['if (option.dividerBefore) HorizontalDivider', 'option.icon, option.danger',
                            'checked = option.checked == true', 'enabled = option.enabled, iconSlot = option.iconSlot, action = option.action',
                            'onClick = { close(); option.action() }', 'if (option.checked == true) ({ Icon(Icons.Filled.Check'],
            'ModernProfile': ['ModalBottomSheet(', 'AlertDialog(', 'TGModernChatAvatar('],
            'AccountEdit': ['TGPlainDropdown(', 'checked = current?.first == base'],
            'ContactsViews': ['TGActionDropdown(adding', 'TGActionDropdown(menu == contact.id'],
            'ForumViews': ['TGActionDropdown(', 'topicIcon(choice.icon)'],
            'StoriesViews': ['TGActionDropdown(', 'TGSheetItem(item.text, item.danger)', 'tgStoryActions('],
            'DevicesViews': ['DropdownMenu(open, onClose', 'days == state.ttl'],
            'QRCode': ['TGPlainDropdown(sharing', 'AlertDialog({ question = null }'],
            'CallsViews': ['DropdownMenu(more', 'group.canShareScreen', 'group.canPip'],
            'DownloadsViews': ['DropdownMenu(more', 'ModalBottomSheet(', 'action.danger'],
            'SecretExportViews': ['DropdownMenu(timers', 'checked = seconds == info.ttl'],
            'WindowsViews': ['AlertDialog(onDismissRequest = close', 'win.chat.nameEmoji'],
            'CommunityViews': ['TGSheetItem(item.text, item.danger)', 'if (item.danger) theme.danger'],
            'MiniAppViews': ['TGSystemItem(label, danger = type == "destructive")', 'page.dismissPopup(null)',
                             'page.dismissPopup(item.optString("id"))', 'TGButton(option.text, option.action'],
            'WallpaperViews': ['TGToolChoices(', 'then(work)', 'store.launch(work)'],
        }.items():
            for call in calls:
                with self.subTest(screen=name, call=call):
                    self.assertIn(call, view(name))
