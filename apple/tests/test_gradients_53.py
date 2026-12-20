"""Local appearance overrides must never edit a theme or upload a wallpaper."""
import asyncio
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, Mock, patch

from PIL import Image
from telethon import types
from tg_ascii.preferences import Preferences
from tg_ascii_mobile.core import Core
from tg_ascii_mobile.wear_sync import decode_appearance


class LocalGradientTests(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        env = patch.dict('os.environ')
        env.start()
        self.addCleanup(env.stop)
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.core = core = Core(Path(directory.name), 'iOS')
        core.loop.close()
        core.loop = asyncio.get_running_loop()
        core.prefs = Preferences(core.root)
        self.client = AsyncMock()
        self.backend = SimpleNamespace(client=self.client)
        core.accounts = SimpleNamespace(current='sample', entries={'sample': {}},
                                        services={'sample': SimpleNamespace(backend=self.backend)})
        core.stage = 'ready'
        core.locked = False
        core.emit = Mock()
        core.publish_wear_appearance = Mock()
        core.apply_keep_loaded = Mock()
        self.colors = dict(accent_color='#002244', accent_end_color='#114499',
                           bubble_in_color='#eeeeee', bubble_in_end_color='#eeeecc',
                           bubble_out_color='#112233', bubble_out_end_color='#441144')

    async def test_independent_edits_with_photo_and_telegram_gallery(self):
        core = self.core
        path = core.staging_path('own.png')
        Image.new('RGB', (40, 60), 'blue').save(path)
        result = await core.api_apply_chat_wallpaper(account='sample', source='image', key=path.name)
        original = result['chat_wallpapers']['all']
        file = core.chat_wallpaper_file('sample', original['file'])
        before = file.read_bytes()
        settings = await core.api_settings(self.colors)
        self.assertEqual(core.appearance()['chat_wallpapers']['all'], original)
        self.assertEqual(file.read_bytes(), before)
        self.client.assert_not_called()
        paints = settings['color_gradients']['dark']
        self.assertEqual(set(paints), {'accent', 'bubble_in', 'bubble_out'})
        for role, paint in paints.items():
            self.assertEqual(paint['start'], self.colors[role + '_color'])
            self.assertEqual(paint['end'], self.colors[role + '_end_color'])
        self.assertEqual((await core.api_native_look())['gradients'], paints)
        self.assertEqual(core.watch_appearance()['gradients'], paints)

        async def sample(document, path):
            Image.new('RGB', (60, 100), 'red').save(path, format='JPEG')
            return path
        wallpaper = types.WallPaper(21, 56, 'sample', SimpleNamespace(mime_type='image/jpeg', size=740))
        self.backend.download_media = AsyncMock(side_effect=sample)
        self.client.return_value = SimpleNamespace(wallpapers=[wallpaper])
        await core.api_wallpaper_gallery('sample')
        result = await core.api_apply_chat_wallpaper(account='sample', source='gallery', catalog_id='21', options={})
        self.assertEqual((await core.api_native_look())['gradients'], paints)
        picked = result['chat_wallpapers']['all']
        self.assertEqual(picked['catalog_id'], '21')
        self.client.reset_mock()
        self.backend.download_media.reset_mock()
        after = await core.api_settings({'bubble_in_end_color': '', 'color_gradients': {'dark': {}}})
        self.assertEqual(after['color_gradients']['dark'], {k: paints[k] for k in ('accent', 'bubble_out')})
        self.assertNotIn('color_gradients', core.prefs.values)
        self.assertEqual(after['bubble_in_color'], self.colors['bubble_in_color'])
        self.assertEqual(Preferences(core.root).values['bubble_out_end_color'], '#441144')
        self.assertEqual(core.appearance()['chat_wallpapers']['all'], picked)
        reset = await core.api_reset_settings('appearance', 'sample')
        self.assertNotIn('color_gradients', reset['settings'])
        self.assertNotIn('gradients', core.watch_appearance())
        self.assertEqual(core.appearance()['chat_wallpapers']['all'], picked)
        self.client.assert_not_called()
        self.backend.download_media.assert_not_called()

    async def test_palette_switch_and_malformed_wear_payload(self):
        settings = await self.core.api_settings({'theme': 'system', 'accent_end_color': '#ffccaa'})
        for theme in ('light', 'dark'):
            self.core.system_theme = theme
            look = self.core.watch_appearance()
            self.assertEqual(look['gradients'], settings['color_gradients'][theme])
            look['gradients']['bubble_in'] = {'start': '#bad'}
            look['gradients']['accent']['photo'] = 'leave-on-phone'
            look['gradients']['unknown'] = 'ignore'
            decoded = decode_appearance(json.dumps({'revision': 7, 'appearance': look}))
            self.assertEqual(decoded[1]['gradients'], settings['color_gradients'][theme])
        self.assertNotEqual(settings['color_gradients']['light'], settings['color_gradients']['dark'])
