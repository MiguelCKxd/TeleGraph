"""4.2–4.3 chat themes. Run the real catalogue, TL requests, renderer and account files offline."""
import gzip
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, MagicMock, Mock

from telethon import functions, types
from tg_ascii.customization_sync import SyncedCustomization
from tg_ascii_mobile.core import Core


def fill(color):
    return types.WallPaperNoFile(0, settings=types.WallPaperSettings(background_color=color))


class ChatThemeTests(IsolatedAsyncioTestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.core = Core(Path(temp.name), 'iOS')
        self.core.loop.close()
        self.client = AsyncMock(side_effect=self.telegram)
        self.client.get_input_entity.return_value = types.InputPeerUser(42, 123)
        self.backend = SyncedCustomization()
        self.backend.client = self.client
        self.backend.download_media = AsyncMock(side_effect=self.download_pattern)
        self.core.accounts = SimpleNamespace(current='first', services={'first': SimpleNamespace(backend=self.backend)})
        self.core.emit = Mock()
        self.core.publish_wear_appearance = Mock()
        document = types.Document(31, 32, b'', None, 'application/x-tgwallpattern', 256, 2, [])
        self.pattern = types.WallPaper(83, 84, 'leaves', document, pattern=True,
            settings=types.WallPaperSettings(background_color=0x203040, second_background_color=0x405060,
                                             rotation=90, intensity=-45, motion=True))
        self.day = types.ThemeSettings(types.BaseThemeDay(), 0xaa0000, message_colors=[0xceffab], wallpaper=fill(0xccffaa))
        self.night = types.ThemeSettings(types.BaseThemeTinted(), 0x001122, message_colors_animated=True,
            outbox_accent_color=0x112233, message_colors=[0x334455, 0x112233], wallpaper=self.pattern)
        self.shared = types.Theme(987654321012345678, 12, 'ocean', 'Ocean', emoticon='🐋',
                                  for_chat=True, settings=[self.day, self.night])
        self.own = types.Theme(88, 89, 'moss', 'Moss', creator=True, settings=[self.day, self.night])
        self.full = SimpleNamespace(theme=types.ChatTheme('🐋'), wallpaper=None)
        self.settings = dict(accent='#123456', outbox='#234567', outgoing=['#010203', '#ffeedd'],
                             animated=True, colors=['#225588', '#996622'], rotation=315, intensity=-30)

    async def download_pattern(self, document, path):
        self.assertEqual(document.id, self.pattern.document.id)
        with gzip.open(path, 'wb') as stream:
            stream.write(b'<svg width="100" height="100"><path d="M0 0L50 0L0 50Z"/></svg>')
        return path

    async def telegram(self, request):
        if isinstance(request, functions.account.GetChatThemesRequest):
            return SimpleNamespace(themes=[self.shared])
        if isinstance(request, functions.account.GetThemesRequest):
            return SimpleNamespace(themes=[self.own, *getattr(self, "library", [])])
        if isinstance(request, functions.account.GetWallPapersRequest):
            return SimpleNamespace(wallpapers=[self.pattern])
        if isinstance(request, (functions.account.SaveThemeRequest, functions.account.InstallThemeRequest,
                                functions.messages.SetChatThemeRequest)):
            self.assertTrue(bytes(request))
            return True
        if isinstance(request, (functions.account.CreateThemeRequest, functions.account.UpdateThemeRequest)):
            self.assertTrue(bytes(request))
            return self.saved
        if isinstance(request, functions.users.GetFullUserRequest):
            return SimpleNamespace(full_user=self.full)
        if isinstance(request, (functions.channels.GetFullChannelRequest, functions.messages.GetFullChatRequest)):
            return SimpleNamespace(full_chat=self.full)
        self.fail(type(request).__name__)

    def requests(self, kind):
        return [request for call in self.client.await_args_list if isinstance(request := call.args[0], kind)]

    async def apply(self, theme, target='all', dark=False):
        return await self.core.call('apply_chat_theme', dict(account='first', target=target,
                                    theme_id=str(theme.id) if theme else '', dark=dark))

    async def save(self, ident='', dark=False, name='  Garden  ', **overrides):
        return await self.core.call('save_chat_theme', dict(account='first', theme_id=ident, name=name,
                                    dark=dark, settings={**self.settings, **overrides}))

    async def test_catalogue_and_install_have_independent_day_and_night_slots(self):
        for system, fmt in [('iOS', 'ios'), ('Android', 'android')]:
            self.core.system = system
            rows = await self.core.call('chat_themes', {'account': 'first'})
            self.assertEqual([row['id'] for row in rows], [str(self.shared.id), str(self.own.id)])
            self.assertEqual(self.requests(functions.account.GetThemesRequest)[-1].format, fmt)
            self.assertEqual(rows[1]['link'], 'https://t.me/addtheme/moss')
            self.assertTrue(rows[1]['creator'])
            self.assertEqual(rows[0]['dark']['pattern'], '83')
            self.assertNotIn('file', rows[0]['dark'])
        self.backend.download_media.assert_not_awaited()
        first = await self.apply(self.own)
        day = first['chat_themes']['all']['light']
        self.assertEqual((day['id'], day['accent'], day['outgoing']), ('88', '#aa0000', ['#ceffab']))
        self.assertTrue(self.core.chat_wallpaper_file('first', day['file']).is_file())
        second = await self.apply(self.shared, dark=True)
        request = self.requests(functions.account.InstallThemeRequest)[-1]
        self.assertEqual((request.theme.id, request.theme.access_hash, request.dark, request.format),
                         (self.shared.id, self.shared.access_hash, True, 'android'))
        self.assertIsInstance(request.base_theme, types.BaseThemeTinted)
        self.assertEqual(second['chat_themes']['all']['light'], day)
        dark = second['chat_themes']['all']['dark']
        self.assertEqual(dark['colors'], ['#203040', '#405060'])
        self.assertEqual((dark['accent'], dark['outbox'], dark['outgoing']), ('#001122', '#112233', ['#334455', '#112233']))
        self.assertTrue(dark['animated'] and dark['motion'])
        self.assertNotEqual(dark['incoming'], day['incoming'])
        svg = self.core.chat_wallpaper_file('first', dark['file']).read_text()
        self.assertIn('opacity="0.45"', svg)
        self.assertIn('M0 0L50 0L0 50Z', svg)
        reset = await self.apply(None)
        self.assertEqual(reset['chat_themes'], {'all': {'dark': dark}})
        self.assertIsNone(self.requests(functions.account.InstallThemeRequest)[-1].theme)
        self.assertEqual((await self.apply(None, dark=True))['chat_themes'], {})

    async def test_create_theme_with_gallery_pattern_and_install_returned_variant(self):
        await self.core.api_wallpaper_gallery('first')
        self.saved = types.Theme(95, 98, 'garden', 'Garden', creator=True, settings=[self.night])
        result = await self.save(dark=True, pattern='83')
        request, = self.requests(functions.account.CreateThemeRequest)
        self.assertEqual((request.slug, request.title), ('', 'Garden'))
        item, = request.settings
        self.assertIsInstance(item.base_theme, types.BaseThemeNight)
        self.assertEqual((item.accent_color, item.outbox_accent_color), (0x123456, 0x234567))
        self.assertTrue(item.message_colors_animated)
        self.assertEqual(item.message_colors, [0x010203, 0xffeedd])
        self.assertEqual((item.wallpaper.id, item.wallpaper.access_hash), (83, 84))
        self.assertEqual((item.wallpaper_settings.background_color, item.wallpaper_settings.second_background_color,
                          item.wallpaper_settings.intensity, item.wallpaper_settings.rotation), (0x225588, 0x996622, -30, 315))
        self.assertEqual(self.pattern.settings.intensity, -45)
        install, = self.requests(functions.account.InstallThemeRequest)
        self.assertEqual((install.format, install.theme.id, install.dark), ('ios', 95, True))
        selected = result['chat_themes']['all']['dark']
        self.assertEqual((selected['id'], selected['link'], selected['outbox']), ('95', 'https://t.me/addtheme/garden', '#112233'))

    async def test_edit_preserves_other_variants_and_reloads_owned_catalogue(self):
        self.own.settings.append(types.ThemeSettings(types.BaseThemeClassic(), 0x123, wallpaper=fill(0x456)))
        self.saved = types.Theme(88, 89, 'garden', 'Garden', creator=True, settings=[self.day, self.night])
        await self.save('88', outgoing=['#102030'])
        edit, = self.requests(functions.account.UpdateThemeRequest)
        self.assertEqual((edit.theme.id, edit.theme.access_hash, edit.title), (88, 89, 'Garden'))
        updated, night, classic = edit.settings
        self.assertIsInstance(updated.wallpaper, types.InputWallPaperNoFile)
        self.assertFalse(updated.message_colors_animated)
        self.assertIsInstance(night.base_theme, types.BaseThemeTinted)
        self.assertEqual((night.wallpaper.id, night.wallpaper.access_hash), (83, 84))
        self.assertEqual(bytes(night.wallpaper_settings), bytes(self.pattern.settings))
        self.assertEqual(night.message_colors, self.night.message_colors)
        self.assertIsInstance(classic.base_theme, types.BaseThemeClassic)
        self.assertEqual(classic.wallpaper_settings.background_color, 0x456)
        self.own = self.saved
        rows = await self.core.api_chat_themes('first')
        self.assertEqual(rows[-1]['name'], 'Garden')

    async def test_peer_uses_emoticon_and_both_variants_without_touching_other_chats(self):
        catalog = await self.core.api_chat_themes('first', 42)
        self.assertEqual([item['emoticon'] for item in catalog], ['🐋'])
        self.assertFalse(self.requests(functions.account.GetThemesRequest))
        with self.assertRaises(ValueError):
            await self.apply(self.own, 42)
        for target in ['all', 42, 43]:
            await self.core.api_apply_chat_wallpaper('first', target, options={'colors': ['#abcdef']})
        result = await self.apply(self.shared, 42)
        self.assertEqual(set(result['chat_wallpapers']), {'all', '43'})
        self.assertEqual(set(result['chat_themes']), {'42'})
        local = result['chat_themes']['42']
        self.assertTrue(local['light']['file'] and local['dark']['file'])
        request, = self.requests(functions.messages.SetChatThemeRequest)
        self.assertEqual((request.peer.user_id, request.theme.emoticon), (42, '🐋'))
        await self.core.api_apply_chat_wallpaper('first', 42, options={'colors': ['#ddeeff']})
        cleared = await self.apply(None, 42)
        self.assertIsInstance(self.requests(functions.messages.SetChatThemeRequest)[-1].theme, types.InputChatThemeEmpty)
        self.assertIn('42', cleared['chat_wallpapers'])
        self.assertEqual(cleared['chat_themes'], {})

    async def test_remote_theme_refresh_and_reset_do_not_require_following_wallpapers(self):
        self.full.wallpaper = fill(0x888888)
        self.assertIsNone(await self.core.api_remote_chat_wallpaper('first', 42))
        self.client.assert_not_awaited()
        params = dict(account='first', peer=42, themes=True)
        self.assertIsNone(await self.core.call('remote_chat_wallpaper', params))
        theme = self.core.appearance()['chat_themes']['42']
        self.assertEqual(theme['emoticon'], '🐋')
        self.core.emit.reset_mock()
        await self.core.call('remote_chat_wallpaper', params)
        self.core.emit.assert_not_called()
        self.backend.download_media.assert_awaited_once()
        self.full.theme = types.ChatTheme('❓')
        await self.core.call('remote_chat_wallpaper', params)
        self.assertEqual(self.core.appearance()['chat_themes']['42'], theme)
        await self.core.api_follow_chat_wallpapers('first', True)
        self.full.theme = None
        wall = await self.core.call('remote_chat_wallpaper', params)
        self.assertTrue(self.core.chat_wallpaper_file('first', wall['file']).is_file())
        self.assertEqual(self.core.appearance()['chat_themes'], {})

    async def test_remote_group_theme_uses_full_chat_and_service_refresh(self):
        self.full = SimpleNamespace(theme_emoticon='🐋')
        for peer, entity in [(-9, types.InputPeerChat(9)), (-1000000000099, types.InputPeerChannel(99, 2))]:
            self.client.get_input_entity.return_value = entity
            await self.core.refresh_chat_theme('first', peer)
            self.assertEqual(self.core.appearance()['chat_themes'][str(peer)]['emoticon'], '🐋')
        self.assertEqual(self.requests(functions.messages.GetFullChatRequest)[0].chat_id, 9)
        self.assertEqual(len(self.requests(functions.channels.GetFullChannelRequest)), 1)

    async def test_bad_settings_or_telegram_refusal_keep_previous_selection(self):
        before = (await self.apply(self.own))['chat_themes']
        for values in (dict(name=' '), dict(accent='green'), dict(colors=[]), dict(outgoing=[]),
                       dict(pattern='83'), dict(ident=str(self.shared.id))):
            with self.assertRaises(ValueError):
                await self.save(**values)
        self.assertFalse(self.requests(functions.account.CreateThemeRequest))
        self.assertFalse(self.requests(functions.account.UpdateThemeRequest))
        self.client.side_effect = lambda request: False
        with self.assertRaises(ValueError):
            await self.apply(self.shared)
        self.assertEqual(self.core.appearance()['chat_themes'], before)
        self.client.side_effect = self.telegram
        await self.apply(self.shared)

    async def test_account_switch_during_request_discards_result_and_hides_files(self):
        day = (await self.apply(self.own))['chat_themes']['all']['light']
        self.core.accounts.services['second'] = SimpleNamespace(backend=SyncedCustomization())

        async def switch(request):
            self.core.accounts.current = 'second'
            return True
        self.client.side_effect = switch
        with self.assertRaisesRegex(ValueError, 'account changed'):
            await self.apply(self.shared)
        self.assertEqual(self.core.appearance()['chat_themes'], {})
        self.assertIsNone(self.core.chat_wallpaper_file('first', day['file']))
        with self.assertRaises(ValueError):
            await self.apply(None)
        self.core.accounts.current = 'first'
        self.assertEqual(self.core.appearance()['chat_themes'], {'all': {'light': day}})
        self.assertTrue(self.core.chat_wallpaper_file('first', day['file']).is_file())

    async def test_old_profile_response_cannot_clear_a_more_recent_choice(self):
        async def late_profile(request):
            if isinstance(request, functions.users.GetFullUserRequest):
                await self.apply(self.shared, 42)
                return SimpleNamespace(full_user=SimpleNamespace(theme=None))
            return await self.telegram(request)

        self.client.side_effect = late_profile
        await self.core.api_remote_chat_wallpaper('first', 42, themes=True)
        self.assertEqual(self.core.appearance()['chat_themes']['42']['emoticon'], '🐋')
        self.assertEqual(len(self.requests(functions.messages.SetChatThemeRequest)), 1)

    async def test_shared_theme_failure_keeps_both_the_last_theme_and_the_explicit_wallpaper(self):
        await self.apply(self.shared, 42)
        before = await self.core.api_apply_chat_wallpaper('first', 42, options={'colors': ['#ffaaff']})
        self.client.side_effect = ConnectionError('offline')
        with self.assertRaises(ConnectionError):
            await self.apply(None, 42)
        await self.core.refresh_chat_theme('first', 42)
        after = self.core.appearance()
        self.assertEqual(after['chat_themes'], before['chat_themes'])
        self.assertEqual(after['chat_wallpapers'], before['chat_wallpapers'])
        self.client.side_effect = self.telegram
        await self.apply(None, 42)

    async def test_unique_gift_uses_embedded_settings_without_a_catalogue_lookup(self):
        gift = SimpleNamespace(slug='Garden-745', title='Garden')
        self.full.theme = types.ChatThemeUniqueGift(gift, [self.day, self.night])
        await self.core.api_remote_chat_wallpaper('first', 42, themes=True)
        saved = self.core.appearance()['chat_themes']['42']
        self.assertEqual(saved['id'], 'gift:Garden-745')
        self.assertEqual(saved['name'], 'Garden')
        self.assertTrue(saved['dark']['file'].endswith('.svg'))
        self.assertFalse(self.requests(functions.account.GetChatThemesRequest))

    async def test_recover_background_and_refresh_known_server_theme_only(self):
        photo = await self.core.api_apply_chat_wallpaper('first', options={'colors': ['#abcdef']})
        previous = photo['chat_wallpapers']['all']
        installed = await self.apply(self.own)
        self.assertEqual(installed['chat_wallpapers']['fallback'], previous)
        self.own.title = 'New name from another device'
        self.day.accent_color = 0x8899aa
        await self.core.refresh_account_themes()
        slot = self.core.appearance()['chat_themes']['all']['light']
        self.assertEqual((slot['name'], slot['accent']), (self.own.title, '#8899aa'))
        self.assertEqual(len(self.requests(functions.account.InstallThemeRequest)), 1)
        cleared = await self.apply(None)
        self.assertEqual(cleared['chat_wallpapers'], {'all': previous})
        self.assertTrue(self.core.chat_wallpaper_file('first', previous['file']).is_file())
        self.assertEqual(cleared['chat_themes'], {})

    async def test_no_remote_call_for_a_local_secret_id(self):
        peer = -2000000000001
        self.assertIsNone(await self.core.api_remote_chat_wallpaper('first', peer, themes=True))
        self.assertEqual(await self.core.api_chat_themes('first', str(peer)), [])
        with self.assertRaises(ValueError):
            await self.apply(self.shared, peer)
        self.client.assert_not_awaited()
        self.client.get_input_entity.assert_not_awaited()

    async def test_renaming_does_not_replace_a_photo_or_its_original_settings(self):
        photo = types.WallPaper(83, 84, 'picture', self.pattern.document,
                                settings=types.WallPaperSettings(motion=True, blur=True))
        self.own.settings[0].wallpaper = photo
        self.saved = types.Theme(88, 89, 'moss', 'New title', creator=True, settings=[self.day])
        await self.save('88', name='New title', keep_background=True)
        edit, = self.requests(functions.account.UpdateThemeRequest)
        item = edit.settings[0]
        self.assertEqual((item.wallpaper.id, item.wallpaper.access_hash), (83, 84))
        self.assertTrue(item.wallpaper_settings.motion and item.wallpaper_settings.blur)

    async def test_live_cloud_theme_update_only_touches_installed_variant(self):
        import asyncio
        await self.apply(self.own)
        self.client.add_event_handler = Mock()
        self.core.watch_chat_themes(self.client)
        handler, event = self.client.add_event_handler.call_args.args
        self.assertIs(event.types, types.UpdateTheme)
        tasks = []
        self.core.loop = SimpleNamespace(create_task=tasks.append)
        self.own.title = 'Renamed in Telegram'
        await handler(types.UpdateTheme(self.own))
        await asyncio.gather(*tasks)
        slot = self.core.appearance()['chat_themes']['all']
        self.assertEqual(list(slot), ['light'])
        self.assertEqual(slot['light']['name'], self.own.title)
        self.assertEqual(len(self.requests(functions.account.InstallThemeRequest)), 1)
        self.core.accounts.current = 'second'
        await handler(types.UpdateTheme(self.own))
        self.assertEqual(len(tasks), 1)

    # 4.3 · account library, safe copies and file-only themes.
    def file_theme(self, chunks, title='Apricot', ident=94):
        document = types.Document(ident + 100, 36, b'', None, 'application/x-tgtheme-android', 5_000_000, 2, [])
        theme = types.Theme(ident, 23, 'apricot', title, document=document)
        self.library = [theme]
        stream = MagicMock()
        stream.__aenter__.return_value.__aiter__.return_value = chunks
        self.client.iter_download = Mock(return_value=stream)
        return theme

    async def test_library_includes_non_owned_themes_and_reloads_when_opened(self):
        other = types.Theme(90, 9, 'tundra', 'Tundra', settings=[self.night])
        self.library = [other]
        rows = await self.core.api_chat_themes('first')
        self.assertEqual([(r['name'], r['saved'], r['creator']) for r in rows],
                         [('Ocean', False, False), ('Moss', True, True), ('Tundra', True, False)])
        self.assertNotIn('light', rows[-1])
        self.library = [types.Theme(91, 10, 'forest', '  ', settings=[self.day])]
        self.assertEqual([r['name'] for r in await self.core.api_chat_themes('first')], ['Ocean', 'Moss', 'forest'])
        self.assertEqual(len(self.requests(functions.account.GetThemesRequest)), 2)
        self.assertEqual([r['name'] for r in await self.core.api_chat_themes('first', 42)], ['Ocean'])
        self.assertFalse(self.requests(functions.account.SaveThemeRequest))

    async def test_copy_keeps_patterns_and_other_modes_without_claiming_another_author(self):
        self.own.creator = False
        with self.assertRaisesRegex(ValueError, 'creator'):
            await self.save('88')
        self.saved = types.Theme(99, 78, 'copy', 'Garden', creator=True, settings=[self.day, self.night])
        await self.save(source_id='88', dark=True, pattern='83', keep_background=True,
                        outgoing=['#010203', '#405060', '#708090', '#a0b0c0'])
        self.assertFalse(self.requests(functions.account.UpdateThemeRequest))
        create, = self.requests(functions.account.CreateThemeRequest)
        night, day = create.settings
        self.assertIsInstance(night.base_theme, types.BaseThemeTinted)
        self.assertEqual(night.message_colors, [0x010203, 0x405060, 0x708090, 0xa0b0c0])
        self.assertEqual((night.wallpaper.id, night.wallpaper.access_hash), (83, 84))
        self.assertEqual(bytes(night.wallpaper_settings), bytes(self.pattern.settings))
        self.assertEqual(day.wallpaper_settings.background_color, 0xccffaa)
        self.assertFalse(self.requests(functions.account.GetWallPapersRequest))
        add, = self.requests(functions.account.SaveThemeRequest)
        self.assertEqual((add.theme.id, add.theme.access_hash, add.unsave), (99, 78, False))
        self.assertEqual([type(call.args[0]) for call in self.client.await_args_list[-3:]], [
            functions.account.CreateThemeRequest, functions.account.SaveThemeRequest, functions.account.InstallThemeRequest])
        with self.assertRaises(ValueError):
            await self.save('88', source_id='88')
        self.assertEqual(len(self.requests(functions.account.CreateThemeRequest)), 1)

    async def test_update_keeps_default_colours_and_the_server_argb_value(self):
        self.day.message_colors = None
        self.day.accent_color = -16711165  # ff010203
        self.day.wallpaper = None
        self.saved = self.own
        await self.save('88', accent='#010203', outbox='#010203', outgoing=['#effdde'], keep_background=True)
        edit, = self.requests(functions.account.UpdateThemeRequest)
        item = edit.settings[0]
        self.assertEqual(item.accent_color, self.day.accent_color)
        self.assertIsNone(item.outbox_accent_color)
        self.assertIsNone(item.message_colors)
        self.assertIsNone(item.wallpaper)
        add, = self.requests(functions.account.SaveThemeRequest)
        self.assertEqual((add.theme.id, add.unsave), (88, False))

    async def test_edit_renames_both_installed_variants_without_reinstalling_the_other(self):
        night = (await self.apply(self.own, dark=True))['chat_themes']['all']['dark']
        self.saved = types.Theme(88, 89, 'garden', 'Garden', creator=True, settings=[self.day, self.night])
        slots = (await self.save('88'))['chat_themes']['all']
        self.assertEqual(slots['dark'], dict(night, name='Garden', link='https://t.me/addtheme/garden'))
        self.assertEqual(slots['light']['name'], slots['dark']['name'])
        self.assertEqual(len(self.requests(functions.account.InstallThemeRequest)), 2)

    async def test_interrupted_save_does_not_install_or_create_duplicate_on_retry(self):
        previous = (await self.apply(self.own))['chat_themes']
        self.saved = types.Theme(98, 97, 'new', 'Garden', creator=True, settings=[self.day])

        async def fail_library(request):
            if isinstance(request, functions.account.SaveThemeRequest):
                return False
            return await self.telegram(request)

        self.client.side_effect = fail_library
        with self.assertRaisesRegex(ValueError, 'could not save'):
            await self.save()
        self.assertEqual(self.core.appearance()['chat_themes'], previous)
        self.assertEqual(len(self.requests(functions.account.InstallThemeRequest)), 1)
        self.client.side_effect = self.telegram
        appearance = await self.save()
        self.assertEqual(appearance['chat_themes']['all']['light']['id'], '98')
        self.assertEqual(len(self.requests(functions.account.CreateThemeRequest)), 1)
        self.assertEqual(len(self.requests(functions.account.SaveThemeRequest)), 2)

    async def test_switch_during_save_never_installs_or_leaks_a_theme_into_new_account(self):
        self.saved = self.own
        self.core.accounts.services['second'] = SimpleNamespace(backend=SyncedCustomization())

        async def switch(request):
            if isinstance(request, functions.account.SaveThemeRequest):
                self.core.accounts.current = 'second'
            return await self.telegram(request)

        self.client.side_effect = switch
        with self.assertRaisesRegex(ValueError, 'account changed'):
            await self.save('88')
        self.assertFalse(self.requests(functions.account.InstallThemeRequest))
        self.assertEqual(self.core.appearance()['chat_themes'], {})
        self.assertEqual(self.core.saved_chat_themes('first'), {})

    async def test_android_file_theme_is_resolved_on_demand_and_installed_by_id(self):
        self.core.system = 'Android'
        data = (b'windowBackgroundWhite=-1\nwindowBackgroundWhiteBlueText=-16711165\n'
                b'chat_inBubble=#feeedd\nchat_outBubble=#440022\nchat_outBubbleGradient=-1\n'
                b'chat_outBubbleGradient2=#554433\nchat_outBubbleGradient3=#000000\n'
                b'chat_outBubbleGradientAnimated=1\nchat_wallpaper=#225588\nchat_wallpaper_gradient_to=#ffeedd\n'
                b'key_chat_wallpaper_gradient_to2=#442211\nchat_wallpaper_gradient_rotation=135\n'
                b'WLS=https://invalid.example/ignored\nWPS\n\xff\x00')
        entry = self.file_theme([data, b'\x00' * 8])
        rows = await self.core.api_chat_themes('first')
        self.assertEqual((rows[-1]['name'], rows[-1]['document'], rows[-1]['saved']), ('Apricot', True, True))
        self.client.iter_download.assert_not_called()
        with self.assertRaises(ValueError):
            await self.core.api_chat_themes('first', 42, str(entry.id))
        self.client.iter_download.assert_not_called()
        row, = await self.core.call('chat_themes', {'account': 'first', 'theme_id': str(entry.id)})
        self.assertFalse(row['document'])
        day = row['light']
        self.assertEqual((day['accent'], day['incoming']), ('#010203', '#feeedd'))
        self.assertEqual(day['outgoing'], ['#440022', '#ffffff', '#554433', '#000000'])
        self.assertEqual(day['colors'], ['#225588', '#ffeedd', '#442211'])
        self.assertTrue(day['animated'])
        self.assertEqual(day['rotation'], 135)
        choice = (await self.apply(entry))['chat_themes']['all']['light']
        self.assertEqual(choice['incoming'], day['incoming'])
        self.assertTrue(self.core.chat_wallpaper_file('first', choice['file']).is_file())
        self.client.iter_download.assert_called_once_with(entry.document, request_size=65536, limit=4)
        self.client.iter_download.return_value.__aexit__.assert_awaited_once()
        self.backend.download_media.assert_not_awaited()
        self.assertIsNone(entry.settings)
        install, = self.requests(functions.account.InstallThemeRequest)
        self.assertEqual((install.theme.id, install.format, install.base_theme), (94, 'android', None))

    async def test_ios_document_and_remote_update_change_only_installed_slot(self):
        data = b'''basedOn: nighttinted
dark: true
root:
  navBar:
    button: 87abcf
chat:
  defaultWallpaper: 112233 445566 90 motion
  animateMessageColors: true
  message:
    incoming:
      bubble:
        withWp:
          bg: 142536
    outgoing:
      accentText: ccffcc
      bubble:
        withoutWp:
          bgList:
            0: aabbcc
            1: ddeeaa
            2: 998877
'''
        light = (await self.apply(self.own))['chat_themes']['all']['light']
        entry = self.file_theme([data])
        rows = await self.core.api_chat_themes('first')
        self.assertTrue(rows[-1]['document'])
        dark = (await self.apply(entry, dark=True))['chat_themes']['all']['dark']
        self.assertEqual((dark['accent'], dark['outbox'], dark['incoming']), ('#87abcf', '#ccffcc', '#142536'))
        self.assertEqual(dark['outgoing'], ['#aabbcc', '#ddeeaa', '#998877'])
        self.assertTrue(dark['motion'] and dark['animated'])
        self.assertEqual(dark['rotation'], 90)
        change = self.file_theme([data.replace(b'87abcf', b'1122dd')], title='Another device')
        change.document.id += 1
        await self.core._receive_account_theme('first', self.backend, change)
        refreshed = self.core.appearance()['chat_themes']['all']
        self.assertEqual(refreshed['light'], light)
        self.assertEqual((refreshed['dark']['accent'], refreshed['dark']['name']), ('#1122dd', 'Another device'))
        self.assertEqual(len(self.requests(functions.account.InstallThemeRequest)), 2)
        self.assertFalse(self.requests(functions.account.SaveThemeRequest))

    async def test_unusable_document_never_replaces_a_working_theme(self):
        previous = (await self.apply(self.own))['chat_themes']
        entry = self.file_theme([b'#' * (256 * 1024), b'\nchat_inBubble=#ffffff'])
        await self.core.api_chat_themes('first')
        with self.assertRaises(ValueError):
            await self.apply(entry)
        self.assertEqual(self.core.appearance()['chat_themes'], previous)
        self.assertEqual(len(self.requests(functions.account.InstallThemeRequest)), 1)
        self.assertFalse(self.requests(functions.account.SaveThemeRequest))
