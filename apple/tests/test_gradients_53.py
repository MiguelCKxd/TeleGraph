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

    async def test_color_stops_are_independent_and_survive_restart(self):
        core = self.core
        ramp = ['#2277aa', '#bb1100', '#222288', '#074b08']
        patch = {'p:title_color': ramp, 's:accent_color': ramp[:3], 's:bubble_out_color': ramp,
                 'p:outgoing_text_color': ['#ffffff'], 'e:button_border_color': ramp[:2]}
        look = await core.api_appearance({'color_stops': patch}, 'sample')
        self.assertEqual(look['presentation']['outgoing_text_color'], '#ffffff')
        self.assertEqual(look['effects']['button_border_color'], ramp[0])
        self.assertNotIn('p:outgoing_text_color', look['color_stops'])
        core.prefs = Preferences(core.root)
        self.assertEqual(core.prefs.values['accent_end_color'], ramp[2])
        native = await core.api_native_look()
        self.assertEqual(native['color_stops']['p:title_color'], ramp)
        self.assertEqual(native['color_stops'], look['color_stops'])
        self.assertEqual(native['gradients'], core.settings_snapshot()['color_gradients']['dark'])
        self.assertEqual(native['gradients']['bubble_out']['colors'], ramp)
        watch = decode_appearance(json.dumps({'revision': 8, 'appearance': core.watch_appearance()}))[1]
        self.assertEqual(watch['gradients'], native['gradients'])
        self.assertNotIn('color_stops', watch)
        await core.api_settings({'accent_color': '#010203'})
        self.assertEqual(core.appearance()['color_stops']['s:accent_color'][0], '#010203')
        self.assertEqual(core.appearance()['color_stops']['p:title_color'], ramp)
        await core.api_appearance({'color_stops': {'p:title_color': []}}, 'sample')
        self.assertEqual(core.appearance()['presentation']['title_color'], '')
        self.assertNotIn('p:title_color', core.appearance()['color_stops'])
        await core.api_appearance({'color_stops': {'s:accent_color': ['#0000ff']}}, 'sample')
        self.assertEqual(core.prefs.values['accent_end_color'], '')
        self.assertNotIn('accent', core.watch_appearance()['gradients'])
        await core.api_reset_settings('appearance', 'sample')
        self.assertEqual(core.appearance()['color_stops'], {'e:button_border_color': ramp[:2]})
        await core.api_reset_settings('customization', 'sample')
        self.assertEqual(core.appearance()['color_stops'], {})
        self.client.assert_not_called()

    async def test_switch_all_and_individual_exceptions_are_local_and_independent(self):
        core = self.core
        pair = ['#ffffff', '#112233']
        keys = 'color_motion_exceptions'
        master = 'animate_color_stops'
        self.assertFalse(core.appearance()['presentation'][master])
        initial = {'s:accent_color': pair, 'p:title_color': pair}
        edit = {'presentation_changes': {keys: 'p:title_color,p:title_color,unsupported'}, 'color_stops': initial}
        result = await core.api_appearance(edit, 'sample')
        self.assertEqual(result['presentation'][keys], 'p:title_color')
        result = await core.api_contact_card_appearance('sample',
            {keys: 'c:contact_text', 'color_stops': {'c:contact_text': pair}})
        self.assertEqual(result[keys], 'c:contact_text,p:title_color')
        self.assertEqual(core.local_card()[keys], result[keys])
        self.assertEqual(core.appearance()['presentation'][keys], result[keys])
        for enabled in (True, False):
            result = await core.api_appearance({'presentation_changes': {master: enabled}}, 'sample')
            self.assertEqual(result['presentation'][keys], '')
            self.assertIs(core.local_card()[master], enabled)
            await core.api_appearance({'presentation_changes': {keys: 's:accent_color'}}, 'sample')
            self.assertEqual(core.appearance()['presentation'][keys], 's:accent_color')
        await core.api_appearance({'color_stops': {'s:accent_color': pair[:1]}}, 'sample')
        self.assertEqual(core.appearance()['presentation'][keys], '')
        self.assertEqual(core.appearance()['color_stops']['p:title_color'], pair)
        await core.api_appearance({'presentation_changes': {
            keys:'p:title_color,c:contact_text', 'title_color':''}}, 'sample')
        self.assertNotIn('p:title_color', core.appearance()['color_stops'])
        self.assertEqual(core.appearance()['presentation'][keys], 'c:contact_text')
        self.client.assert_not_called()

    async def test_tab_badge_has_its_own_fill_and_ink(self):
        pair = ['#ffffff', '#112233']
        for shape in ('capsule', 'rounded', 'square', 'number', 'auto', 'bogus'):
            look = await self.core.api_appearance({
                'presentation_changes': {'tab_badge_shape':shape},
                'color_stops': {'p:tab_badge_text_color':pair, 'p:tab_badge_color':pair[::-1]}}, 'sample')
            ui = look['presentation']
            self.assertEqual(ui['tab_badge_shape'], shape if shape != 'bogus' else 'auto')
            self.assertEqual(look['color_stops']['p:tab_badge_text_color'], pair)
            self.assertEqual(look['color_stops']['p:tab_badge_color'], pair[::-1])
            self.assertEqual(ui['badge_color'], '')
        self.client.assert_not_called()

    async def test_bad_gradient_does_not_change_a_valid_colour_or_profile(self):
        core = self.core
        pair = ['#ffffff', '#112233']
        await core.api_appearance({'color_stops': {'p:title_color': pair}}, 'sample')
        for bad in (None, 'red', ['#aabbcc', 9], pair * 3, ['#dddeee', '#01234g']):
            with self.assertRaises(ValueError):
                await core.api_appearance({'color_stops': {'p:title_color': bad}}, 'sample')
        for key in ('s:name_color', 'c:contact_text', 'e:accent_color', 'p:profile_color'):
            with self.assertRaises(ValueError):
                await core.api_appearance({'color_stops': {key: pair}}, 'sample')
        with self.assertRaises(ValueError):
            await core.api_appearance({'color_stops': {'p:title_color': []}}, 'other')
        self.assertEqual(core.appearance()['color_stops'], {'p:title_color': pair})
        await core.api_appearance({'presentation_changes': {'title_color': ''}}, 'sample')
        self.assertEqual(core.appearance()['color_stops'], {})
        card = {'c:contact_text': pair}
        result = await core.api_contact_card_appearance('sample', {'color_stops': card})
        self.assertEqual(result['color_stops'], card)
        self.assertEqual(core.local_card()['color_stops'], card)
        self.assertEqual(result['values']['contact_text'], pair[0])
        await core.api_contact_card_appearance('sample', {'contact_text': ''})
        self.assertNotIn('color_stops', core.local_card())
        self.client.assert_not_called()
