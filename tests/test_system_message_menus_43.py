"""Contracts between the optional native menu rows and the existing chat commands."""
from pathlib import Path
import re
import unittest

NATIVE = Path(__file__).resolve().parents[1] / 'native'


def ios(name):
    return (NATIVE / 'ios/App' / f'{name}.swift').read_text(encoding='utf-8')


def android(name):
    return (NATIVE / 'android/App' / f'{name}.kt').read_text(encoding='utf-8')


class SystemMessageMenus(unittest.TestCase):
    def test_native_and_themed_message_menus_use_one_action_set(self):
        swift = ios('TGMessageMenu')
        kotlin = android('TGModernChatView').split('internal fun TGModernMessageActions(', 1)[1]
        ios_commands = swift.split('func actions(_ message:', 1)[1].split('return items', 1)[0]
        android_commands, rendering = kotlin.split('if (theme.systemMenus)', 1)
        # Compare the real labels, including the three file actions iOS adds in a loop.
        labels = set(re.findall(r'add\("([^"]+)"', ios_commands))
        labels.update(re.findall(r'\("(\w+)", "(?:file|save|share)",', ios_commands))
        self.assertEqual(labels, set(re.findall(r'item\(store.t\("([^"]+)"', android_commands)))
        self.assertTrue({'Responder', 'Reply to photo', 'Select', 'Select {count} items', 'Create sticker',
                         'Open link', 'Copy link', 'Transcribe audio', 'Reactions', 'Eliminar para todos',
                         'Open', 'Save', 'Share', 'Save to Saved Messages', 'View pack'} <= labels)
        for commands in (ios_commands, android_commands):
            self.assertNotIn('systemMenus', commands)
            for fragment in ('"Fijar"', '"Desfijar"', 'albumCarrier', 'albumReactor', 'deletesForEveryone',
                             'forwards(', 'chat.kind == "secret"'):
                self.assertIn(fragment, commands)
        self.assertIn('TGSystemList(items,', rendering)
        self.assertIn('TGMenuAction(option.text, option.icon, option.danger, option.action)', rendering)
        # iOS Moderno: the same actions as the system's own UIMenu, with the dates as its title.
        self.assertIn('func menu(read: String?, perform:', swift)
        self.assertIn('UIMenu(title:', swift)
        self.assertIn('ForEach(Array(content.actions.enumerated())', swift)
        # 4.3 (point 28): reply, copy, forward and edit share a row at the top, and the estimate counts it once.
        self.assertIn('first.preferredElementSize = .medium', swift)
        self.assertIn('quickSymbols = ["arrowshape.turn.up.left", "doc.on.doc", "arrowshape.turn.up.right", "pencil"]', swift)
        self.assertIn('quick.contains(entry.offset) ? total :', swift)
        # 4.3 (point 29): Moderno's reactions bar is Liquid Glass from iOS 26; the cap shortens Android's list.
        self.assertIn('content.glassEffect(.regular.interactive(), in: Capsule())', ios('TGChatView'))
        self.assertIn('126.dp.roundToPx(), 314.dp.roundToPx())', android('TGMessageMenu'))

    def test_native_rows_use_the_same_dismissal_and_guard_against_stale_messages(self):
        swift = ios('TGMessageMenu')
        self.assertIn('UIContextMenuInteraction(delegate: self)', swift)
        self.assertIn('interaction.updateVisibleMenu', swift)
        self.assertNotIn('TGSystemMessageActions', swift)
        self.assertIn('if valid { work() }', swift)
        self.assertIn('content.matches(conversation.messages)', swift)
        self.assertIn('TGAlbumTile.picture(at:', swift)
        self.assertIn('TGQuickReactions(', swift)
        self.assertIn('conversation.readLine(', swift)
        self.assertIn('conversation.editedLine(', swift)
        host = android('TGMessageMenu')
        self.assertIn('modern && theme.systemMenus', host)
        self.assertIn('!store.state.value.locked && lifted.valid(store.conversation.state.value)', host)
        self.assertIn('TGQuickReactions(store, message.albumReactor', host)
        self.assertIn('TGMessageMenuDates(store, chat, message, modern)', host)
        self.assertIn('maxHeight = limits.maxHeight / 2', host)
        self.assertIn('conversation, lifted.picture, finish', host)
        self.assertIn('TGClassicMessageActions(', host)
        self.assertIn('ListView(context)', android('TGSystemMenus'))

    def test_dropdowns_preserve_chat_targets_state_and_attachment_preferences(self):
        screen = android('TGModernChatView')
        self.assertIn('if (theme.systemMenus)', screen)
        self.assertIn('TGSystemPopup(', screen)
        self.assertIn('DropdownMenu(open, dismiss', screen)
        for fragment in ('TGChatPopup(pinnedMenu', 'TGChatPopup(open && pending.settled', 'TGChatPopup(attaching',
                         'TGChatPopup(sendMenu', 'store.chatTools(chat, inChat = true)', 'store.endings(chat)',
                         'store.conversation.jump(message.id)', 'pending.note(store), enabled = false',
                         'TGAttachKind.offered(store, chat)', 'conversation.sendChoices(chat)',
                         'choice.sendsAtOnce(store, scope)', 'TGSystemActions(title, { deleting = false }'):
            self.assertIn(fragment, screen)
        # 4.3: «Send without sound» and «Send when online» send at once from either design's send menu.
        compose = android('TGComposeViews')
        for fragment in ('store.conversation.submit(silent = true)', 'store.conversation.submit(schedule = SCHEDULE_WHEN_ONLINE)'):
            self.assertIn(fragment, compose)
        self.assertEqual(screen.count('TGChatPopup(more,'), 2)  # header and file actions
        self.assertIn('TGSystemActions(title, onDismiss', android('TGChatExtras'))
        native = ios('TGModernChatView')
        for fragment in ('Menu {', 'Menu { sendMenu } label:', 'primaryAction: { if ready', '.confirmationDialog(', 'conversation.pinned'):
            self.assertIn(fragment, native)

    def test_language_report_and_ai_flow_keep_follow_up_actions(self):
        swift = ios('TGMessageTools')
        self.assertIn('content.tgChoiceSheet(', swift)
        self.assertIn('choices(options.title, options.items.map', swift)
        kotlin = android('TGMessageTools')
        self.assertIn('TGSystemActions(title, gone, items.map', kotlin)
        self.assertIn('if (system) run(work) else then { run(work) }', kotlin)
        for source in (swift, kotlin):
            self.assertIn('translationLanguages', source)
            self.assertIn('reason.option', source)
        ai = android('TGComposeViews').split('private fun TGComposeAISheet(', 1)[1].split('private fun utcDay(', 1)[0]
        # The language list replaces the first menu without closing the draft.
        self.assertIn('languages = true', ai)
        self.assertIn('TGSystemDialog(title, close', ai)
        self.assertIn('TGSystemList(choices.map', ai)
        self.assertIn('model.composeCurrent(input)', ai)
