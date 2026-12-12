"""Preserve a negative contact relationship and hide an unknown one."""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock

from tg_ascii_mobile.core import Core
from tools.native_preview import PreviewCore


class ContactCardTests(IsolatedAsyncioTestCase):
    async def test_profile_preserves_true_false_and_missing(self):
        with TemporaryDirectory() as folder:
            core = Core(Path(folder), 'iOS')
            self.addCleanup(core.loop.close)
            backend = SimpleNamespace(profile=AsyncMock())
            core.accounts = SimpleNamespace(current='account', services={'account': SimpleNamespace(backend=backend)})
            for peer, mutual in enumerate((True, False, None), 1):
                data = {'name': 'Alice', 'kind': 'user', 'contact': True}
                if mutual is not None:
                    data['mutual_contact'] = mutual
                backend.profile.return_value = data
                with self.subTest(mutual=mutual):
                    self.assertIs((await core.api_profile(peer))['mutual_contact'], mutual)

    async def test_preview_removes_the_row_after_deleting_a_contact(self):
        core = PreviewCore('test')
        core.account, core.stage = 'account', 'ready'
        for peer, expected in ((201, True), (202, False), (900, None), (-1001000000301, None), (-1001000000302, None)):
            with self.subTest(peer=peer):
                self.assertIs((await core.call('profile', {'peer': peer}))['mutual_contact'], expected)
        await core.call('delete_contact', {'peer': 201})
        self.assertIsNone((await core.call('profile', {'peer': 201}))['mutual_contact'])

    def test_both_messages_are_translated_in_every_app_language(self):
        from tg_ascii import i18n
        from tg_ascii_mobile import strings

        yes, no = 'Te tiene en sus contactos', 'No te tiene en sus contactos'
        strings.install()
        self.addCleanup(i18n.set_language, i18n.get_language())
        for language in i18n.LANGUAGES:
            with self.subTest(language=language):
                i18n.set_language(language)
                messages = (i18n.tr(yes), i18n.tr(no))
                self.assertNotEqual(*messages)
                if language == 'en':
                    self.assertEqual(messages, ('Has you in their contacts', 'Does not have you in their contacts'))
                elif language == 'es':
                    self.assertEqual(messages, (yes, no))
                else:
                    self.assertNotIn(strings.MOBILE[yes], messages)
                    self.assertNotIn(strings.MOBILE[no], messages)
