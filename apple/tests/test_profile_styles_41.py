"""4.1: contact cards share the profile palette and keep older banner data usable."""
from pathlib import Path
from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase, TestCase
from unittest.mock import AsyncMock

from tg_ascii_mobile.core import Core

NATIVE = Path(__file__).resolve().parents[1] / 'native'


class ProfileBanner(IsolatedAsyncioTestCase):
    async def test_pattern_without_a_colour_and_reset(self):
        peer = SimpleNamespace(color=None, background_emoji_id=9100000000000000013)
        core = SimpleNamespace()
        self.assertEqual(await Core.profile_banner(core, peer),
                         {'colors': [], 'pattern': '9100000000000000013'})
        peer.background_emoji_id = None
        self.assertIsNone(await Core.profile_banner(core, peer))

    async def test_profile_zero_and_theme_gradients_keep_their_emoji(self):
        peer = SimpleNamespace(color=0, background_emoji_id=9100000000000000013)
        core = SimpleNamespace(prefs=SimpleNamespace(values={'theme': 'system'}), system_theme='dark',
                               native_interface_enabled=lambda: True, backend=SimpleNamespace(profile_palette=AsyncMock()),
                               peer_styles=SimpleNamespace(profiles={}))
        before = await Core.profile_banner(core, peer)
        self.assertEqual(before, {'colors': [], 'pattern': '9100000000000000013'})
        core.peer_styles.profiles[0] = {'profile_dark': ['#465661', '#384858'], 'profile_light': ['#c5f5ef']}
        dark = await Core.profile_banner(core, peer)
        core.system_theme = 'light'
        light = await Core.profile_banner(core, peer)
        self.assertEqual(dark['colors'], ['#465661', '#384858'])
        self.assertEqual(light['colors'], ['#c5f5ef'])
        self.assertEqual(dark['pattern'], light['pattern'])
        core.backend.profile_palette.assert_not_awaited()


class NativeProfileBand(TestCase):
    """Keep the live style, the card's local overrides and the gallery connected in both designs."""
    def test_swift(self):
        app = NATIVE / 'ios/App'
        classic = (app / 'TGProfile.swift').read_text('utf-8')
        modern = (app / 'TGModernProfile.swift').read_text('utf-8')
        avatar = (app / 'TGProfileExtras.swift').read_text('utf-8')
        self.assertIn('TGPeerStyle(value["peer_style"])', classic)
        self.assertIn('value["banner"]?["pattern"]?.string', classic)
        self.assertIn('palette.apply(profile?.peerStyle ?? chat.peerStyle)', classic)
        self.assertIn('style.profileColors(dark: dark, fallback: legacy)', classic)
        self.assertIn('style.profileIcon ?? profile?.bannerPattern', classic)
        for screen in (classic, modern):
            self.assertIn('palette: store.peerPalette, dark: theme.dark', screen)
            self.assertIn('TGProfileHeaderAvatar(model: model, chat: chat, band: band)', screen)
        self.assertIn('TGPeerPattern(store: model.store, icon: icon', avatar)
        self.assertIn('model.viewingPhotos = true', avatar)

    def test_compose(self):
        app = NATIVE / 'android/App'
        classic = (app / 'TGProfile.kt').read_text('utf-8')
        modern = (app / 'TGModernProfile.kt').read_text('utf-8')
        avatar = (app / 'TGProfileDetails.kt').read_text('utf-8')
        self.assertIn('TGPeerStyle.from(item.optJSONObject("peer_style"))', classic)
        self.assertIn('item.optJSONObject("banner")?.opt("pattern") as? String', classic)
        self.assertIn('palette.apply(profile?.peerStyle ?: chat.peerStyle)', classic)
        self.assertIn('style.profileColors(dark, legacy)', classic)
        self.assertIn('style.profileIcon ?: profile?.bannerPattern', classic)
        for screen in (classic, modern):
            self.assertIn('profileBand(profile, chat, shell.peerPalette, theme.dark)', screen)
            self.assertIn('TGCardHead(store, chat, profile, name,', screen)
        self.assertIn('TGPeerPattern(store, band.icon, ink, Modifier.matchParentSize()', avatar)
        self.assertIn('tools.photos(profile)', avatar)
