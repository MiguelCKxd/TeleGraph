"""Regression cases for local inks and the complete theme background catalogue."""
import gzip
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace as NS
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock,Mock
from xml.etree import ElementTree as ET
from PIL import Image
from telethon import functions as f,types as t
from tg_ascii_mobile.wallpapers import wallpaper_options,web_pattern,gallery_preview,cloud_identity
from tg_ascii_mobile.core import Core


class WallpaperVariants(IsolatedAsyncioTestCase):
    def setUp(self):
        temp=TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder=Path(temp.name)
        self.core=Core(self.folder,'iOS')
        self.core.loop.close()
        self.client=AsyncMock()
        self.backend=NS(client=self.client)
        self.core.accounts=NS(current='first',services={'first':NS(backend=self.backend)})
        self.core.emit=Mock()
        self.core.publish_wear_appearance=Mock()

    def test_device_ink_does_not_change_telegram_bytes(self):
        values={'colors':['#101010','#111111'],'intensity':-80}
        base=wallpaper_options(values)
        extras=['#A256BF','#823EFF','#007AFF','#FFA944']
        source=self.folder/'pattern.dat'
        source.write_bytes(gzip.compress(b'<svg width="20" height="20"><path d="M1 1L11 1L11 11Z"/></svg>'))
        for i in range(1,5):
            settings=wallpaper_options(dict(values,pattern_colors=extras[:i]))
            self.assertEqual(bytes(settings),bytes(base))
            web_pattern(source,self.folder/'test.svg',settings)
            xml=ET.parse(self.folder/'test.svg').getroot()
            self.assertEqual(xml.get('data-pattern-colors').upper(),','.join(extras[:i]))
            self.assertIsNotNone(xml.find('.//{*}mask//{*}path'))
        with self.assertRaises(ValueError):
            wallpaper_options(dict(values,pattern_colors=['red"/><script>']))

    def test_photo_dimming_and_cloud_signature(self):
        image=self.folder/'image.png'
        Image.new('RGB',(16,16),'white').save(image)
        wall=t.WallPaperNoFile(5,settings=wallpaper_options({'dimming':60}))
        gallery_preview(wall,image,self.folder/'test.jpg',(16,16))
        with Image.open(self.folder/'test.jpg') as result:
            self.assertAlmostEqual(result.getpixel((4,4))[0],102,delta=2)
        self.assertNotEqual(cloud_identity(wall,wall.settings),cloud_identity(wall,wallpaper_options({'dimming':61})))

    async def test_day_night_and_library_are_distinct_and_cached(self):
        def wall(ident,color):
            return t.WallPaperNoFile(ident,settings=t.WallPaperSettings(background_color=color))
        day=wall(2,0xffffff)
        night=wall(2,0x222222)
        other=wall(3,0x111111)
        def result(q):
            if isinstance(q,f.account.GetWallPapersRequest):
                return NS(wallpapers=[wall(1,0xABCDEF)])
            if isinstance(q,f.account.GetChatThemesRequest):
                return NS(themes=[NS(title='One',settings=[t.ThemeSettings(t.BaseThemeNight(),0,wallpaper=night),
                                                           t.ThemeSettings(t.BaseThemeDay(),0,wallpaper=day)])])
            if isinstance(q,f.account.GetThemesRequest):
                return NS(themes=[NS(title='Two',settings=[t.ThemeSettings(t.BaseThemeClassic(),0,wallpaper=other)])])
            self.fail(type(q).__name__)
        self.client.side_effect=result
        rows=await self.core.api_wallpaper_gallery('first')
        self.assertEqual(len({x['id'] for x in rows}),4)
        self.assertEqual([x['dark'] for x in rows if x['name']=='One'],[True,False])
        self.assertEqual(rows,await self.core.api_wallpaper_gallery('first'))
        self.assertEqual(self.client.await_count,3)
