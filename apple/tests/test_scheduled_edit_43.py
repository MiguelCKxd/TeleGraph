"""4.3 points 32 and 33: a message for later edited from the composer (words, time and a new file) and
Telegram's «Send when online», in the core."""
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace as NS
from unittest import IsolatedAsyncioTestCase, TestCase

from telethon.tl import types

from tg_ascii.outbox import SCHEDULE_WHEN_ONLINE, SCHEDULED_ONLINE_DATE
from tg_ascii_mobile.core import STAGING_FOLDER, Core, scheduled_at

PEER, MESSAGE = 42, 7
STAGED_KEY = 'photo.jpg'
LEFT = ['the list that is left']
LATER = '2999-01-02T03:04'
WORDS = 'Hola'


class Backend:
    def __init__(self):
        self.edits = []

    async def edit_scheduled(self, peer, ident, when, text=None, entities=None, file=None):
        self.edits.append((peer, ident, when, text, entities, file))


class Edits(IsolatedAsyncioTestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.root = Path(self.folder.name)
        (self.root / STAGING_FOLDER).mkdir()
        self.backend = Backend()
        self.core = Core.__new__(Core)
        self.core.root = self.root
        self.core.accounts = NS(current='a', services={'a': NS(backend=self.backend)})

        async def scheduled(peer, thread_root=None):
            return LEFT
        self.core.api_scheduled = scheduled

    def tearDown(self):
        self.folder.cleanup()

    async def test_new_words_keep_the_time(self):
        self.assertEqual(await self.core.api_scheduled_edit(PEER, MESSAGE, LATER, text=WORDS), LEFT)
        peer, ident, when, text, entities, file = self.backend.edits[0]
        self.assertEqual((peer, ident, text, entities, file), (PEER, MESSAGE, WORDS, None, None))
        self.assertGreater(when, datetime.now(timezone.utc))

    async def test_a_new_file_takes_the_place_of_the_old_one_and_leaves_staging(self):
        staged = self.root / STAGING_FOLDER / STAGED_KEY
        staged.write_bytes(b'jpg')
        await self.core.api_scheduled_edit(PEER, MESSAGE, LATER, media=STAGED_KEY)
        self.assertEqual(self.backend.edits[0][5], str(staged.resolve()))
        self.assertEqual(self.backend.edits[0][3], None)  # the words stay as they were
        self.assertFalse(staged.exists())

    async def test_one_waiting_for_the_person_keeps_telegrams_date(self):
        await self.core.api_scheduled_edit(PEER, MESSAGE, SCHEDULE_WHEN_ONLINE, text=WORDS)
        when = self.backend.edits[0][2]
        self.assertEqual(int(when.timestamp()), SCHEDULED_ONLINE_DATE)

    async def test_no_time_or_an_unknown_file_is_refused(self):
        for schedule in (None, ''):
            with self.assertRaises(ValueError):
                await self.core.api_scheduled_edit(PEER, MESSAGE, schedule, text=WORDS)
        with self.assertRaises(ValueError):
            await self.core.api_scheduled_edit(PEER, MESSAGE, LATER, media='../outside')
        self.assertEqual(self.backend.edits, [])


class SendWhenOnline(TestCase):
    def core(self, presence=None):
        core = Core.__new__(Core)
        core.accounts = NS(current='a', services={'a': NS(backend=NS(_presence=presence or {}, client=NS(_self_id=1)))})
        return core

    def chat(self, kind='user', ident=PEER, status=None, **entity):
        return NS(kind=kind, id=ident, entity=NS(status=status, **entity))

    def test_only_a_person_offline_with_a_last_seen(self):
        offline = types.UserStatusOffline(was_online=datetime.now(timezone.utc))
        core = self.core()
        self.assertTrue(core._sends_when_online(self.chat(status=offline)))
        for status in (None, types.UserStatusOnline(expires=datetime.now(timezone.utc)), types.UserStatusRecently()):
            self.assertFalse(core._sends_when_online(self.chat(status=status)))

    def test_never_bots_yourself_or_groups(self):
        offline = types.UserStatusOffline(was_online=datetime.now(timezone.utc))
        core = self.core()
        self.assertFalse(core._sends_when_online(self.chat(status=offline, bot=True)))
        self.assertFalse(core._sends_when_online(self.chat(ident=1, status=offline)))
        self.assertFalse(core._sends_when_online(self.chat(kind='group', status=offline)))

    def test_live_presence_wins_over_the_stored_one(self):
        offline = types.UserStatusOffline(was_online=datetime.now(timezone.utc))
        live = {PEER: types.UserStatusOnline(expires=datetime.now(timezone.utc))}
        self.assertFalse(self.core(live)._sends_when_online(self.chat(status=offline)))

    def test_the_page_keeps_online_apart_from_a_time(self):
        self.assertEqual(scheduled_at(SCHEDULE_WHEN_ONLINE), SCHEDULE_WHEN_ONLINE)
        self.assertIsNone(scheduled_at(None))
        with self.assertRaises(ValueError):
            scheduled_at('2000-01-01T00:00')
