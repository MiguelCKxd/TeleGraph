"""4.0 phase 3w: the notice of a new message inside the native designs (message_notice, «Reply» with
reply_to_notice, notice_revoked), the chat of a tapped Android notification (notification_route and
take_notification_chat) and the texts the parity pass corrected, against tools/native_preview.py."""
import asyncio
import importlib.util
import json
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / 'native'


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


preview = load('native_preview_notices', ROOT / 'tools' / 'native_preview.py')


def drain(queue):
    events = []
    while not queue.empty():
        events.append(json.loads(queue.get_nowait()))
    return events


class PreviewNotices(unittest.IsolatedAsyncioTestCase):
    def core(self):
        core = preview.PreviewCore('notice-test')
        core.command('ready')
        queue = asyncio.Queue()
        core.subscribers.add(queue)
        return core, queue

    async def test_a_reply_goes_once_and_lands_in_the_chat(self):
        core, queue = self.core()
        core.command('notice_group')
        notice = [event['data'] for event in drain(queue) if event['type'] == 'message_notice'][0]
        self.assertEqual((notice['peer'], notice['title'], notice['conversation']),
                         (-1001000000301, 'Luis Romero', 'Equipo TeleGraph'))
        token = notice['reply']
        self.assertEqual(await core.call('reply_to_notice', {'token': token, 'text': '  '}), 'invalid')
        self.assertEqual(await core.call('reply_to_notice', {'token': token, 'text': 'offline'}), 'offline')
        self.assertEqual(await core.call('reply_to_notice', {'token': token, 'text': 'Vale'}), 'sent')
        self.assertEqual(await core.call('reply_to_notice', {'token': token, 'text': 'Otra vez'}), 'unavailable')
        sent = [event['data'] for event in drain(queue) if event['type'] == 'message']
        self.assertEqual([(item['peer'], item['message']['text'], item['message']['out']) for item in sent],
                         [(-1001000000301, 'Vale', True)])

    async def test_other_accounts_notice_has_no_reply_and_revoked_tokens_stop_working(self):
        core, queue = self.core()
        core.command('notice_work')
        core.command('notice')
        notices = [event['data'] for event in drain(queue) if event['type'] == 'message_notice']
        self.assertEqual(notices[0]['account'], 'work')
        self.assertNotIn('reply', notices[0])
        core.command('revoke')
        revoked = [event['data'] for event in drain(queue) if event['type'] == 'notice_revoked']
        self.assertEqual(revoked, [[notices[1]['reply']]])
        self.assertEqual(await core.call('reply_to_notice', {'token': notices[1]['reply'], 'text': 'Hola'}), 'unavailable')

    async def test_locked_app_takes_no_reply(self):
        core, queue = self.core()
        core.command('notice')
        token = [event['data'] for event in drain(queue) if event['type'] == 'message_notice'][0]['reply']
        core.command('lock')
        self.assertEqual(await core.call('reply_to_notice', {'token': token, 'text': 'Hola'}), 'locked')

    async def test_the_notification_chat_is_taken_once(self):
        core, queue = self.core()
        self.assertIsNone(await core.call('take_notification_chat', {}))
        core.command('route_work')
        self.assertIn('notification_route', [event['type'] for event in drain(queue)])
        self.assertEqual(await core.call('take_notification_chat', {}), {'account': 'work', 'peer': 205})
        self.assertIsNone(await core.call('take_notification_chat', {}))
        self.assertIs(await core.call('expect_external', {'seconds': 120}), True)


class NativeNotices(unittest.TestCase):
    """Both designs of both systems take the same events; chat windows of their own show no notice."""

    def test_both_stores_take_the_events(self):
        swift = (APP / 'ios' / 'App' / 'TGStore.swift').read_text('utf-8')
        kotlin = (APP / 'android' / 'App' / 'TGStore.kt').read_text('utf-8')
        for name in ('message_notice', 'notice_revoked'):
            self.assertIn(f'case "{name}"', swift)
            self.assertIn(f'"{name}" ->', kotlin)
        self.assertIn('"notification_route" -> launch { notices.route() }', kotlin)

    def test_windows_and_the_lock_show_no_notice(self):
        swift = (APP / 'ios' / 'App' / 'TGNotices.swift').read_text('utf-8')
        kotlin = (APP / 'android' / 'App' / 'TGNotices.kt').read_text('utf-8')
        self.assertIn('guard !store.locked, store.client.windowAccount == nil', swift)
        self.assertIn('store.client.windowAccount == null', kotlin)
        self.assertRegex(kotlin, r'fun receive\(data: Any\?\) \{\n\s+if \(store\.state\.value\.locked \|\| !main\) return')

    def test_links_that_leave_the_app_keep_it_unlocked(self):
        root = (APP / 'android' / 'App' / 'TGRoot.kt').read_text('utf-8')
        self.assertRegex(root, r'store\.expectExternal\(\)\s+systemLinks\.openUri\(uri\)')
        rich = (APP / 'ios' / 'App' / 'TGRootView.swift').read_text('utf-8')
        self.assertRegex(rich, r'OpenURLAction \{ url in\s+'
                               r'if tgIsFolderLink\(url\) \{ store\.folderLink = url\.absoluteString; return \.handled \}\s+'
                               r'if store\.openMiniApp\(url\) \{ return \.handled \}\s+'
                               r'store\.expectExternal\(\)\s+return \.systemAction\(url\)')


class ParityTexts(unittest.TestCase):
    def test_new_texts_are_translated_everywhere(self):
        from tg_ascii_mobile import translations_mobile_40 as translations
        for key in ('Accept', 'This call is no longer active'):
            self.assertIn(key, translations.KEYS)
            for language in translations.ROWS:
                value = translations.values(language)[key]
                self.assertTrue(value and value != key, (language, key))
        self.assertEqual(translations.values('es')['Accept'], 'Contestar')

    def test_the_call_button_is_not_the_polls_answer(self):
        for path in (APP / 'ios' / 'App' / 'TGCallsViews.swift', APP / 'android' / 'App' / 'TGCallsViews.kt'):
            source = path.read_text('utf-8')
            self.assertNotIn('store.t("Answer")', source, path.name)
            self.assertIn('store.t("Accept")', source, path.name)
        web = (ROOT / 'src' / 'tg_ascii_mobile' / 'web' / 'app.js').read_text('utf-8')
        self.assertIn("button(t('Accept'), () => nativeCallAction('accept'), 'primary')", web)
        for source in (web, *(path.read_text('utf-8') for path in (APP / 'ios' / 'App' / 'TGCalls.swift',
                                                                       APP / 'android' / 'App' / 'TGCalls.kt'))):
            self.assertNotRegex(source, r"""t\(["']End call for everyone["']\) \+ ["']\?["']""")

    def test_polls_tab_reads_in_english(self):
        from tg_ascii_mobile import strings
        from tg_ascii import i18n
        strings.install()
        before = i18n.get_language()
        try:
            i18n.set_language('en')
            self.assertEqual(i18n.tr('Encuestas'), 'Polls')
            i18n.set_language('es')
            self.assertEqual(i18n.tr('Encuestas'), 'Encuestas')
            self.assertEqual(i18n.tr('Accept'), 'Contestar')
        finally:
            i18n.set_language(before)

    def test_classic_lists_name_saved_messages_and_use_the_apps_weekdays(self):
        ios = (APP / 'ios' / 'App' / 'TGChatListView.swift').read_text('utf-8')
        android = (APP / 'android' / 'App' / 'TGChatList.kt').read_text('utf-8')
        self.assertIn('TGInlineLabel(store: store, text: chat.isSelf ? store.t("Saved Messages") : chat.name, emoji: chat.nameEmoji, status: chat.emojiStatus)', ios)
        self.assertIn('TGInlineLabel(store, if (chat.isSelf) store.t("Saved Messages") else chat.name, chat.nameEmoji, chat.emojiStatus,', android)
        # 5.1: cached formatters in the app's language (weekday and date alike).
        self.assertIn('formatter.locale = locale', ios)
        self.assertIn('weekday: make("EEE")', ios)
        # 5.0.1: both designs share TGChatTime's cached formatters; the weekday still uses the app's language.
        source = (APP / 'android' / 'App' / 'TGChatList.kt').read_text('utf-8')
        self.assertEqual(re.findall(r'format\("EEE", ([^)]*)\)', source), ['tgDateLocale'])
        modern = (APP / 'android' / 'App' / 'TGModernChatList.kt').read_text('utf-8')
        self.assertIn('fun short(seconds: Long?): String = TGChatTime.short(seconds)', modern)


if __name__ == '__main__':
    unittest.main()
