"""4.3 point 22: Telegram's «Guardar en Fotos» (auto-save to the gallery), synchronized with the account, in the
core, its settings and both apps' Settings › Data."""
import asyncio
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase

from telethon.tl import types

from tg_ascii_mobile import auto_save
from tg_ascii_mobile.auto_save import AutoSave, describe, kind_of, media_wanted, to_settings

ROOT = Path(__file__).resolve().parents[1]
MB = 1 << 20
LIMIT = 10 * MB
PRIVATE, GROUP, CHANNEL = 101, -1002, -1003
ACCOUNT = 'account'
MESSAGE, OTHER_MESSAGE = 7, 8
EXPIRY_SECONDS = 60
CONTACT_NAME = 'Ana'
DURATION, WIDTH, HEIGHT = 3, 320, 240


def video(size, *extra):
    document = types.Document(id=1, access_hash=2, file_reference=b'', date=None, mime_type='video/mp4', size=size,
                              dc_id=1, attributes=[types.DocumentAttributeVideo(duration=DURATION, w=WIDTH, h=HEIGHT), *extra])
    return SimpleNamespace(id=MESSAGE, media_kind='video', media=types.MessageMediaDocument(document=document),
                           outgoing=False, protected=False, ttl_period=0)


def photo(ident=MESSAGE, **changes):
    message = SimpleNamespace(id=ident, media_kind='image', media=object(), outgoing=False, protected=False,
                              ttl_period=0)
    message.__dict__.update(changes)
    return message


def settings(photos=True, videos=True, limit=LIMIT):
    return {'photos': photos, 'videos': videos, 'video_max_size': limit}


class WhatIsSaved(TestCase):
    def test_chat_kinds_follow_telegram_groups(self):
        self.assertEqual(kind_of(SimpleNamespace(kind='user')), 'users')
        self.assertEqual(kind_of(SimpleNamespace(kind='bot')), 'users')
        self.assertEqual(kind_of(SimpleNamespace(kind='group')), 'chats')
        self.assertEqual(kind_of(SimpleNamespace(kind='channel')), 'broadcasts')

    def test_photos_and_videos_under_the_limit(self):
        self.assertTrue(media_wanted(settings(), photo()))
        self.assertFalse(media_wanted(settings(photos=False), photo()))
        self.assertTrue(media_wanted(settings(), video(LIMIT)))
        self.assertFalse(media_wanted(settings(), video(LIMIT + 1)))
        self.assertFalse(media_wanted(settings(videos=False), video(MB)))

    def test_never_gifs_or_round_videos(self):
        self.assertFalse(media_wanted(settings(), video(MB, types.DocumentAttributeAnimated())))
        round_video = video(MB)
        round_video.media.document.attributes[0].round_message = True
        self.assertFalse(media_wanted(settings(), round_video))
        self.assertFalse(media_wanted(settings(), SimpleNamespace(media_kind='sticker', media=object())))

    def test_server_answer_with_exceptions(self):
        user = types.User(id=PRIVATE, first_name=CONTACT_NAME)
        result = types.account.AutoSaveSettings(
            users_settings=types.AutoSaveSettings(photos=True, video_max_size=LIMIT),
            chats_settings=types.AutoSaveSettings(),
            broadcasts_settings=types.AutoSaveSettings(videos=True),
            exceptions=[types.AutoSaveException(peer=types.PeerUser(PRIVATE), settings=types.AutoSaveSettings(videos=True))],
            chats=[], users=[user])
        data = describe(result)
        self.assertEqual(data['users'], {'photos': True, 'videos': False, 'video_max_size': LIMIT})
        self.assertFalse(data['chats']['photos'])
        self.assertTrue(data['broadcasts']['videos'])
        self.assertEqual(data['exceptions'], [{'peer': PRIVATE, 'name': CONTACT_NAME, 'photos': False, 'videos': True,
                                               'video_max_size': auto_save.DEFAULT_VIDEO_SIZE}])

    def test_missing_values(self):
        # A video whose size Telegram did not send is never saved; an empty answer saves nothing.
        self.assertFalse(media_wanted(settings(), video(0)))
        self.assertFalse(media_wanted(settings(), SimpleNamespace(media_kind='video', media=None, size=0)))
        empty = describe(types.account.AutoSaveSettings(users_settings=types.AutoSaveSettings(),
                                                        chats_settings=types.AutoSaveSettings(),
                                                        broadcasts_settings=types.AutoSaveSettings(),
                                                        exceptions=[], chats=[], users=[]))
        self.assertEqual(empty['exceptions'], [])
        self.assertFalse(any(empty[kind]['photos'] or empty[kind]['videos'] for kind in auto_save.KINDS))
        self.assertEqual(empty['users']['video_max_size'], auto_save.DEFAULT_VIDEO_SIZE)
        self.assertEqual(to_settings({'photos': None, 'videos': None}).video_max_size, auto_save.DEFAULT_VIDEO_SIZE)

    def test_only_telegram_sizes_are_sent(self):
        sent = to_settings(settings(limit=auto_save.VIDEO_SIZES[2]))
        self.assertTrue(sent.photos)
        self.assertEqual(sent.video_max_size, auto_save.VIDEO_SIZES[2])
        with self.assertRaises(ValueError):
            to_settings(settings(limit=LIMIT + 1))

    def test_a_chat_exception_wins(self):
        saver = AutoSave(SimpleNamespace(loop=None))
        data = {'users': settings(photos=False), 'chats': settings(), 'broadcasts': settings(),
                'exceptions': [{'peer': PRIVATE, **settings()}]}
        self.assertTrue(saver.settings_for(data, PRIVATE, SimpleNamespace(kind='user'))['photos'])
        self.assertFalse(saver.settings_for(data, PRIVATE + 1, SimpleNamespace(kind='user'))['photos'])


class SavesInTheBackground(TestCase):
    def core(self, chat_kind='user', **chat):
        saved = []

        async def media_file(peer, ident, thumbnail):
            return Path(f'/tmp/{peer}-{ident}.jpg')

        def native_open(action, path, done):
            saved.append((action, path))
            done(True)

        core = SimpleNamespace(account=ACCOUNT, locked=False, native_open=native_open, media_file=media_file,
                               chats=[SimpleNamespace(id=PRIVATE, kind=chat_kind, entity=SimpleNamespace(**chat))])
        core.backend = SimpleNamespace(client=None)
        return core, saved

    def run_save(self, core, message, data=None):
        async def go():
            core.loop = asyncio.get_running_loop()
            saver = AutoSave(core)
            saver.cache[ACCOUNT] = (float('inf'), data or {'users': settings(), 'chats': settings(), 'broadcasts': settings(),
                                                            'exceptions': []})
            return await saver.save(ACCOUNT, PRIVATE, message)
        return asyncio.run(go())

    def test_a_new_photo_goes_to_the_gallery(self):
        core, saved = self.core()
        self.assertTrue(self.run_save(core, photo()))
        self.assertEqual(saved, [('save_gallery', f'/tmp/{PRIVATE}-{MESSAGE}.jpg')])

    def test_never_protected_expiring_or_from_a_noforwards_chat(self):
        core, saved = self.core()
        self.assertFalse(self.run_save(core, photo(protected=True)))
        self.assertFalse(self.run_save(core, photo(ttl_period=EXPIRY_SECONDS)))
        core, saved = self.core(noforwards=True)
        self.assertFalse(self.run_save(core, photo()))
        self.assertEqual(saved, [])

    def test_nothing_without_media_chat_or_connection(self):
        core, saved = self.core()
        self.assertFalse(self.run_save(core, photo(media=None)))
        core.chats = []
        self.assertFalse(self.run_save(core, photo()))
        core, saved = self.core()
        core.backend = None
        self.assertFalse(self.run_save(core, photo()))
        core, saved = self.core()
        core.native_open = None
        self.assertFalse(self.run_save(core, photo()))
        self.assertEqual(saved, [])

    def test_only_for_the_active_account_and_when_unlocked(self):
        core, saved = self.core()
        core.account = 'other'
        self.assertFalse(self.run_save(core, photo()))
        core.account, core.locked = ACCOUNT, True
        self.assertFalse(self.run_save(core, photo()))
        self.assertEqual(saved, [])

    def test_off_for_the_chat_kind(self):
        core, saved = self.core()
        data = {'users': settings(photos=False), 'chats': settings(), 'broadcasts': settings(), 'exceptions': []}
        self.assertFalse(self.run_save(core, photo(), data))
        self.assertEqual(saved, [])

    def test_each_message_is_considered_once(self):
        async def go():
            core, saved = self.core()
            core.loop = asyncio.get_running_loop()
            saver = AutoSave(core)
            saver.cache[ACCOUNT] = (float('inf'), {'users': settings(), 'chats': settings(), 'broadcasts': settings(),
                                                   'exceptions': []})
            first = saver.consider(ACCOUNT, PRIVATE, photo())
            again = saver.consider(ACCOUNT, PRIVATE, photo())
            mine = saver.consider(ACCOUNT, PRIVATE, photo(ident=OTHER_MESSAGE, outgoing=True))
            await first
            return again, mine, saved
        again, mine, saved = asyncio.run(go())
        self.assertIsNone(again)
        self.assertIsNone(mine)
        self.assertEqual(len(saved), 1)


class Wiring(TestCase):
    def read(self, path):
        return (ROOT / path).read_text(encoding='utf-8')

    def test_core_saves_new_messages_and_offers_the_settings(self):
        core = self.read('src/tg_ascii_mobile/core.py')
        self.assertIn('self.auto_save.consider(key, peer, message)', core)
        for name in ('api_auto_save', 'api_set_auto_save', 'api_set_auto_save_exception', 'api_clear_auto_save_exceptions'):
            self.assertIn(f'def {name}(', core)
        self.assertIn('self.auto_save.forget(key)', core)
        source = self.read('src/tg_ascii_mobile/auto_save.py')
        for request in ('GetAutoSaveSettingsRequest', 'SaveAutoSaveSettingsRequest', 'DeleteAutoSaveExceptionsRequest'):
            self.assertIn(request, source)

    def test_both_apps_show_it_in_settings_data(self):
        swift = self.read('native/ios/App/TGSettings.swift')
        self.assertIn('return autoSaveSections() + autoDownloadSections() + [', swift)
        self.assertIn('case "as", "ax": return await setAutoSave(parts[0], name, value)', swift)
        self.assertIn('await loadAutoSave()\n            await loadAutoDownload()', self.read('native/ios/App/TGSettingsAccount.swift'))
        kotlin = self.read('native/android/App/TGSettings.kt')
        self.assertIn('autoSaveSections() + autoDownloadSections() + listOf(', kotlin)
        self.assertIn('"as", "ax" -> setAutoSave(', kotlin)
        self.assertIn('TGSettingsTab.DATA -> {\n                loadAutoSave()\n                loadAutoDownload()', self.read('native/android/App/TGSettingsAccount.kt'))
        for path in ('native/ios/App/TGSettingsAutoSave.swift', 'native/android/App/TGSettingsAutoSave.kt'):
            source = self.read(path)
            self.assertIn('a:auto_save_clear', self.read(path.replace('AutoSave', '')) )
            self.assertIn('Delete all exceptions?', source)
