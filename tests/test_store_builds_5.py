"""Phase 5b: what only the App Store and Google Play builds change (PENDIENTES-4.0.md 1.1, 2.1, 2.2).

Synthetic accounts and messages only. Every other build must behave as before.
"""
import asyncio
from datetime import datetime, timezone
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import AsyncMock, patch
import xml.dom.minidom

from telethon import types

from tg_ascii.backend import Chat, Message
from tg_ascii_mobile import store_restrictions
from tg_ascii_mobile.news import MobileNews
from tg_ascii_mobile.watch_news import watch_news_request

ROOT = Path(__file__).resolve().parents[1]
WATCH = ROOT / 'watch' / 'python'
sys.path.insert(0, str(ROOT / 'tools' / 'android'))
from play_config import KEEP_ALIVE_SUBTYPE, keep_alive_service, keep_alive_source  # noqa: E402

IOS = types.RestrictionReason('ios', 'porn', 'Not available on iOS.')
ALL = types.RestrictionReason('all', 'terms', 'Blocked everywhere.')
ANDROID = types.RestrictionReason('android', 'porn', 'Not available on Android.')


def read(path):
    return path.read_text(encoding='utf-8')


def appstore():
    return patch.object(store_restrictions, 'STORE', 'appstore')


def message(**extra):
    values = dict(id=7, sender='Ana', text='[File] photo.jpg\nHello', time='12:00', media=object(), media_kind='image',
                  filename='photo.jpg', size=120, custom_emojis=((5, '🙂'),), raw_text='Hello', entities=(object(),),
                  webpage=object(), reply_markup=object(), grouped_id=3)
    values.update(extra)
    return Message(**values)


def app_config(*reasons):
    entries = [types.JsonObjectValue('reactions_user_max_default', types.JsonNumber(1))]
    if reasons:
        entries.append(types.JsonObjectValue('ignore_restriction_reasons',
                                             types.JsonArray([types.JsonString(r) for r in reasons])))
    return types.help.AppConfig(hash=1, config=types.JsonObject(entries))


class RestrictionRules(unittest.TestCase):
    def test_other_builds_show_everything(self):
        self.assertIsNone(store_restrictions.STORE)
        self.assertFalse(store_restrictions.active())
        self.assertIsNone(store_restrictions.restriction(SimpleNamespace(restriction_reason=[IOS, ALL])))
        self.assertFalse((ROOT / 'src' / 'tg_ascii_mobile' / '_store.py').exists(),
                         'The App Store marker is written only into the iOS build by tools/patch_ids.py')

    def test_ios_and_all_apply_and_other_platforms_do_not(self):
        with appstore():
            self.assertEqual(store_restrictions.restriction(SimpleNamespace(restriction_reason=[ANDROID, IOS])),
                             'Not available on iOS.')
            self.assertEqual(store_restrictions.restriction(None, SimpleNamespace(restriction_reason=[ALL])),
                             'Blocked everywhere.')
            self.assertIsNone(store_restrictions.restriction(SimpleNamespace(restriction_reason=[ANDROID])))
            self.assertIsNone(store_restrictions.restriction(SimpleNamespace(restriction_reason=None), None))
            self.assertEqual(store_restrictions.restriction(
                SimpleNamespace(restriction_reason=[types.RestrictionReason('ios', 'other', '')])), '')

    def test_ignore_restriction_reasons_from_app_config(self):
        raw = app_config('porn')
        self.assertEqual(store_restrictions.ignored_reasons(raw), {'porn'})
        from tg_ascii.advanced_messaging import config_values
        self.assertEqual(store_restrictions.ignored_reasons(config_values(raw)), {'porn'})
        self.assertEqual(store_restrictions.ignored_reasons(app_config()), set())
        self.assertEqual(store_restrictions.ignored_reasons({}), set())
        self.assertEqual(store_restrictions.ignored_reasons({'ignore_restriction_reasons': 'porn'}), set())
        with appstore():
            item = SimpleNamespace(restriction_reason=[IOS, ALL])
            self.assertEqual(store_restrictions.restriction(item, ignored={'porn'}), 'Blocked everywhere.')
            self.assertIsNone(store_restrictions.restriction(item, ignored={'porn', 'terms'}))

    def test_hidden_message_keeps_only_telegrams_text(self):
        hidden = store_restrictions.hide(message(), 'Not available on iOS.')
        self.assertTrue(hidden._uneditable)
        self.assertEqual((hidden.text, hidden.raw_text), ('Not available on iOS.',) * 2)
        self.assertEqual((hidden.media, hidden.media_kind, hidden.filename, hidden.size), (None, '', '', 0))
        self.assertEqual((hidden.custom_emojis, hidden.entities, hidden.webpage, hidden.reply_markup, hidden.grouped_id),
                         ((), (), None, None, None))
        self.assertEqual((hidden.id, hidden.sender, hidden.time), (7, 'Ana', '12:00'))

    def test_the_backend_conversion_hides_restricted_messages_only_in_the_app_store_build(self):
        class Backend:
            def message(self, msg):
                return message(id=msg.id)

        def raw(ident, reasons=(), chat=None):
            return SimpleNamespace(id=ident, restriction_reason=list(reasons), chat=chat)

        store_restrictions.install(Backend, lambda: 'Unavailable')
        self.assertFalse(getattr(Backend, '_store_restrictions', False))
        self.assertEqual(Backend().message(raw(1, [IOS])).text, '[File] photo.jpg\nHello')
        with appstore():
            store_restrictions.install(Backend, lambda: 'Unavailable')
            backend = Backend()
            self.assertEqual(backend.message(raw(1, [IOS])).text, 'Not available on iOS.')
            self.assertEqual(backend.message(raw(2, chat=SimpleNamespace(restriction_reason=[ALL]))).text, 'Blocked everywhere.')
            self.assertEqual(backend.message(raw(3, [types.RestrictionReason('ios', 'x', '')])).text, 'Unavailable')
            self.assertEqual(backend.message(raw(4, [ANDROID])).text, '[File] photo.jpg\nHello')
            backend._capability_config = {'ignore_restriction_reasons': [types.JsonString('porn')]}
            self.assertEqual(backend.message(raw(5, [IOS])).media_kind, 'image')
            wrapped = Backend.message
            store_restrictions.install(Backend, lambda: 'Unavailable')
            self.assertIs(Backend.message, wrapped)


class PhoneCore(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        from tg_ascii_mobile.core import Core
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.core = Core(Path(folder.name), 'iOS')
        self.core.loop.close()
        self.core.loop = asyncio.get_running_loop()
        self.backend = SimpleNamespace()
        self.core.accounts = SimpleNamespace(current='fixture', services={'fixture': SimpleNamespace(backend=self.backend)})
        self.core.previews[5] = {'text': 'Explicit text', 'out': True, 'date': 99, 'emojis': [['1', '🙂']]}
        self.chat = Chat(5, 'Restricted channel', kind='channel', entity=SimpleNamespace(restriction_reason=[IOS]))

    def test_other_builds_keep_the_preview(self):
        self.assertEqual(self.core.chat_json(self.chat)['preview'], 'Explicit text')
        self.assertIsNone(self.core.restriction(self.chat.entity))

    def test_app_store_build_shows_telegrams_text_in_the_list(self):
        with appstore():
            row = self.core.chat_json(self.chat)
            self.assertEqual((row['preview'], row['out'], row['emojis'], row['date']),
                             ('Not available on iOS.', False, [], 99))
            self.assertEqual(row['name'], 'Restricted channel')
            self.backend._capability_config = {'ignore_restriction_reasons': ['porn']}
            self.assertEqual(self.core.chat_json(self.chat)['preview'], 'Explicit text')

    async def test_app_store_build_reads_the_ignore_list_after_login(self):
        self.backend.app_config = AsyncMock(side_effect=OSError('offline'))
        await self.core.load_restriction_config(self.backend)
        self.backend.app_config.assert_awaited_once()
        source = read(ROOT / 'src' / 'tg_ascii_mobile' / 'core.py')
        self.assertIn("store_restrictions.install(TelegramBackend, lambda: tr('No disponible'))", source)
        self.assertIn('self.loop.create_task(self.load_restriction_config(self.backend))', source)


class NewsFixture(MobileNews):
    account = 'one'
    stage = 'ready'
    locked = False
    in_background = False
    _push_generation = 1
    text = staticmethod(str)


class News(unittest.IsolatedAsyncioTestCase):
    ROWS = [{'peer': -1001, 'id': 1, 'channel': 'Open', 'text': 'Visible', 'media': ''},
            {'peer': -1002, 'id': 2, 'channel': 'Closed', 'text': 'Explicit', 'media': 'photo',
             'restrictions': [['ios', 'porn', 'Not available on iOS.']]}]

    def setUp(self):
        self.core = NewsFixture()
        self.core.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.core.backend = SimpleNamespace(client=object())
        self.page = AsyncMock(side_effect=lambda *args, **_kwargs: {'status': 'ok', 'rows': [dict(row) for row in self.ROWS],
                                                         'sponsored': []})
        self.enterContext(patch('tg_ascii.news_feed.news_page', self.page))

    async def test_phone_feed(self):
        rows = (await self.core.api_news_page('one', 'added'))['rows']
        self.assertEqual([row['id'] for row in rows], [1, 2])
        self.assertTrue(all('restrictions' not in row for row in rows))
        with appstore():
            self.assertEqual([row['id'] for row in (await self.core.api_news_page('one', 'added'))['rows']], [1])
            self.core.backend._capability_config = {'ignore_restriction_reasons': ['porn']}
            self.assertEqual([row['id'] for row in (await self.core.api_news_page('one', 'added'))['rows']], [1, 2])

    async def test_watch_feed(self):
        async def request(visit):
            body = {'op': 'news', 'visit': visit, 'section': 'added'}
            return (await watch_news_request(SimpleNamespace(), AsyncMock(), 'one', body))['rows']

        with patch('tg_ascii.news_feed.news_page', AsyncMock(side_effect=lambda *a, **k: {
                'status': 'ok', 'rows': [dict(row) for row in self.ROWS], 'more': False, 'cursor': None,
                'sponsored': [], 'ad_policy': {}})):
            rows = await request('a')
            self.assertEqual([row['id'] for row in rows], [1, 2])
            self.assertTrue(all('restrictions' not in row for row in rows))
            with appstore():
                self.assertEqual([row['id'] for row in await request('b')], [1])


class StandaloneAppleWatch(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.enterContext(patch.object(sys, 'path', [str(WATCH), *sys.path]))
        # The build copies store_restrictions.py into tgwatch (tools/add_watch_target.py).
        self.enterContext(patch.dict(sys.modules, {'tgwatch.store_restrictions': store_restrictions}))
        import tgwatch
        self.watch = tgwatch
        self.enterContext(patch.object(tgwatch, '_ignored_restrictions', None))

    def raw(self, reasons=()):
        return types.Message(id=1, peer_id=types.PeerChannel(10), date=datetime.fromtimestamp(1, timezone.utc),
                             message='Explicit', restriction_reason=list(reasons) or None)

    async def test_messages_and_chat_previews(self):
        plain, restricted = self.raw(), self.raw([IOS])
        dialog = SimpleNamespace(entity=SimpleNamespace(restriction_reason=[ALL]), message=plain)
        self.assertEqual(self.watch._text(restricted), 'Explicit')
        self.assertEqual(self.watch._chat_preview(dialog), 'Explicit')
        with appstore():
            self.assertEqual(self.watch._text(restricted), 'Not available on iOS.')
            self.assertEqual(self.watch._text(plain), 'Explicit')
            self.assertEqual(self.watch._chat_preview(dialog), 'Blocked everywhere.')
            client = AsyncMock(return_value=app_config('porn'))
            await self.watch._load_restrictions(client)
            await self.watch._load_restrictions(client)
            client.assert_awaited_once()
            self.assertEqual(self.watch._text(restricted), 'Explicit')
            with patch.dict('os.environ', {'TGWATCH_LANGUAGE': 'es'}):
                self.assertEqual(self.watch._restricted(SimpleNamespace(
                    restriction_reason=[types.RestrictionReason('all', 'x', '')])), 'No disponible')


class PlayManifest(unittest.TestCase):
    MANIFEST = ('<manifest xmlns:android="http://schemas.android.com/apk/res/android">\n'
                '    <uses-permission android:name="android.permission.FOREGROUND_SERVICE_REMOTE_MESSAGING" />\n'
                '    <application>\n'
                '        <service android:name="org.tgas.keepalive.KeepAliveService" android:exported="false"'
                ' android:foregroundServiceType="remoteMessaging" />\n'
                '        <service android:name="org.tgas.calls.CallMediaService" android:exported="false"'
                ' android:foregroundServiceType="phoneCall|microphone|mediaPlayback|camera" />\n'
                '    </application>\n</manifest>\n')

    def service(self, text):
        return re.search(r'<service android:name="org\.tgas\.keepalive\.KeepAliveService"[^>]*>', text).group(0)

    def test_google_play_declares_special_use_and_others_remote_messaging(self):
        play = keep_alive_service(self.MANIFEST, True)
        xml.dom.minidom.parseString(play)
        self.assertIn('foregroundServiceType="specialUse"', self.service(play))
        self.assertIn('"android.permission.FOREGROUND_SERVICE_SPECIAL_USE"', play)
        self.assertNotIn('REMOTE_MESSAGING', play)
        self.assertIn(f'android:name="android.app.PROPERTY_SPECIAL_USE_FGS_SUBTYPE"\n            android:value="{KEEP_ALIVE_SUBTYPE}"', play)
        self.assertEqual(play.count('KeepAliveService'), 1)
        self.assertIn('CallMediaService" android:exported="false" android:foregroundServiceType="phoneCall|', play)
        self.assertEqual(keep_alive_service(play, True), play)
        # The Gradle project is reused: the next build for GitHub and Telegram goes back.
        back = keep_alive_service(play, False)
        xml.dom.minidom.parseString(back)
        self.assertIn('foregroundServiceType="remoteMessaging" />', self.service(back))
        self.assertNotIn('SPECIAL_USE', back)
        self.assertEqual(back.count('FOREGROUND_SERVICE_REMOTE_MESSAGING'), 1)
        self.assertEqual(keep_alive_service(back, False), back)
        self.assertNotRegex(KEEP_ALIVE_SUBTYPE, r'[<>&"]')

    def test_the_service_starts_with_its_declared_type(self):
        java = read(ROOT / 'tools' / 'android' / 'KeepAliveService.java')
        self.assertIn('getServiceInfo(new ComponentName(this, KeepAliveService.class), 0)', java)
        self.assertIn('.getForegroundServiceType();', java)
        self.assertIn('startForeground(1, notification, type);', java)

    def test_service_lookup_failure_keeps_the_type_of_each_build(self):
        java = read(ROOT / 'tools' / 'android' / 'KeepAliveService.java')
        self.assertIn('int type = ServiceInfo.FOREGROUND_SERVICE_TYPE_REMOTE_MESSAGING;', java)
        self.assertEqual(keep_alive_source(java, False), java)
        play = keep_alive_source(java, True)
        self.assertIn('int type = ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE;', play)
        self.assertNotIn('FOREGROUND_SERVICE_TYPE_REMOTE_MESSAGING', play)
        self.assertIn("keep_alive_source(source, STORE == 'play')", read(ROOT / 'tools' / 'patch_ids.py'))


class StoreBuildScripts(unittest.TestCase):
    def test_patch_ids_accepts_each_store_only_where_it_applies(self):
        source = read(ROOT / 'tools' / 'patch_ids.py')
        self.assertIn("STORE = os.environ.get('TELEGRAPH_STORE', '')", source)
        self.assertIn("(STORE == 'appstore' and platform == 'ios' and APP == 'tg_ascii_mobile')", source)
        self.assertIn("(STORE == 'play' and platform == 'android' and not LEGACY_WEAR)", source)
        self.assertIn("if STORE == 'play' and WATCH:\n    # Google Play", source)
        self.assertIn('VERSION_CODE += 100_000_000', source)
        self.assertIn("text = keep_alive_service(text, STORE == 'play')", source)
        self.assertNotIn("'android.permission.FOREGROUND_SERVICE_REMOTE_MESSAGING',", source)
        self.assertIn("marker.write_text(\"STORE = 'appstore'\\n\")", source)
        self.assertIn('marker.unlink(missing_ok=True)', source)

    def test_patch_ids_refuses_a_store_on_the_wrong_platform(self):
        import subprocess
        for platform, app, store in (('android', 'tg_ascii_mobile', 'appstore'), ('ios', 'tg_ascii_mobile', 'play'),
                                     ('android', 'tg_ascii_mobile', 'amazon')):
            with self.subTest(store=store):
                done = subprocess.run([sys.executable, str(ROOT / 'tools' / 'patch_ids.py'), platform, app],
                                      env={'TELEGRAPH_STORE': store, 'PATH': '/usr/bin:/bin'},
                                      capture_output=True, text=True, timeout=60)
                self.assertNotEqual(done.returncode, 0)
                self.assertIn('TELEGRAPH_STORE', done.stderr)
        done = subprocess.run([sys.executable, str(ROOT / 'tools' / 'patch_ids.py'), 'android', 'tg_ascii_watch'],
                              env={'TELEGRAPH_STORE': 'play', 'WEAR_LEGACY': '1', 'PATH': '/usr/bin:/bin'},
                              capture_output=True, text=True, timeout=60)
        self.assertIn('TELEGRAPH_STORE', done.stderr)

    def test_the_watch_gets_the_filter_and_the_same_marker(self):
        source = read(ROOT / 'tools' / 'add_watch_target.py')
        self.assertIn("'opus_mux.py', 'store_restrictions.py'", source)
        self.assertIn("shutil.copy2(iphone_app / 'tg_ascii_mobile' / '_store.py', target / 'app' / 'tgwatch' / '_store.py')",
                      source)

    def test_app_store_archive_checks_the_marker_and_has_its_own_name(self):
        script = read(ROOT / 'tools' / 'archive_ios.sh')
        self.assertIn('if [[ "$store" == appstore && $marked != 2 || -z "$store" && $marked != 0 ]]; then', script)
        self.assertIn('unzip -p "$watch/app.zip" tgwatch/store_restrictions.py', script)
        self.assertIn('TeleGraph-iOS-$version-$build${store:+-$store}.xcarchive', script)

    def test_google_play_bundles_change_nothing_in_the_published_apks(self):
        script = read(ROOT / 'tools' / 'package_android.sh')
        self.assertIn("if [[ $make_bundle == --aab ]]; then\n  export TELEGRAPH_STORE=play\nelse\n  export TELEGRAPH_STORE=\nfi",
                      script)
        self.assertIn('${WEAR_LEGACY:-0} == 1', script)
        self.assertIn('if [[ $make_bundle != --aab ]]; then\n  mv -f "$working/signed.apk" "$out"', script)
        self.assertLess(script.index('export TELEGRAPH_STORE=play'), script.index('tools/build.sh android'))

    def test_the_phone_bundle_is_checked_against_the_symbols_kept_before_it(self):
        script = read(ROOT / 'tools' / 'package_android.sh')
        self.assertIn('check_native_symbols.py "$unsigned_bundle" "$working/symbols.zip"', script)
        self.assertLess(script.index('install -m 600 "$symbols" "$working/symbols.zip"'),
                        script.index('briefcase package android -a "$app" -p aab'))


class StoreListings(unittest.TestCase):
    """docs/fichas-4.0.md: what goes into App Store Connect and Play Console fits their fields."""

    @classmethod
    def setUpClass(cls):
        cls.text = read(ROOT / 'docs' / 'fichas-4.0.md')

    def field(self, store, name):
        part = self.text.split('## App Store')[1].split('## Google Play')[0] if store == 'apple' \
            else self.text.split('## Google Play')[1]
        return re.search(r'^\| %s \| (.+?) \|$' % re.escape(name), part, re.M).group(1)

    def section(self, title):
        return self.text.split('### %s\n' % title)[1].split('\n#')[0].strip()

    def test_app_store_fields_fit(self):
        self.assertLessEqual(len(self.field('apple', 'Nombre')), 30)
        self.assertLessEqual(len(self.field('apple', 'Subtítulo')), 30)
        self.assertLessEqual(len(self.section('Texto promocional')), 170)
        self.assertLessEqual(len(self.section('Descripción')), 4000)
        self.assertLessEqual(len(self.section('Novedades de la 4.0')), 4000)
        keywords = self.field('apple', 'Palabras clave')
        self.assertLessEqual(len(keywords), 100)
        self.assertNotIn(' ', keywords)  # commas only: spaces waste the 100 characters

    def test_google_play_fields_fit(self):
        self.assertLessEqual(len(self.field('google', 'Nombre')), 30)
        self.assertLessEqual(len(self.section('Descripción breve')), 80)
        self.assertLessEqual(len(self.section('Descripción completa')), 4000)

    def test_names_and_keywords_leave_telegram_out_and_descriptions_say_it_is_unofficial(self):
        # Apple 2.3.7 and Telegram's API terms: another brand is not a name or a keyword, and the app says it is independent.
        for value in (self.field('apple', 'Nombre'), self.field('apple', 'Subtítulo'), self.field('apple', 'Palabras clave'),
                      self.field('google', 'Nombre'), self.section('Descripción breve')):
            self.assertNotIn('telegram', value.lower())
        for title in ('Descripción', 'Descripción completa'):
            self.assertIn('no está afiliada a Telegram', self.section(title))


if __name__ == '__main__':
    unittest.main()
