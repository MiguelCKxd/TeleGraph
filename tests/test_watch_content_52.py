"""Both Apple Watch transports. Tests use synthetic Telethon documents and never open a session."""
import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace as NS
from unittest import IsolatedAsyncioTestCase, TestCase
from unittest.mock import AsyncMock, Mock, patch

from telethon import functions as f, types as t
from tg_ascii_mobile import watch_messages, watch_news
from tg_ascii_mobile.core import Core

ROOT = Path(__file__).resolve().parents[1]


def sticker(number):
    return t.Document(number, 123, b'file', None, 'image/webp', 500, 1,
                      [t.DocumentAttributeSticker('👋', t.InputStickerSetEmpty())],
                      thumbs=[t.PhotoSize('s', 64, 64, 80)])


class WatchContent(IsolatedAsyncioTestCase):
    def setUp(self):
        self.user = t.User(7)
        self.full = NS(id=7, blocked=False, business_intro=None)
        self.client = AsyncMock(side_effect=self.telegram)
        self.client._self_id = 9
        self.client._watch_greeting = self.client._watch_greeting_pack = None
        self.client.get_entity.return_value = self.user
        self.client.get_messages.return_value = []
        self.client.download_media.return_value = b'hello'
        self.request = dict(op='greeting', peer=7, account='watch:9')
        self.valid = Mock()
        self.restricted = Mock(return_value=False)

    async def telegram(self, request, **_):
        if isinstance(request, f.users.GetFullUserRequest):
            return NS(full_user=self.full, users=[self.user])
        if isinstance(request, f.messages.GetStickersRequest):
            self.assertEqual(request.emoticon, '👋⭐️')
            return NS(stickers=[sticker(11), sticker(12)])
        if isinstance(request, f.feed.GetSettingsRequest):
            return NS(open_added=True, expanded_view=False, for_you_translate_to_lang=None,
                      for_you_do_not_translate_langs=None, exclude_archive=False, filter_ids=[5])
        if isinstance(request, f.feed.GetInterestCategoriesRequest):
            return NS(categories=[NS(id=4, title='News', emoji=None, emoji_document_id=None)], selected=[4])
        if isinstance(request, f.feed.SetInterestCategoriesRequest):
            return True
        raise AssertionError(type(request).__name__)

    async def greet(self, **args):
        return await watch_messages.greeting(self.client, self.request | args, self.valid, self.restricted)

    async def test_offer_replaces_previous_and_is_single_use(self):
        first = await self.greet()
        previous = self.client._last_watch_greeting
        second = await self.greet()
        self.assertNotEqual(previous, self.client._last_watch_greeting)
        self.assertEqual(second['image'], 'aGVsbG8=')
        self.client.send_file.assert_not_awaited()
        for bad in (dict(token=first['token']), dict(peer=8), dict(account='watch:8')):
            with self.assertRaises(ValueError):
                await self.greet(**(dict(op='send_greeting', token=second['token']) | bad))
        self.assertTrue((await self.greet(op='send_greeting', token=second['token']))['ok'])
        with self.assertRaises(ValueError):
            await self.greet(op='send_greeting', token=second['token'])
        self.client.send_file.assert_awaited_once()
        self.assertEqual(self.client.send_file.await_args.args[1].id, self.client._last_watch_greeting)

    async def test_protected_paid_and_nonempty_chats_never_send(self):
        for peer in (0, -4, -2_000_000_000_001, 9):
            self.assertEqual(await self.greet(peer=peer), {})
        self.client.get_entity.assert_not_awaited()
        self.restricted.return_value = True
        self.assertEqual(await self.greet(), {})
        self.restricted.return_value = False
        self.full.blocked = True
        self.assertEqual(await self.greet(), {})
        self.full.blocked = False
        self.user.send_paid_messages_stars = 9
        self.assertEqual(await self.greet(), {})
        self.user.send_paid_messages_stars = None
        offer = await self.greet()
        self.client.get_messages.return_value = [NS(id=2)]
        self.assertEqual(await self.greet(op='send_greeting', token=offer['token']), {})
        self.client.send_file.assert_not_awaited()

    async def test_expired_or_changed_intro_does_not_send(self):
        offer = await self.greet()
        self.full.business_intro = t.BusinessIntro('Welcome', 'Hello', sticker(32))
        self.assertEqual(await self.greet(op='send_greeting', token=offer['token']), {})
        second = await self.greet()
        self.assertEqual(second['title'], 'Welcome')
        self.assertEqual(self.client._watch_greeting[4].id, 32)
        with patch.object(watch_messages, 'time', NS(monotonic=lambda: 10**20)):
            with self.assertRaises(ValueError):
                await self.greet(op='send_greeting', token=second['token'])
        self.client.send_file.assert_not_awaited()

    async def test_hidden_previews_and_text_only_business(self):
        self.full.business_intro = t.BusinessIntro('Hi', 'Welcome')
        offer = await watch_messages.greeting(self.client, self.request, self.valid, self.restricted, preview=False)
        self.assertEqual(offer['description'], 'Welcome')
        self.assertIn('token', offer)
        self.assertNotIn('image', offer)
        self.client.download_media.assert_not_awaited()

    async def test_own_connection_uses_public_alias_only_and_hides_restricted_bots(self):
        bot = t.User(7, bot=True, bot_active_users=3100, bot_has_main_app=True,
                     usernames=[t.Username('Old', active=False), t.Username('CurrentBot', active=True)])
        self.client.get_entity.return_value = bot
        self.assertEqual(watch_messages.bot_summary(bot), dict(bot_active_users=3100, bot_has_main_app=True))
        self.assertEqual(await watch_messages.bot_link(self.client, 7, self.valid, self.restricted), {'username':'CurrentBot'})
        self.restricted.return_value = True
        self.assertEqual(await watch_messages.bot_link(self.client, 7, self.valid, self.restricted), {})
        self.client.assert_not_awaited()

    async def test_standalone_dispatch_and_private_options(self):
        path = ROOT/'watch/python/tgwatch'
        spec = importlib.util.spec_from_file_location('watch52', path/'__init__.py', submodule_search_locations=[str(path)])
        module = importlib.util.module_from_spec(spec)
        self.enterContext(patch.dict(sys.modules, {'watch52':module, 'watch52.watch_news':watch_news,
                                                   'watch52.watch_messages':watch_messages}))
        self.enterContext(patch.dict(os.environ))
        spec.loader.exec_module(module)
        module._client = self.client
        module._ensure_client = AsyncMock(return_value=self.client)
        data = await module._handle(self.request)
        self.assertIn('token', data)
        body = dict(op='news_options', account='watch:9')
        options = await module._handle(body)
        self.assertEqual(options['categories'], [{'id':4, 'title':'News'}])
        self.assertNotIn('folder_ids', options)
        self.assertEqual((await module._handle(body | dict(changes={'selected':[]})))['selected'], [])
        with self.assertRaises(PermissionError):
            await module._handle(body | dict(account='watch:2'))
        with self.assertRaises(ValueError):
            await module._handle(dict(op='news_options', changes={'selected':[]}))
        with self.assertRaises(ValueError):
            await module._handle(body | dict(changes={'folder_ids':[]}))

    async def test_phone_dispatch_respects_lock_and_reuses_approved_send_and_news_controls(self):
        root = self.enterContext(tempfile.TemporaryDirectory())
        core = Core(Path(root), 'iOS')
        self.addCleanup(core.loop.close)
        backend = NS(client=self.client)
        core.accounts = NS(current='a', services={'a':NS(backend=backend)})
        core.stage = 'ready'
        core.api_send_sticker = AsyncMock(return_value=True)
        core.api_news_update = AsyncMock(return_value={'expanded': True})
        core.api_news_settings = AsyncMock(return_value={'section':'added','folders':[{'title':'private'}]})
        core.api_chats = AsyncMock(return_value=[dict(id=8, name='Demo', kind='bot', bot_has_main_app=True,
                                                       bot_active_users=500)])
        self.assertEqual((await core.watch_request(dict(op='chats')))[0]['bot_active_users'],500)
        body = self.request | dict(account='a')
        core.locked = True
        self.assertIn('error', await core.watch_request(body))
        self.client.get_entity.assert_not_awaited()
        core.locked = False
        data = await core.watch_request(body)
        self.assertTrue((await core.watch_request(body | dict(op='send_greeting', token=data['token'])))['ok'])
        core.api_send_sticker.assert_awaited_once_with(7, self.client._last_watch_greeting, account='a')
        self.client.send_file.assert_not_awaited()
        news = dict(op='news_options', account='a')
        self.assertEqual(await core.watch_request(news), {'section':'added','account':'a'})
        await core.watch_request(news | dict(changes={'expanded':True}))
        core.api_news_update.assert_awaited_once_with('a',{'expanded':True})
        async def change(*_):
            core.accounts.current = 'b'
            return self.user
        self.client.get_entity.side_effect = change
        with self.assertRaises(ValueError):
            await core.watch_request(body)


class WatchDependencies(TestCase):
    def test_isolated_watch_core_can_import_the_feed_and_settings_from_its_own_archive(self):
        self.enterContext(patch.object(sys, 'path', [str(ROOT/'tools'), *sys.path]))
        from add_watch_target import copy_forum_core
        import tg_ascii
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        copy_forum_core(Path(tg_ascii.__file__).parent, root/'tg_ascii')
        env = dict(os.environ, PYTHONPATH=os.pathsep.join([str(root),str(ROOT/'build/test-packages')]))
        subprocess.run([sys.executable, '-B', '-c', 'from tg_ascii.news_settings import change_request; '
                        'from tg_ascii.news_feed import news_page'], env=env, cwd=root, check=True)
