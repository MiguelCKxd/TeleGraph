"""Cloud theme acknowledgements and retries without account or network access."""
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, Mock

from telethon import functions, types
from telethon.extensions import BinaryReader
from tg_ascii.customization_sync import SyncedCustomization
from tg_ascii_mobile.core import Core

A = functions.account


def decoded(tl):
    with BinaryReader(bytes(tl)) as reader:
        return reader.tgread_object()


class ThemeLibraryTests(IsolatedAsyncioTestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.core = Core(Path(temp.name), 'iOS')
        self.core.loop.close()
        self.backend = SyncedCustomization()
        self.backend.client = AsyncMock(side_effect=self.telegram)
        self.core.accounts = SimpleNamespace(current='a', services={'a': SimpleNamespace(backend=self.backend)})
        self.core.emit = Mock()
        self.core.publish_wear_appearance = Mock()
        self.core._remote_background = AsyncMock(return_value={})
        self.settings = dict(colors=['#000000', '#A256BF', '#0063FF'], intensity=-47, rotation=0,
                             accent='#007AFF', outbox='#007AFF', pattern='83-d1',
                             outgoing=['#A256BF', '#7154E3', '#007AFF'], animated=False)
        doc = types.Document(3, 4, b'', datetime.now(timezone.utc), 'application/x-tgwallpattern', 321, 2, [])
        self.pattern = types.WallPaper(83, 84, 'flowers', doc, pattern=True)
        self.core._wallpaper_catalog = (self.backend, {'83-d1': self.pattern})
        self.library = []
        self.saved = None
        self.answers = []
        self.install = True
        self.library_state = 'present'

    async def telegram(self, request):
        request = decoded(request)
        self.answers.append(request)
        if isinstance(request, A.GetChatThemesRequest):
            return SimpleNamespace(themes=[])
        if isinstance(request, (A.CreateThemeRequest, A.UpdateThemeRequest)):
            item = request.settings[0]
            wall = decoded(self.pattern)
            wall.settings = item.wallpaper_settings
            settings = types.ThemeSettings(item.base_theme, item.accent_color, item.message_colors_animated,
                item.outbox_accent_color, item.message_colors, wall)
            self.saved = decoded(types.Theme(123, 456, 'negro', request.title, creator=True, settings=[settings]))
            return self.saved
        if isinstance(request, A.SaveThemeRequest):
            self.assertFalse(request.unsave)
            self.assertEqual(request.theme.id, 123)
            return False
        if isinstance(request, A.GetThemesRequest):
            self.assertEqual(request.hash, 0)
            if self.library_state == 'switch':
                self.core.accounts.current = 'b'
            if self.library_state == 'timeout':
                raise TimeoutError()
            item = decoded(self.saved)
            item.access_hash = 789
            if self.library_state == 'other':
                item.id += 1
            if self.library_state == 'conflict':
                item.settings[0].wallpaper.settings.intensity = 5
            if self.library_state == 'light':
                item.settings[0].base_theme = types.BaseThemeDay()
            return decoded(types.account.Themes(98, [] if self.library_state == 'missing' else [item]))
        if isinstance(request, A.InstallThemeRequest):
            self.assertEqual(request.theme.access_hash, 789)
            self.assertTrue(request.dark)
            if isinstance(self.install, Exception):
                raise self.install
            return self.install
        self.fail(type(request).__name__)

    async def save(self):
        return await self.core.api_save_chat_theme('a', '', 'Negro', True, self.settings)

    async def test_ios_pattern_black_zero_and_unanimated_three_stop_gradient_round_trip(self):
        result = await self.save()
        self.assertEqual(list(map(type, self.answers)), [A.CreateThemeRequest, A.SaveThemeRequest,
                                                          A.GetThemesRequest, A.InstallThemeRequest])
        item = self.answers[0].settings[0]
        self.assertEqual(self.answers[2].format, 'ios')
        self.assertEqual(item.wallpaper_settings.background_color, 0)
        self.assertEqual(item.wallpaper_settings.rotation, 0)
        self.assertEqual(item.wallpaper_settings.intensity, -47)
        self.assertEqual(item.message_colors, [0xA256BF, 0x7154E3, 0x007AFF])
        self.assertFalse(item.message_colors_animated)
        self.assertEqual(item.accent_color, 0x007AFF)
        installed = result['chat_themes']['all']['dark']
        self.assertEqual(installed['name'], 'Negro')
        self.assertEqual(installed['pattern'], '83')
        self.assertEqual(installed['intensity'], -47)
        self.assertFalse(installed['animated'])
        self.assertEqual(installed['outgoing'], [color.lower() for color in self.settings['outgoing']])

    async def test_no_false_success_on_absent_stale_or_conflicting_theme(self):
        for state in ('missing', 'other', 'conflict', 'light', 'timeout'):
            self.library_state = state
            with self.subTest(state=state), self.assertRaises(TimeoutError if state == 'timeout' else ValueError):
                await self.save()
            self.assertEqual(self.core.saved_chat_themes('a'), {})
        self.assertEqual(list(map(type, self.answers)).count(A.CreateThemeRequest), 1)
        self.assertNotIn(A.InstallThemeRequest, list(map(type, self.answers)))

    async def test_retry_after_rejected_install_does_not_duplicate_creation(self):
        self.core.system = 'Android'
        self.install = TimeoutError()
        with self.assertRaises(TimeoutError):
            await self.save()
        self.assertEqual(self.core.saved_chat_themes('a'), {})
        self.install = True
        await self.save()
        self.assertEqual(list(map(type, self.answers)).count(A.CreateThemeRequest), 1)
        self.assertEqual(self.answers[-1].format, 'android')
        self.assertEqual(self.answers[-2].format, 'android')

    async def test_account_changed_while_verifying_does_not_write(self):
        self.library_state = 'switch'
        with self.assertRaisesRegex(ValueError, 'account changed'):
            await self.save()
        self.assertNotIn(A.InstallThemeRequest, list(map(type, self.answers)))
        self.assertEqual(self.core.saved_chat_themes('a'), {})

    async def test_install_false_applies_validated_palette_without_reinstall(self):
        self.install = False
        await self.save()
        self.assertEqual(self.core.saved_chat_themes('a')['all']['dark']['name'], 'Negro')
        await self.core.api_apply_chat_theme('a', 'all', '123', True)
        self.assertEqual(list(map(type, self.answers)).count(A.InstallThemeRequest), 2)
        self.assertEqual(self.core.saved_chat_themes('a')['all']['dark']['outgoing'][0], '#a256bf')

    async def test_local_stops_survive_gallery_reopen_remote_accent_but_do_not_leak(self):
        self.settings.update(incoming_colors=['#fffffe', '#234567'], accent_colors=['#aaaaaa', '#bbbbbb'])
        result = await self.save()
        self.assertEqual(self.answers[0].settings[0].accent_color, 0xaaaaaa)
        dark = result['chat_themes']['all']['dark']
        self.assertEqual(dark['incoming'], '#fffffe')
        self.assertEqual(dark['accent_colors'], self.settings['accent_colors'])
        self.saved.settings[0].accent_color = 0xff00ff
        await self.core._receive_account_theme('a', self.backend, self.saved)
        self.assertEqual(self.core.saved_chat_themes('a')['all']['dark']['accent_colors'], ['#ff00ff','#bbbbbb'])
        self.assertEqual(self.core._local_colors('b'), {})
        gallery = await self.core.api_chat_themes('a')
        self.assertEqual(gallery[0]['dark']['incoming_colors'], self.settings['incoming_colors'])
        self.settings.update(incoming_colors=[], accent_colors=[])
        reset = await self.save()
        self.assertNotIn('incoming_colors', reset['chat_themes']['all']['dark'])

    async def test_invalid_stops_fail_before_server_write(self):
        for stops in ('#004411', [3], ['#445566'] * 5, ['abcd']):
            self.settings['incoming_colors'] = stops
            with self.assertRaises(ValueError):
                await self.save()
        self.assertFalse(self.answers)

    async def test_photo_motion_blur_dimming_and_wrong_account_guard(self):
        self.pattern.pattern = False
        self.settings.update(pattern='', photo='83-d1', intensity=63, blur=True, motion=True)
        result = await self.save()
        palette = result['chat_themes']['all']['dark']
        self.assertEqual((palette['photo'], palette['pattern'], palette['intensity']), ('83', '', 63))
        self.assertTrue(palette['blur'] and palette['motion'])
        self.assertEqual(palette['colors'], [])
        self.core._wallpaper_catalog = (object(), {'83-d1': self.pattern})
        with self.assertRaisesRegex(ValueError, 'Reopen'):
            await self.save()

    async def test_extra_dark_and_light_bases_remain_distinct(self):
        await self.save()
        self.saved.settings.extend([types.ThemeSettings(types.BaseThemeTinted(), 0x335577),
                                    types.ThemeSettings(types.BaseThemeClassic(), 0xaaffaa),
                                    types.ThemeSettings(types.BaseThemeArctic(), 0xddffdd)])
        rows = await self.core.api_chat_themes('a')
        self.assertEqual([r['id'] for r in rows], ['123', '123:tinted', '123:arctic'])
        self.assertEqual(rows[1]['dark']['accent'], '#335577')
        self.assertEqual(rows[2]['light']['accent'], '#ddffdd')
        self.assertTrue(all(r['saved'] for r in rows))
        await self.core.api_apply_chat_theme('a', 'all', '123:tinted', True)
        self.assertIsInstance(self.answers[-1].base_theme, types.BaseThemeTinted)
        self.assertEqual(self.core.saved_chat_themes('a')['all']['dark']['id'], '123:tinted')
