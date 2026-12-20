"""MTProto Mini App requests and the document-start adapter, without network or accounts."""
import asyncio
import json
import shutil
import subprocess
from types import SimpleNamespace as NS
from unittest import IsolatedAsyncioTestCase, TestCase, skipUnless
from unittest.mock import patch

from telethon import errors, functions, types, utils

from tg_ascii_mobile.core import Core, keyboard_json
from tg_ascii_mobile import mini_apps
from tg_ascii_mobile.mini_apps import _origin, mini_link

messages = functions.messages
BOT = 6100001
GROUP = -1000000032111
THEME = {'bg_color': '#121212', 'button_text_color': '#CCAABB', 'url': 'https://other.invalid',
         'text_color': 'white'}
APP = 'https://mini.example.org/game'
SIGNED = APP + '#tgWebAppData=synthetic%26test%3D1&tgWebAppVersion=8.0'


class Links(TestCase):
    def test_only_active_public_aliases_can_be_used_for_launch(self):
        bot = types.User(BOT, bot=True, usernames=[types.Username('OldBot', active=False),
                                                    types.Username('OtherBot', active=True)])
        self.assertEqual(mini_apps.public_bot_username(bot), 'OtherBot')
        bot.usernames[1].username = 'bot?bad'
        self.assertIsNone(mini_apps.public_bot_username(bot))
        bot.username = 'MainBot'
        self.assertEqual(mini_apps.public_bot_username(bot), 'MainBot')
        bot.deleted = True
        self.assertIsNone(mini_apps.public_bot_username(bot))

    def test_only_app_routes(self):
        for link in ('https://t.me/sky?startapp', 'https://telegram.me/sky/?startapp=',
                     'tg://resolve?domain=sky&startapp'):
            self.assertEqual(mini_link(link), ('sky', None, None, ''))
        for link in ('http://t.me/sky/tiles?startapp=ab-9_&mode=fullscreen',
                     'tg://resolve?domain=sky&appname=tiles&startapp=ab-9_&mode=fullscreen'):
            self.assertEqual(mini_link(link), ('sky', 'tiles', 'ab-9_', 'fullscreen'))
        self.assertEqual(mini_link('https://t.me/sky/tiles'), ('sky', 'tiles', None, ''))
        for link in ('https://t.me/sky', 'https://t.me/sky/12', 'https://t.me/s/sky', 'https://t.me/addlist/team',
                     'https://t.me/bg/one', 'https://t.me/addtheme/night', 'https://t.me.evil.org/sky?startapp',
                     'https://t.me@evil.org/sky?startapp', 'https://evil.org@t.me/sky/tiles',
                     'https://t.me/sky/tiles?startapp=%00', 'tg://resolve?domain=sky&startapp=a&startapp=b',
                     'https://t.me/sky?startapp=' + 'x'*513, 'https://t.me:8080/sky/app', 'https://t.me/sky//app',
                     'tg://resolve?domain=sky&appname=', 'https://t.me/sky?startapp=one&mode=sideways'):
            with self.subTest(link=link), self.assertRaises(ValueError):
                mini_link(link)

    def test_only_https_dns_origins(self):
        self.assertEqual(_origin('https://EXAMPLE.org:443/a#x'), 'https://example.org')
        self.assertEqual(_origin('https://mini.example.org:8443/app'), 'https://mini.example.org:8443')
        for address in ('http://test.example', 'https://127.0.0.1:8080', 'https://[::1]', 'https://192.168.1.2',
                        'https://localhost', 'https://a.localhost', 'https://0x7f000001', 'https://user@example.org',
                        'https://a.home', 'https://a.localdomain', 'https://home.arpa', 'https://a.home.arpa',
                        'https://a.org-', 'https://a.org:', 'https://a.org:0443', 'https://example.org:90000/',
                        'file:///local', 'https://example.org\\@test.invalid', 'data:,1'):
            with self.subTest(address=address), self.assertRaises(ValueError):
                _origin(address)


class Client:
    def __init__(self):
        self.bot = types.User(BOT, access_hash=314, bot=True, first_name='Sky', username='sky')
        self.resolved = types.PeerUser(BOT)
        self.menu = types.BotMenuButton('Play', APP)
        self.calls = []
        self.handlers = []
        self.answer = types.WebViewResultUrl(SIGNED, fullsize=True, query_id=1234)
        self.message = None
        self.before_answer = None
        self.expired = False

    def add_event_handler(self, handler, builder):
        self.handlers.append(handler)

    async def get_input_entity(self, target):
        if target == GROUP:
            return types.InputPeerChannel(32111, 10)
        if target != BOT and target is not self.bot:
            raise ValueError('Bad entity')
        return utils.get_input_peer(self.bot)

    async def get_entity(self, name):
        assert name in ('@sky', types.PeerUser(BOT))
        return self.bot

    async def get_messages(self, peer, ids):
        return self.message

    async def __call__(self, request):
        self.calls.append(request)
        if isinstance(request, functions.users.GetFullUserRequest):
            return NS(full_user=NS(bot_info=NS(menu_button=self.menu)), users=[self.bot])
        # Do serialize the actual Telegram layer, including the theme and request flags.
        bytes(request)
        if isinstance(request, functions.contacts.ResolveUsernameRequest):
            return NS(peer=self.resolved, users=[self.bot])
        if isinstance(request, messages.GetBotAppRequest):
            return types.messages.BotApp(types.BotApp(8, 7, 'tiles', 'Tiles', '', types.PhotoEmpty(1), 98),
                                         inactive=True, request_write_access=True)
        if isinstance(request, messages.ProlongWebViewRequest):
            if self.expired:
                raise errors.QueryIdInvalidError(request)
            return True
        if isinstance(request, messages.SendWebViewDataRequest):
            await asyncio.sleep(0)
            return True
        if self.before_answer:
            self.before_answer()
        return self.answer


class Launch(IsolatedAsyncioTestCase):
    def setUp(self):
        self.client = Client()
        self.core = Core.__new__(Core)
        self.core.locked = False
        self.core.accounts = NS(current='a', services={'a': NS(backend=NS(client=self.client))})
        self.events = []
        self.core.emit = lambda *event: self.events.append(event)

    async def launch(self, **params):
        return await self.core.api_mini_app_open('a', 'ios', THEME, **params)

    async def session(self, opened, action='prolong', data=None):
        answer = await self.core.api_mini_app_session('a', opened['session'], action, data)
        return answer['active']

    def key(self, simple=False):
        if simple:
            key = types.KeyboardButton('Choose', types.ButtonTypeSimpleWebView(APP))
            markup = types.ReplyKeyboardMarkup([types.KeyboardButtonRow([
                types.KeyboardButton('Text', types.ButtonTypeDefault()), key])])
        else:
            key = types.KeyboardInlineButton('Choose', types.InlineButtonTypeWebView(APP))
            markup = types.ReplyInlineMarkup([types.KeyboardInlineButtonRow([key])])

        async def sender():
            return self.client.bot

        self.client.message = NS(id=5, peer_id=types.PeerUser(BOT), reply_markup=markup, get_sender=sender)
        item, = keyboard_json(markup)[0]
        self.assertEqual((item['kind'], item['column']), ('simplewebview', 1) if simple else ('webview', 0))
        return dict(peer=BOT, id=5, row=item['row'], column=item['column'], signature=item['signature'])

    async def test_menu_and_main_shortcut(self):
        self.assertEqual(await self.core.api_mini_app_menu(BOT, 'a'), dict(text='Play', bot='@sky'))
        opened = await self.launch(peer=BOT)
        request = self.client.calls[-1]
        self.assertIsInstance(request, messages.RequestWebViewRequest)
        self.assertTrue(request.from_bot_menu)
        self.assertEqual((request.url, request.platform), (APP, 'ios'))
        self.assertEqual(json.loads(request.theme_params.data), {'bg_color': '#121212', 'button_text_color': '#CCAABB'})
        self.assertEqual(opened['url'], SIGNED)
        self.assertNotIn('tgWebAppData', opened['bridge'])
        self.assertNotIn(opened['session'], opened['bridge'])
        self.client.menu = types.BotMenuButtonDefault()
        self.assertEqual(await self.core.api_mini_app_menu(BOT, 'a'), {})
        self.client.bot.bot_has_main_app = True
        self.assertEqual(await self.core.api_mini_app_menu(BOT, 'a'), dict(text='', bot='@sky'))
        await self.launch(peer=BOT)
        self.assertIsInstance(self.client.calls[-1], messages.RequestMainWebViewRequest)

    async def test_list_launch_uses_main_app_even_when_bot_also_has_a_web_menu(self):
        with self.assertRaises(ValueError):
            await self.launch(peer=BOT, main=True)
        self.client.bot.bot_has_main_app = self.client.bot.verified = True
        result = await self.launch(peer=BOT, main=True)
        self.assertTrue(result['verified'])
        self.assertIsInstance(self.client.calls[-1], messages.RequestMainWebViewRequest)
        with self.assertRaises(ValueError):
            await self.launch(peer=BOT, main=True, link='https://t.me/sky?startapp=x')

    async def test_web_isolated_view_accepts_only_the_verified_main_bot_route(self):
        self.client.bot.bot_has_main_app = True
        result = await self.core.api_mini_app_open('a', 'web', THEME, peer=BOT, main=True)
        self.assertTrue(result['session'])
        self.assertEqual(self.client.calls[-1].platform, 'web')
        with self.assertRaises(ValueError):
            await self.core.api_mini_app_open('a', 'web', THEME, peer=BOT)

    async def test_restricted_bots_and_messages_do_not_launch(self):
        key = self.key()
        for restricted in (self.client.message, self.client.bot):
            self.core.restriction = lambda *items: 'Restricted' if restricted in items else None
            with self.assertRaises(ValueError):
                await self.launch(**key)
        self.assertEqual(await self.core.api_mini_app_menu(BOT, 'a'), {})
        for params in (dict(peer=BOT), dict(link='https://t.me/sky/tiles')):
            with self.assertRaises(ValueError):
                await self.launch(**params)
        self.assertFalse(any(isinstance(call, messages.RequestWebViewRequest) for call in self.client.calls))

    async def test_link_must_resolve_to_the_exact_bot(self):
        for peer in (types.PeerChannel(200), types.PeerUser(BOT + 1)):
            self.client.resolved = peer
            with self.assertRaises(ValueError):
                await self.launch(link='https://t.me/sky?startapp')
        self.assertTrue(all(isinstance(call, functions.contacts.ResolveUsernameRequest) for call in self.client.calls))

    async def test_links_keep_context_and_never_grant_write_access(self):
        await self.launch(link='https://t.me/sky?startapp=ABC&mode=compact')
        request = self.client.calls[-1]
        self.assertIsInstance(request, messages.RequestMainWebViewRequest)
        self.assertEqual((request.start_param, request.compact, request.peer.user_id), ('ABC', True, BOT))
        result = await self.core.api_mini_app_open('a', 'android', THEME, GROUP, 'https://t.me/sky/tiles?mode=fullscreen')
        resolve, request = self.client.calls[-2:]
        self.assertIsInstance(resolve, messages.GetBotAppRequest)
        self.assertEqual(resolve.app.short_name, 'tiles')
        self.assertIsInstance(request, messages.RequestAppWebViewRequest)
        self.assertEqual((result['title'], request.platform, request.app.id, request.peer.channel_id),
                         ('Tiles', 'android', 8, 32111))
        self.assertTrue(request.fullscreen)
        self.assertFalse(request.write_allowed)

    async def test_a_chat_telegram_never_finds_does_not_hang_the_launch(self):
        """A link opened from a chat, or a message button, looks the chat up; without a reply it gives up."""
        key = self.key()
        found = self.client.get_input_entity
        lookups = []

        async def silent(target):
            lookups.append(target)
            if target in (GROUP, BOT):
                await asyncio.sleep(3600)
            return await found(target)

        self.client.get_input_entity = silent
        with patch.object(mini_apps, 'LOOKUP_TIMEOUT', 0.01):
            for params in (dict(peer=GROUP, link='https://t.me/sky/tiles'), key):
                with self.assertRaises(asyncio.TimeoutError):
                    await self.launch(**params)
        self.assertFalse(any(isinstance(call, (messages.RequestAppWebViewRequest, messages.RequestWebViewRequest))
                             for call in self.client.calls))
        self.assertEqual(getattr(self.core, '_mini_sessions', {}), {})

    async def test_validate_inline_and_close_only_matching_query(self):
        key = self.key()
        for overrides in (dict(id=6), dict(column=-1), dict(row=3), dict(signature='abcd'), dict(signature=None),
                          dict(peer=GROUP), dict(link='https://t.me/sky?startapp')):
            with self.assertRaises(ValueError):
                await self.launch(**(key | overrides))
        self.assertEqual(self.client.calls, [])
        opened = await self.launch(**key)
        self.assertIsInstance(self.client.calls[-1], messages.RequestWebViewRequest)
        self.assertFalse(self.client.calls[-1].from_bot_menu)
        with self.assertRaises(ValueError):
            await self.session(opened, 'send', 'unrelated')
        self.assertTrue(await self.session(opened))
        self.assertEqual(self.client.calls[-1].query_id, 1234)
        self.client.answer.query_id = 5678
        other = await self.launch(**key)
        handler, = self.client.handlers
        await handler(types.UpdateWebViewResultSent(1234))
        self.assertEqual(self.events, [('mini_app_closed', {'session': opened['session']})])
        self.assertFalse(await self.session(opened))
        self.assertTrue(await self.session(other))
        self.client.expired = True
        self.assertFalse(await self.session(other))
        self.assertFalse(await self.session(other))

    async def test_only_once_simple_keyboard_and_utf8_limit(self):
        self.client.answer.query_id = None
        opened = await self.launch(**self.key(True))
        self.assertTrue(opened['simple'])
        self.assertIsInstance(self.client.calls[-1], messages.RequestSimpleWebViewRequest)
        self.assertTrue(await self.session(opened))
        with self.assertRaises(ValueError):
            await self.session(opened, 'send', '🐦'*1025)
        results = await asyncio.gather(*(self.session(opened, 'send', 'one') for _ in range(5)),
                                       return_exceptions=True)
        self.assertEqual(results.count(False), 1)
        self.assertEqual(sum(isinstance(value, ValueError) for value in results), 4)
        expired = await self.launch(**self.key(True))
        self.core._mini_sessions[expired['session']].updated -= 181
        with self.assertRaisesRegex(ValueError, 'Expired'):
            await self.session(expired, 'send', 'late')
        sent, = [req for req in self.client.calls if isinstance(req, messages.SendWebViewDataRequest)]
        self.assertEqual((sent.button_text, sent.data), ('Choose', 'one'))
        self.assertFalse(await self.session(opened, 'close'))

    async def test_expiry_account_replacement_lock_and_missing_bot(self):
        opened = await self.launch(peer=BOT)
        self.assertFalse(await self.session(opened, 'close'))
        self.assertFalse(await self.session(opened))
        expired = await self.launch(peer=BOT)
        self.core._mini_sessions[expired['session']].updated -= 181
        self.assertFalse(await self.session(expired))
        old = await self.launch(peer=BOT)
        self.core.accounts.services['a'].backend = NS(client=self.client)
        self.assertFalse(await self.session(old))
        with self.assertRaises(ValueError):
            await self.core.api_mini_app_open('other', 'ios', THEME, BOT)
        self.client.before_answer = self.core.invalidate_mini_apps
        with self.assertRaises(ValueError):
            await self.launch(peer=BOT)
        self.client.before_answer = None
        self.client.bot.bot = False
        with self.assertRaises(ValueError):
            await self.launch(link='https://t.me/sky?startapp')
        self.client.bot.bot = True
        self.client.answer.url = 'http://localhost:9876/api'
        with self.assertRaises(ValueError):
            await self.launch(peer=BOT)
        self.core.locked = True
        with self.assertRaises(ValueError):
            await self.launch(peer=BOT)

    @skipUnless(shutil.which('node'), 'Requires Node.js')
    async def test_injected_adapter_for_both_engines_and_untrusted_frames(self):
        opened = await self.launch(peer=BOT)
        runner = r"""
const assert = require('node:assert/strict');
const vm = require('node:vm');
const source = JSON.parse(require('node:fs').readFileSync(0,'utf-8'));
for (const ios of [true,false]) {
  const events = [];
  const port = {postMessage: x => events.push(JSON.parse(x))};
  const window = ios ? {webkit:{messageHandlers:{TeleGraph:port}}} : {TeleGraph:port};
  const env = {window, location: {origin:'https://mini.example.org'}};
  window.top = {};
  vm.runInNewContext(source, env);
  assert.equal(window.TelegramWebviewProxy, undefined);
  window.top = window;
  env.location.origin = 'https://other.example.org';
  vm.runInNewContext(source, env);
  assert.equal(window.TelegramWebviewProxy, undefined);
  env.location.origin = 'https://mini.example.org';
  vm.runInNewContext(source, env);
  const post = window.TelegramWebviewProxy.postEvent;
  post('web_app_ready', 'null');
  post('web_app_setup_main_button', '{"text":"Hoy","is_visible":true}');
  post('web_app_expand');
  post('other', '{}');
  post('web_app_close', 'broken');
  post('web_app_close', 'x'.repeat(40000));
  assert.deepEqual(events,[{eventType:'web_app_ready',eventData:{}},
    {eventType:'web_app_setup_main_button',eventData:{text:'Hoy', is_visible:true}},
    {eventType:'web_app_expand',eventData:{}}]);
}
"""
        subprocess.run(['node', '-e', runner], input=json.dumps(opened['bridge']), text=True, check=True)
