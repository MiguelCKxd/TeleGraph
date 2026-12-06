import asyncio
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch
from zipfile import ZipFile

from telethon.tl import types as T
from tg_ascii.chat_export import ChatExportError
from tg_ascii_mobile.chat_export import MobileChatExports


class ExportTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.core = MobileChatExports()
        core = self.core
        core.root = Path(folder.name)
        core.locked, core.account, core.stage, core.system = False, 'first', 'ready', 'Android'
        core.backend = SimpleNamespace(client=SimpleNamespace(get_entity=AsyncMock(return_value=T.User(7, first_name='Example'))))
        core.emit, core.native_open = Mock(), Mock()
        self.addCleanup(core.invalidate_exports)

    async def start(self, engine, **options):
        with patch('tg_ascii.chat_export.export_chat', engine):
            view = await self.core.api_export_start(7, 'first', **options)
        return view, self.core.export_job('first', 7, view['id'])

    async def test_routes_options_snapshot_delivery_and_discard(self):
        async def engine(client, peer, destination, **options):
            self.assertIs(client,self.core.backend.client)
            self.assertEqual((peer, options['format'], options['include_media'], options['max_file_bytes']), (7,'json',True,123))
            counts = dict(messages=2,files=1,bytes=6,skipped=3,scope='own')
            options['progress'](dict(phase='messages',**counts))
            with ZipFile(destination,'w') as archive:
                archive.writestr('history.json', '[]')
            return dict(path=str(destination), **counts)

        core = self.core
        self.assertIsNone((await core.api_export_info(7,'first'))['job'])
        first, job = await self.start(engine,format='json',include_media=True,max_file_bytes=123)
        again = await core.api_export_start(7, 'first')
        self.assertEqual(first['id'], again['id'])
        await job['task']
        ready = await core.api_export_status(7,'first',first['id'])
        self.assertEqual((ready['state'],ready['messages'],ready['scope']),('ready',2,'own'))
        self.assertNotIn('path',ready)
        artifact = job['directory'] / 'TeleGraph.zip'
        with ZipFile(artifact) as archive:
            self.assertEqual(archive.read('history.json'), b'[]')
        core.open_file_with_system = AsyncMock(return_value={'opened':True})
        await core.api_export_open(7, 'first', first['id'], 'choose')
        core.open_file_with_system.assert_awaited_once_with(artifact,'choose',release=None)
        await core.api_export_discard(7,'first',first['id'])
        self.assertFalse(artifact.exists())

    async def test_cancel_before_and_during_engine(self):
        for early in (True,False):
            entered = asyncio.Event()
            async def engine(*args, **kwargs):
                entered.set()
                await asyncio.Event().wait()
            view, job = await self.start(engine)
            if not early: await entered.wait()
            cancelled = await self.core.api_export_cancel(7,'first',view['id'])
            self.assertEqual(cancelled['state'],'cancelled')
            self.assertIsNone(job['directory'])
            await self.core.api_export_discard(7,'first',view['id'])

    async def test_ownership_lock_and_limits(self):
        core = self.core
        for options in (dict(format='exe'),dict(include_media=1),dict(max_file_bytes=0),dict(max_file_bytes=2**34)):
            with self.assertRaises(ValueError): await core.api_export_start(7,'first',**options)
        for peer,account in ((7,'other'),(-2000000000001,'first'),(True,'first')):
            with self.assertRaises((ValueError,PermissionError)): await core.api_export_info(peer,account)
        core.locked = True
        with self.assertRaises(PermissionError): await core.api_export_start(7,'first')
        core.locked = False
        view, job = await self.start(AsyncMock(side_effect=ChatExportError('takeout_delay', 120)))
        await job['task']
        self.assertEqual((job['view']['error'],job['view']['retry_after']), ('takeout_delay',120))
        self.assertIsNone(job['directory'])
        with self.assertRaises(LookupError): await core.api_export_status(7,'first','unrelated')
        core.backend = object()
        with self.assertRaises(LookupError): await core.api_export_open(7,'first',view['id'])
        with self.assertRaises(PermissionError): await core.api_export_start(7,'first')

    async def test_apple_share_lifetime_survives_invalidation(self):
        core = self.core
        core.system = 'iOS'
        async def engine(client,peer,path,**options):
            path.write_bytes(b'zip')
            return dict(messages=0,files=0,skipped=0,bytes=0,scope='all')
        view, job = await self.start(engine)
        await job['task']
        folder = job['directory']
        core.open_file_with_system = AsyncMock(return_value={'opened':True})
        await core.api_export_open(7,'first',view['id'])
        release = core.open_file_with_system.await_args.kwargs['release']
        core.invalidate_exports()
        self.assertTrue(folder.is_dir())
        release()
        self.assertFalse(folder.exists())

    def test_mobile_translation_overlay_covers_every_supported_language(self):
        from tg_ascii.i18n import LANGUAGES
        from tg_ascii.translations import CATALOGUES
        from tg_ascii_mobile import strings, translations_mobile
        strings.install()
        for code in set(LANGUAGES) - {'en'}:
            for label in translations_mobile._EXPORT_KEYS:
                catalogue = CATALOGUES['es' if code == 'es-419' else code]
                self.assertTrue(catalogue.get(label), (code,label))
