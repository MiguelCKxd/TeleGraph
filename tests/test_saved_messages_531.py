"""Saved Messages boundaries at the public API, with synthetic accounts only."""
import asyncio
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase
from unittest.mock import patch, AsyncMock

from tg_ascii_mobile.core import Core


class SavedMobile(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.core = Core(self.root, 'Android')
        self.core.loop.close()
        self.core.loop = asyncio.get_running_loop()
        self.core.accounts = SimpleNamespace(current='one', services={
            key: SimpleNamespace(backend=object()) for key in ('one','two')})
        self.core.prefs = SimpleNamespace(values={})

    async def test_tab_label_is_not_the_confirmation_toast(self):
        from tg_ascii import i18n
        from tg_ascii_mobile import strings
        strings.install()
        self.addCleanup(i18n.set_language, i18n.get_language())
        for language, label in [('es', 'Guardados'), ('en', 'Saved'), ('ca', 'Desats')]:
            i18n.set_language(language)
            data = await self.core.api_strings(['Saved', 'Saved.'])
            self.assertEqual(data['Saved'], label)
            self.assertNotEqual(data['Saved'], data['Saved.'])

    async def test_menu_preference_is_per_account_and_per_device(self):
        view = self.core.api_saved_view
        self.assertFalse(await view('one'))
        self.assertTrue(await view('one', True))
        self.core.accounts.current = 'two'
        self.assertFalse(await view('two'))
        with self.assertRaises(ValueError):
            await view('one', False)
        self.core.accounts.current = 'one'
        self.assertTrue(await view('one'))
        with self.assertRaises(ValueError):
            await view('one', 'false')
        self.assertFalse(await view('one',False))
        self.assertFalse(await view('one'))

    async def test_reused_registry_slot_does_not_inherit_the_previous_view(self):
        self.core.accounts.identities = {'one': 101}
        await self.core.api_saved_view('one', True)
        self.core.accounts.identities['one'] = 202
        self.assertFalse(await self.core.api_saved_view('one'))

    async def test_redacted_message_does_not_regain_raw_tags(self):
        page = dict(me=101, premium=True,next=0,messages=[
            dict(message=SimpleNamespace(_uneditable=True),saved_tags=['⭐'],legacy_reactions=True)])
        with patch('tg_ascii.saved_dialogs.saved_history',return_value=page):
            with patch.object(self.core,'message_json',return_value={'text':'unavailable'}):
                got = await self.core.api_saved_history('one')
        self.assertEqual(got['messages'],[{'text':'unavailable'}])

    async def test_late_response_after_switch_lock_or_reconnect(self):
        for event in ('switch','lock','replace'):
            self.core.accounts.current = 'one'
            self.core.locked = False
            async def delayed(backend, **kwargs):
                await asyncio.sleep(0)
                if event == 'switch':
                    self.core.accounts.current = 'two'
                elif event == 'lock':
                    self.core.locked = True
                else:
                    self.core.accounts.services['one'].backend = object()
                return {'dialogs':[dict(name='private',preview='private')]}
            with patch('tg_ascii.saved_dialogs.saved_dialogs',delayed):
                with self.assertRaisesRegex(ValueError, 'account'):
                    await self.core.api_saved_dialogs('one')

    async def test_mismatched_account_never_writes(self):
        write = AsyncMock()
        with patch('tg_ascii.saved_dialogs.saved_tag',write):
            with self.assertRaises(ValueError):
                await self.core.api_saved_tag('two', 1, '⭐', True)
            self.core.locked = True
            with self.assertRaises(ValueError):
                await self.core.api_saved_tag('one', 1, '⭐', True)
            self.core.locked = False
            self.core.accounts.services.clear()
            with self.assertRaises(ValueError):
                await self.core.api_saved_tag('one', 1, '⭐', True)
        write.assert_not_called()

    async def test_active_stream_only(self):
        queue = asyncio.Queue()
        self.core.subscribers.add(queue)
        self.core.on_change('two','saved_changed',None)
        self.assertTrue(queue.empty())
        self.core.on_change('one','saved_changed',None)
        self.assertEqual(json.loads(queue.get_nowait()),{'account':'one','type':'saved_changed','data':{}})
        self.core.locked = True
        self.core.on_change('one','saved_changed',None)
        self.assertTrue(queue.empty())

    async def test_filtered_page_does_not_replace_chronology(self):
        self.core.histories[100] = ['prior']
        self.core.open_peer = 100
        page = dict(me=100, premium=True,next=12,messages=[
            dict(message='new',saved_tags=['9007199254740993','⭐'],legacy_reactions=False)])
        with patch('tg_ascii.saved_dialogs.saved_history',return_value=page) as history:
            with patch.object(self.core,'message_json',return_value={'text':'test'}):
                got = await self.core.api_saved_history('one',peer=-20,offset=45,query='test',tags=['⭐'])
            history.assert_awaited_once_with(self.core.backend,peer=-20,offset=45,query='test',tags=['⭐'])
        self.assertEqual(got['messages'][0]['saved_tags'],['9007199254740993','⭐'])
        self.assertEqual(got['next'],12)
        self.assertEqual(self.core.open_peer,100)
        self.assertEqual(self.core.histories[100],['prior'])
