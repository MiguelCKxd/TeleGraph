"""4.3 point 21: exceptions in the settings, as in Telegram: notifications, privacy («Always allow» / «Never
allow»), automatic media download and the chats' own «Guardar en Fotos», in the core and in both apps."""
import asyncio
import json
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase

from telethon.tl import types

from tg_ascii_mobile import auto_save, exceptions
from tg_ascii_mobile.exceptions import AutoDownload, clean_settings, media_of, peer_group, peer_kind, people, read_rules, wanted

ROOT = Path(__file__).resolve().parents[1]
MB = 1 << 20
ACCOUNT, OTHER_ACCOUNT = 'account', 'other'
ANA, BRUNO, CARMEN = 201, 202, 203
GROUP_COUNT = 2
VIDEO_LIMIT = exceptions.DEFAULTS['videos']['max_size']
FILE_LIMIT = exceptions.DEFAULTS['files']['max_size']
BIG_SIZE = 50 * MB
DURATION, WIDTH, HEIGHT = 3, 320, 240
UNKNOWN_SIZE = 3 * MB


def document(size, *attributes, mime='video/mp4'):
    return types.MessageMediaDocument(document=types.Document(
        id=1, access_hash=2, file_reference=b'', date=None, mime_type=mime, size=size, dc_id=1, attributes=list(attributes)))


def message(media, out=False, ident=1):
    return SimpleNamespace(id=ident, media=media, out=out)


def video_attribute(round_message=False):
    return types.DocumentAttributeVideo(duration=DURATION, w=WIDTH, h=HEIGHT, round_message=round_message)


class Backend:
    """Telegram's privacy as the core's backend answers it: one setting kept in memory."""

    def __init__(self, rules):
        self.rules = rules
        self.saved = []

    async def privacy(self, label):
        return self.rules

    async def save_privacy(self, label, base, snapshot, allow=None, deny=None):
        self.saved.append((label, base, list(allow or ()), list(deny or ())))
        rules = [{'Everyone': types.PrivacyValueAllowAll(), 'Contacts only': types.PrivacyValueAllowContacts(),
                  'Nobody': types.PrivacyValueDisallowAll()}[base]]
        if allow:
            rules.append(types.PrivacyValueAllowUsers(users=list(allow)))
        if deny:
            rules.append(types.PrivacyValueDisallowUsers(users=list(deny)))
        self.rules = types.account.PrivacyRules(rules=rules, chats=[], users=self.rules.users)


def privacy(*rules):
    users = [types.User(id=ANA, first_name='Ana'), types.User(id=BRUNO, first_name='Bruno')]
    return types.account.PrivacyRules(rules=list(rules), chats=[], users=users)


def core_with(backend, account=ACCOUNT, root=None):
    return SimpleNamespace(account=account, locked=False, backend=backend, text=str, root=root)


class Privacy(TestCase):
    def test_rules_read_base_people_and_groups(self):
        rule = read_rules(privacy(types.PrivacyValueAllowContacts(), types.PrivacyValueDisallowUsers(users=[BRUNO]),
                                  types.PrivacyValueAllowUsers(users=[ANA, CARMEN]),
                                  types.PrivacyValueAllowChatParticipants(chats=list(range(GROUP_COUNT)))))
        self.assertEqual(rule['base'], 'Contacts only')
        self.assertEqual(rule['deny'], [{'id': BRUNO, 'name': 'Bruno'}])
        # Someone Telegram did not send keeps their id as the name.
        self.assertEqual(rule['allow'], [{'id': ANA, 'name': 'Ana'}, {'id': CARMEN, 'name': str(CARMEN)}])
        self.assertEqual((rule['allow_chats'], rule['deny_chats']), (GROUP_COUNT, 0))

    def test_no_rules_means_nobody(self):
        self.assertEqual(read_rules(None)['base'], 'Nobody')
        self.assertEqual(read_rules(privacy())['allow'], [])

    def test_everyone_wins_over_contacts(self):
        self.assertEqual(read_rules(privacy(types.PrivacyValueAllowAll(), types.PrivacyValueAllowContacts()))['base'], 'Everyone')

    def test_people_are_numbers_once(self):
        self.assertEqual(people(None), [])
        self.assertEqual(people([str(ANA), ANA, BRUNO]), [ANA, BRUNO])
        with self.assertRaises(ValueError):
            people(['ana'])

    def test_saving_follows_telegram(self):
        backend = Backend(privacy(types.PrivacyValueAllowContacts()))
        core = core_with(backend)
        saved = asyncio.run(exceptions.set_privacy_rule(core, 'Last seen and online', 'Contacts only', [ANA], [BRUNO], ACCOUNT))
        self.assertEqual(backend.saved[-1], ('Last seen and online', 'Contacts only', [ANA], [BRUNO]))
        self.assertEqual([person['id'] for person in saved['allow']], [ANA])
        # «Always allow» means nothing when everyone may, «Never allow» nothing when nobody may.
        asyncio.run(exceptions.set_privacy_rule(core, 'Bio', 'Everyone', [ANA], [BRUNO], ACCOUNT))
        self.assertEqual(backend.saved[-1], ('Bio', 'Everyone', [], [BRUNO]))
        asyncio.run(exceptions.set_privacy_rule(core, 'Bio', 'Nobody', [ANA], [BRUNO], ACCOUNT))
        self.assertEqual(backend.saved[-1], ('Bio', 'Nobody', [ANA], []))

    def test_refusals(self):
        core = core_with(Backend(privacy()))
        for key, base, allow, deny in (('Find me by phone', 'Nobody', [], []), ('Unknown', 'Everyone', [], []),
                                       ('Bio', 'Somebody', [], []), ('Bio', 'Contacts only', [ANA], [ANA])):
            with self.subTest(key=key, base=base), self.assertRaises(ValueError):
                asyncio.run(exceptions.set_privacy_rule(core, key, base, allow, deny, ACCOUNT))
        with self.assertRaises(ValueError):
            asyncio.run(exceptions.set_privacy_rule(core, 'Bio', 'Everyone', [], [], OTHER_ACCOUNT))
        self.assertEqual(core.backend.saved, [])

    def test_a_locked_or_signed_out_app_saves_nothing(self):
        for core in (SimpleNamespace(account=ACCOUNT, locked=True, backend=Backend(privacy())),
                     SimpleNamespace(account=ACCOUNT, locked=False, backend=None)):
            with self.assertRaises(ValueError):
                exceptions.check_account(core, ACCOUNT)


class Chats(TestCase):
    def test_kinds_and_groups(self):
        self.assertEqual(peer_kind(types.User(id=ANA)), 'private')
        self.assertEqual(peer_group(types.User(id=ANA, contact=True)), 'contacts')
        self.assertEqual(peer_group(types.User(id=BRUNO)), 'private')
        channel = types.Channel(id=1, title='News', photo=types.ChatPhotoEmpty(), date=None, broadcast=True)
        self.assertEqual(peer_group(channel), 'channels')
        supergroup = types.Channel(id=2, title='Team', photo=types.ChatPhotoEmpty(), date=None, megagroup=True)
        self.assertEqual(peer_group(supergroup), 'groups')
        self.assertEqual(peer_kind(None), 'groups')


class Download(TestCase):
    def test_defaults_fill_what_is_missing_or_wrong(self):
        self.assertEqual(clean_settings(None), exceptions.DEFAULTS)
        self.assertEqual(clean_settings('nonsense'), exceptions.DEFAULTS)
        cleaned = clean_settings({'enabled': 'yes', 'videos': {'groups': True, 'max_size': UNKNOWN_SIZE}, 'files': None})
        self.assertTrue(cleaned['enabled'])
        self.assertTrue(cleaned['videos']['groups'])
        self.assertEqual(cleaned['videos']['max_size'], VIDEO_LIMIT)
        self.assertEqual(cleaned['files'], exceptions.DEFAULTS['files'])

    def test_what_counts_as_media(self):
        self.assertIsNone(media_of(message(None)))
        self.assertIsNone(media_of(SimpleNamespace(id=1)))
        self.assertEqual(media_of(message(types.MessageMediaPhoto(photo=types.PhotoEmpty(id=1)))), ('photos', 0))
        self.assertIsNone(media_of(message(types.MessageMediaPhoto(photo=None))))
        self.assertEqual(media_of(message(document(MB, video_attribute()))), ('videos', MB))
        self.assertEqual(media_of(message(document(MB, mime='application/pdf'))), ('files', MB))
        for skipped in (video_attribute(round_message=True), types.DocumentAttributeAnimated(),
                        types.DocumentAttributeAudio(duration=DURATION, voice=True),
                        types.DocumentAttributeSticker(alt='🙂', stickerset=types.InputStickerSetEmpty())):
            with self.subTest(skipped=type(skipped).__name__):
                self.assertIsNone(media_of(message(document(MB, skipped))))

    def test_wanted_by_chat_and_size(self):
        own = clean_settings(None)
        self.assertTrue(wanted(own, 'channels', 'photos', 0))
        self.assertTrue(wanted(own, 'contacts', 'videos', VIDEO_LIMIT))
        self.assertFalse(wanted(own, 'contacts', 'videos', VIDEO_LIMIT + 1))
        self.assertFalse(wanted(own, 'groups', 'videos', MB))
        self.assertFalse(wanted(own, 'private', 'files', 0))
        self.assertTrue(wanted(own, 'private', 'files', FILE_LIMIT))
        self.assertFalse(wanted(own, 'contacts', None, MB))
        self.assertFalse(wanted({**own, 'enabled': False}, 'contacts', 'photos', 0))

    def test_settings_per_account_on_disk(self):
        with tempfile.TemporaryDirectory() as folder:
            store = AutoDownload(core_with(None, root=folder))
            self.assertEqual(store.settings(ACCOUNT), exceptions.DEFAULTS)
            self.assertEqual(store.settings(None), exceptions.DEFAULTS)
            store.set(ACCOUNT, 'photos', 'channels', False)
            store.set(ACCOUNT, 'videos', 'max_size', BIG_SIZE)
            store.set(ACCOUNT, None, 'enabled', False)
            for media, name, value in (('photos', 'max_size', BIG_SIZE), ('videos', 'max_size', UNKNOWN_SIZE),
                                       ('audio', 'contacts', True), ('photos', 'contacts', 'yes'), (None, 'enabled', None)):
                with self.subTest(media=media, name=name), self.assertRaises(ValueError):
                    store.set(ACCOUNT, media, name, value)
            again = AutoDownload(core_with(None, root=folder))
            self.assertFalse(again.settings(ACCOUNT)['photos']['channels'])
            self.assertEqual(again.settings(ACCOUNT)['videos']['max_size'], BIG_SIZE)
            self.assertFalse(again.settings(ACCOUNT)['enabled'])
            self.assertEqual(again.settings(OTHER_ACCOUNT), exceptions.DEFAULTS)
            self.assertEqual(again.reset(ACCOUNT), exceptions.DEFAULTS)
            again.set(OTHER_ACCOUNT, 'files', 'groups', True)
            again.forget()
            self.assertFalse(again.path.exists())
            self.assertEqual(again.settings(OTHER_ACCOUNT), exceptions.DEFAULTS)

    def test_a_failed_save_keeps_the_previous_settings(self):
        with tempfile.TemporaryDirectory() as folder:
            store = AutoDownload(core_with(None, root=folder))
            store.set(ACCOUNT, 'photos', 'channels', False)
            # A folder where the file should be: writing it fails as on a full or read-only disk.
            store.path.unlink()
            store.path.mkdir()
            with self.assertRaises(ValueError):
                store.set(ACCOUNT, 'photos', 'groups', False)
            self.assertTrue(store.settings(ACCOUNT)['photos']['groups'])
            self.assertFalse(store.settings(ACCOUNT)['photos']['channels'])
            self.assertFalse(store.path.with_suffix('.tmp').exists())
            with self.assertRaises(ValueError):
                store.forget()
            self.assertFalse(store.settings(ACCOUNT)['photos']['channels'])

    def test_a_broken_file_is_ignored(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'mobile' / 'auto-download.json'
            path.parent.mkdir()
            for content in ('{', json.dumps([1, 2]), json.dumps({ACCOUNT: None})):
                with self.subTest(content=content):
                    path.write_text(content, 'utf-8')
                    self.assertEqual(AutoDownload(core_with(None, root=folder)).settings(ACCOUNT), exceptions.DEFAULTS)

    def test_only_new_incoming_media_once(self):
        async def run():
            with tempfile.TemporaryDirectory() as folder:
                store = AutoDownload(core_with(None, root=folder))
                fetched = []

                async def fetch(key, peer, item):
                    fetched.append((key, peer, item.id))
                store.fetch = fetch
                photo = message(types.MessageMediaPhoto(photo=types.PhotoEmpty(id=1)))
                self.assertTrue(store.consider(ACCOUNT, ANA, photo))
                self.assertFalse(store.consider(ACCOUNT, ANA, photo))
                self.assertFalse(store.consider(ACCOUNT, ANA, message(types.MessageMediaPhoto(photo=types.PhotoEmpty(id=1)), out=True, ident=2)))
                self.assertFalse(store.consider(ACCOUNT, ANA, message(None, ident=3)))
                await asyncio.gather(*store.tasks)
                return fetched
        self.assertEqual(asyncio.run(run()), [(ACCOUNT, ANA, 1)])

    def test_nothing_is_fetched_for_another_account(self):
        store = AutoDownload.__new__(AutoDownload)
        store.core = core_with(None, account=OTHER_ACCOUNT)
        self.assertFalse(asyncio.run(store.fetch(ACCOUNT, ANA, message(None))))


class Client:
    """Telegram for removing one «Guardar en Fotos» exception: what was asked, in order."""

    def __init__(self, missing=(), refused=()):
        self.missing, self.refused, self.calls = set(missing), set(refused), []

    async def get_input_entity(self, peer):
        if peer in self.missing:
            raise ValueError(f'No chat {peer}')
        return peer

    async def __call__(self, request):
        name = type(request).__name__
        peer = getattr(request, 'peer', None)
        self.calls.append((name, peer))
        if name == 'SaveAutoSaveSettingsRequest' and peer in self.refused:
            raise ValueError('Refused')
        return True


class AutoSaveStore:
    def __init__(self, peers):
        self.data = {'exceptions': [{'peer': peer, 'name': str(peer), 'photos': True, 'videos': False,
                                     'video_max_size': MB} for peer in peers]}

    async def load(self, account, backend, fresh=False):
        return self.data


def auto_save_core(client, peers):
    core = SimpleNamespace(account=ACCOUNT, backend=SimpleNamespace(client=client), auto_save=AutoSaveStore(peers))
    core.check_active_account = lambda account: exceptions.check_account(SimpleNamespace(
        account=ACCOUNT, locked=False, backend=core.backend), account or ACCOUNT)
    return core


class AutoSaveRemoval(TestCase):
    def test_the_others_are_saved_again(self):
        client = Client()
        asyncio.run(auto_save.remove_exception(auto_save_core(client, [ANA, BRUNO, CARMEN]), BRUNO, ACCOUNT))
        self.assertEqual([name for name, _ in client.calls],
                         ['DeleteAutoSaveExceptionsRequest', 'SaveAutoSaveSettingsRequest', 'SaveAutoSaveSettingsRequest'])
        self.assertEqual([peer for _, peer in client.calls[1:]], [ANA, CARMEN])

    def test_an_unknown_chat_or_a_missing_exception_deletes_nothing(self):
        client = Client(missing=[CARMEN])
        with self.assertRaises(ValueError):
            asyncio.run(auto_save.remove_exception(auto_save_core(client, [ANA, BRUNO, CARMEN]), BRUNO, ACCOUNT))
        self.assertEqual(client.calls, [])
        client = Client()
        asyncio.run(auto_save.remove_exception(auto_save_core(client, [ANA]), BRUNO, ACCOUNT))
        self.assertEqual(client.calls, [])

    def test_a_refused_one_does_not_stop_the_rest(self):
        client = Client(refused=[ANA])
        with self.assertRaises(ValueError) as caught:
            asyncio.run(auto_save.remove_exception(auto_save_core(client, [ANA, BRUNO, CARMEN]), BRUNO, ACCOUNT))
        self.assertIn(str(ANA), str(caught.exception))
        self.assertEqual(client.calls[-1], ('SaveAutoSaveSettingsRequest', CARMEN))

    def test_another_account_changes_nothing(self):
        client = Client()
        with self.assertRaises(ValueError):
            asyncio.run(auto_save.remove_exception(auto_save_core(client, [ANA, BRUNO]), BRUNO, OTHER_ACCOUNT))
        self.assertEqual(client.calls, [])


class Wiring(TestCase):
    def read(self, path):
        return (ROOT / path).read_text('utf-8')

    def test_core_calls(self):
        core = self.read('src/tg_ascii_mobile/core.py')
        for name in ('api_remove_notify_exception', 'api_clear_notify_exceptions', 'api_privacy_rules', 'api_set_privacy_rule',
                     'api_auto_download', 'api_set_auto_download', 'api_reset_auto_download', 'api_remove_auto_save_exception'):
            self.assertIn(f'def {name}(', core)
        self.assertIn('self.auto_download.consider(key, peer, message)', core)
        self.assertIn('self.auto_download.forget(key)', core)
        self.assertIn('core.auto_download.forget()', self.read('src/tg_ascii_mobile/settings_reset.py'))
        self.assertTrue(callable(auto_save.remove_exception))

    def test_both_apps(self):
        swift = self.read('native/ios/App/TGSettingsExceptions.swift')
        kotlin = self.read('native/android/App/TGSettingsExceptions.kt')
        for source in (swift, kotlin):
            for key in ('"pv:', '"axe:', '"a:auto_save_add"', '"a:auto_download_reset"', 'Always allow', 'Never allow'):
                self.assertIn(key, source)
        self.assertIn("'TGSettingsExceptions.swift'", self.read('tools/configure_glass.py'))
        self.assertIn('autoSaveSections() + autoDownloadSections() + [', self.read('native/ios/App/TGSettings.swift'))
        self.assertIn('autoSaveSections() + autoDownloadSections() + listOf(', self.read('native/android/App/TGSettings.kt'))
        for path in ('native/ios/App/TGSettings.swift', 'native/android/App/TGSettings.kt'):
            source = self.read(path)
            for call in ('removeNotifyException', 'clearNotifyExceptions', 'Add exception'):
                self.assertIn(call, source)

    def test_texts_are_translated(self):
        from tg_ascii_mobile import strings, translations_mobile_43a
        for key in translations_mobile_43a.EXCEPTION_KEYS:
            self.assertIn(key, strings.NATIVE_CHAT_KEYS)
        for language, values in translations_mobile_43a.EXCEPTIONS.items():
            with self.subTest(language=language):
                self.assertEqual(len(values), len(translations_mobile_43a.EXCEPTION_KEYS))
                self.assertTrue(all(value.strip() for value in values))
