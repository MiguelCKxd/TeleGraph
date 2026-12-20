"""Telegram Mini Apps. Keep MTProto handles and signed launch URLs out of durable state."""
import asyncio
from dataclasses import dataclass
import json
import re
import secrets
import time
from urllib.parse import parse_qsl, urlsplit

# Only this adapter is injected at document start. In particular it knows neither the
# local server URL/token nor the native session handle. Each native receiver independently
# checks the top frame, exact HTTPS origin, event and payload before dispatch.
_BRIDGE = r"""(() => {
  'use strict';
  if (window !== window.top || location.origin !== __ORIGIN__) return;
  const port = window.webkit?.messageHandlers?.TeleGraph || window.TeleGraph;
  if (!port) return;
  const proxy = {postEvent(eventType, payload) {
    if (typeof eventType !== 'string' || !/^web_app_[a-z0-9_]{1,70}$/.test(eventType)) return;
    try {
      if (typeof payload === 'string' && payload.length > 32768) return;
      const eventData = (typeof payload === 'string' && payload ? JSON.parse(payload) : payload) || {};
      if (typeof eventData !== 'object' || Array.isArray(eventData)) return;
      const message = JSON.stringify({eventType, eventData});
      if (message.length <= 32768) port.postMessage(message);
    } catch (_) {}
  }};
  Object.defineProperty(window, 'TelegramWebviewProxy', {value: Object.freeze(proxy)});
})();"""

_RESERVED = set('addlist addtheme share c s iv bg login proxy socks addstickers addemoji joinchat giftcode '
                'boost contact invoice setlanguage confirmphone m nft a k msg msg_url gift premium_offer settings'.split())
_NAME = re.compile(r'[a-zA-Z][a-zA-Z0-9_]{0,31}')
_HOST = re.compile(r'(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z][a-z0-9-]{0,61}[a-z0-9]')
# How long a chat lookup may wait for Telegram (a chat that is not cached asks the server).
LOOKUP_TIMEOUT = 20
_THEME_KEYS = set('bg_color text_color hint_color link_color button_color button_text_color secondary_bg_color '
                  'header_bg_color bottom_bar_bg_color accent_text_color section_bg_color section_header_text_color '
                  'section_separator_color subtitle_text_color destructive_text_color'.split())


def _url(value, limit):
    if (not isinstance(value, str) or not 1 <= len(value) <= limit or
            re.search(r'[\s\\\x00-\x1f\x7f]', value)):
        raise ValueError('Invalid mini app URL')
    parsed = urlsplit(value)
    if not parsed.hostname or parsed.username is not None or not parsed.netloc.isascii():
        raise ValueError('Invalid mini app host')
    return parsed


def _origin(value):
    """Match the origin WebKit and Android use. A Mini App never runs on a local API origin."""
    parsed = _url(value, 65536)
    host = parsed.hostname
    if (parsed.scheme != 'https' or len(host) > 253 or not _HOST.fullmatch(host)
            or host == 'home.arpa' or host.endswith(('.localhost', '.local', '.internal', '.lan', '.home',
                                                     '.home.arpa', '.localdomain'))
            or parsed.port == 0 or parsed.netloc.lower() != host + (f':{parsed.port}' if parsed.port else '')):
        raise ValueError('Invalid mini app origin')
    return 'https://' + host + (f':{parsed.port}' if parsed.port not in (None, 443) else '')


def mini_link(link):
    """Return bot, optional short name, start parameter and mode for both Telegram URI forms."""
    uri = _url(link, 4096)
    args = {}
    for key, value in parse_qsl(uri.query, keep_blank_values=True, max_num_fields=40):
        if key in ('domain', 'appname', 'startapp', 'mode'):
            if key in args:
                raise ValueError('Ambiguous mini app link')
            args[key] = value
    if uri.scheme == 'tg' and uri.netloc.lower() == 'resolve' and uri.path in ('', '/'):
        bot, app = args.get('domain', ''), args.get('appname')
    elif (uri.scheme in ('http', 'https') and
          uri.netloc.lower() in ('telegram.me', 't.me', 'www.telegram.me', 'www.t.me')):
        path = uri.path.removeprefix('/').removesuffix('/').split('/')
        bot, app = path[0], '/'.join(path[1:]) if len(path) > 1 else None
    else:
        raise ValueError('Invalid Telegram link')
    start = args.get('startapp')
    mode = args.get('mode', '')
    if (not _NAME.fullmatch(bot) or bot.lower() in _RESERVED or
            (app is not None and not _NAME.fullmatch(app)) or
            (app is None and start is None) or
            (start is not None and not re.fullmatch(r'[A-Za-z0-9_-]{0,512}', start)) or
            mode not in ('', 'compact', 'fullscreen')):
        raise ValueError('Invalid mini app link')
    return bot, app, start or None, mode


def _theme(mapping):
    from telethon.types import DataJSON
    if not isinstance(mapping, dict):
        raise ValueError('Invalid mini app theme')
    colors = {key: value for key, value in mapping.items() if key in _THEME_KEYS
              and isinstance(value, str) and re.fullmatch(r'#[a-fA-F0-9]{6}', value)}
    return DataJSON(json.dumps(colors, separators=(',', ':')))


@dataclass
class _Session:
    owner: str
    backend: object
    bot: object
    peer: object
    query: int | None
    button: str | None
    updated: float


def public_bot_username(user):
    if not getattr(user, 'bot', False) or getattr(user, 'deleted', False):
        return None
    names = [getattr(user, 'username', None)]
    names.extend(getattr(alias, 'username', None) for alias in getattr(user, 'usernames', None) or ()
                 if getattr(alias, 'active', False))
    return next((name for name in names if isinstance(name, str) and
                 re.fullmatch('[a-zA-Z][a-zA-Z0-9_]{0,31}', name)), None)


def _bot_name(user):
    name = public_bot_username(user)
    return '@' + name if name else str(user.id)


def _require_bot(user):
    if not getattr(user, 'bot', False) or getattr(user, 'deleted', False):
        raise ValueError('Invalid mini app bot')
    return user


async def _bot_menu(client, peer):
    from telethon import types, functions, utils
    full = await client(functions.users.GetFullUserRequest(await client.get_input_entity(peer)))
    user = _require_bot(next((entry for entry in full.users if entry.id == peer), None))
    button = getattr(getattr(full.full_user, 'bot_info', None), 'menu_button', None)
    if isinstance(button, types.BotMenuButton):
        _origin(button.url)
        return user, utils.get_input_user(user), button
    if getattr(user, 'bot_has_main_app', False):
        return user, utils.get_input_user(user), None
    return None


async def _button(client, peer, ident, row, column, signature, restriction):
    from telethon import types, utils
    from tg_ascii.bot_buttons import button_action
    if not isinstance(signature, str) or not re.fullmatch('[a-f0-9]{2,32768}', signature):
        raise ValueError('Invalid bot button')
    ident, row, column = int(ident), int(row), int(column)
    if min(row, column) < 0 or ident <= 0:
        raise ValueError('Invalid bot button')
    message = await client.get_messages(peer, ids=ident)
    if not message or message.id != ident or utils.get_peer_id(message.peer_id) != peer:
        raise ValueError('Missing bot message')
    if restriction(message, getattr(message, 'chat', None)) is not None:
        raise ValueError('Restricted bot message')
    try:
        button = message.reply_markup.rows[row].buttons[column]
    except (AttributeError, IndexError):
        raise ValueError('Missing bot button') from None
    kind, action = button_action(button)
    simple = kind == 'simplewebview'
    markup = types.ReplyKeyboardMarkup if simple else types.ReplyInlineMarkup
    if (kind not in ('webview', 'simplewebview') or not isinstance(message.reply_markup, markup)
            or not secrets.compare_digest(bytes(button).hex(), signature)):
        raise ValueError('Changed bot button')
    _origin(action.url)
    # A message posted via an inline bot can have a human sender.
    via = getattr(message, 'via_bot_id', None)
    user = _require_bot(await client.get_entity(types.PeerUser(via)) if via else await message.get_sender())
    if simple and (peer != user.id or not getattr(message, 'keyboard_applicable', True)):
        raise ValueError('Invalid keyboard')
    bot = utils.get_input_user(await client.get_input_entity(user))
    return user, bot, action.url, button.text if simple else None


class MiniApps:
    """One-time, in-memory grants. No API accepts a web page URL or bot credentials from the page."""

    def invalidate_mini_apps(self):
        # Also invalidates launches still awaiting an RPC, even on a quick lock/unlock.
        self._mini_epoch = getattr(self, '_mini_epoch', 0) + 1
        self.__dict__.pop('_mini_sessions', None)

    def _mini_context(self, account):
        backend = self.backend
        if not account or not backend:
            raise ValueError('No active account')
        self.check_backend_context(account, backend)
        epoch = getattr(self, '_mini_epoch', 0)

        def check():
            self.check_backend_context(account, backend)
            if epoch != getattr(self, '_mini_epoch', 0):
                raise ValueError('Expired mini app')

        return backend, check

    def _watch_mini_apps(self, client):
        from telethon import types, events
        if getattr(client, '_tg_mini_events', False) is True:
            return

        async def sent(update):
            if self.locked or getattr(self.backend, 'client', None) is not client:
                return
            sessions = getattr(self, '_mini_sessions', {})
            for token, state in list(sessions.items()):
                if state.query == update.query_id and state.backend is self.backend and state.owner == self.account:
                    del sessions[token]
                    self.emit('mini_app_closed', {'session': token})

        client.add_event_handler(sent, events.Raw(types.UpdateWebViewResultSent))
        client._tg_mini_events = True

    async def api_mini_app_menu(self, peer, account):
        """Show the current bot's menu button, or an Open App shortcut to its main app."""
        backend, check = self._mini_context(account)
        if int(peer) <= 0:
            return {}
        result = await asyncio.wait_for(_bot_menu(backend.client, int(peer)), 20)
        check()
        if not result or self.restriction(result[0]) is not None:
            return {}
        user, _, button = result
        return {'text': button.text if button else '', 'bot': _bot_name(user)}

    async def api_mini_app_open(self, account, platform, theme, peer=None, link=None, id=None, row=None,
                                column=None, signature=None, main=False):
        """Launch from a Telegram link, the current bot menu or an exact, revalidated message button."""
        from telethon import functions, types, utils
        from tg_ascii.peer_tools import is_secret_peer
        backend, check = self._mini_context(account)
        client = backend.client
        if platform not in ('android', 'ios') and not (platform == 'web' and main is True):
            raise ValueError('Invalid mini app platform')
        params = dict(platform=platform, theme_params=_theme(theme))
        peer = int(peer) if peer is not None else None
        if peer is not None and (not peer or is_secret_peer(peer)):
            raise ValueError('Invalid mini app chat')
        selection = (id, row, column, signature)
        has_button = any(v is not None for v in selection)
        if (type(main) is not bool or main and (link is not None or has_button)
                or link is not None and has_button or link is None and not peer
                or has_button and any(v is None for v in selection)):
            raise ValueError('Ambiguous mini app request')
        messages = functions.messages
        text = title = None
        if link is not None:
            username, app, start, mode = mini_link(link)
            # Resolve the username through Telegram. A local display-name match is never authoritative.
            resolved = await asyncio.wait_for(client(functions.contacts.ResolveUsernameRequest(username)), 20)
            if not isinstance(resolved.peer, types.PeerUser):
                raise ValueError('Invalid mini app bot')
            user = _require_bot(next((entry for entry in resolved.users if entry.id == resolved.peer.user_id), None))
            check()
            if self.restriction(user) is not None:
                raise ValueError('Restricted bot')
            bot = utils.get_input_user(user)
            target = (utils.get_input_peer(user) if peer is None else
                      await asyncio.wait_for(client.get_input_entity(peer), LOOKUP_TIMEOUT))
            params.update(start_param=start, compact=mode == 'compact', fullscreen=mode == 'fullscreen')
            if app:
                check()
                result = await asyncio.wait_for(client(messages.GetBotAppRequest(
                    types.InputBotAppShortName(bot, app), 0)), 20)
                resolved = result.app
                if not isinstance(resolved, types.BotApp) or resolved.short_name.lower() != app.lower():
                    raise ValueError('Missing mini app')
                title = resolved.title
                # Opening an app does not grant permission to message the user.
                request = messages.RequestAppWebViewRequest(target, types.InputBotAppID(
                    resolved.id, resolved.access_hash), **params)
            else:
                request = messages.RequestMainWebViewRequest(target, bot, **params)
        elif main:
            if peer <= 0:
                raise ValueError('Invalid bot')
            user = _require_bot(await asyncio.wait_for(client.get_entity(types.PeerUser(peer)), LOOKUP_TIMEOUT))
            check()
            if user.id != peer or not getattr(user, 'bot_has_main_app', False):
                raise ValueError('Missing main app')
            bot = utils.get_input_user(user)
            target = utils.get_input_peer(user)
            request = messages.RequestMainWebViewRequest(target, bot, **params)
        elif has_button:
            user, bot, url, text = await asyncio.wait_for(_button(client, peer, *selection, self.restriction), 25)
            check()
            target = await asyncio.wait_for(client.get_input_entity(peer), LOOKUP_TIMEOUT)
            if text is not None:
                request = messages.RequestSimpleWebViewRequest(bot, url=url, **params)
            else:
                request = messages.RequestWebViewRequest(target, bot, url=url, **params)
        else:
            if peer <= 0:
                raise ValueError('Invalid menu')
            result = await asyncio.wait_for(_bot_menu(client, peer), 20)
            if not result:
                raise ValueError('Missing bot menu')
            user, bot, button = result
            target = utils.get_input_peer(user)
            request = (messages.RequestWebViewRequest(target, bot, from_bot_menu=True, url=button.url, **params)
                       if button else messages.RequestMainWebViewRequest(target, bot, **params))
        check()
        if self.restriction(user) is not None:
            raise ValueError('Restricted bot')
        answer = await asyncio.wait_for(client(request), 30)
        check()
        origin = _origin(answer.url)
        sessions = self.__dict__.setdefault('_mini_sessions', {})
        now = time.monotonic()
        for key in [key for key, state in sessions.items() if now - state.updated > 180]:
            del sessions[key]
        if len(sessions) >= 16:
            raise ValueError('Too many mini apps')
        if answer.query_id is not None:
            self._watch_mini_apps(client)
        token = secrets.token_urlsafe(24)
        sessions[token] = _Session(account, backend, bot, target, answer.query_id, text, now)
        return dict(session=token, url=answer.url, title=title or utils.get_display_name(user) or _bot_name(user),
                    bot=_bot_name(user), verified=bool(getattr(user, "verified", False)), simple=text is not None, fullsize=bool(answer.fullsize),
                    fullscreen=bool(answer.fullscreen), bridge=_BRIDGE.replace('__ORIGIN__', json.dumps(origin)))

    async def api_mini_app_session(self, account, session, action, data=None):
        """Refresh a WebView query, end its session or deliver a simple keyboard's single response."""
        from telethon import functions, errors
        backend, check = self._mini_context(account)
        sessions = getattr(self, '_mini_sessions', {})
        state = sessions.get(session)
        if state and state.owner == account and state.backend is backend:
            if action == 'close' or time.monotonic() - state.updated > 180:
                del sessions[session]
                state = None
        else:
            state = None
        if not state:
            if action == 'send':
                raise ValueError('Expired mini app')
            return {'active': False}
        if action == 'send':
            if state.button is None or not isinstance(data, str) or not 1 <= len(data.encode('utf-8')) <= 4096:
                raise ValueError('Invalid mini app response')
            # Consume before the first await. Concurrent JS events and a lost RPC reply cannot send twice.
            del sessions[session]
            await asyncio.wait_for(backend.client(functions.messages.SendWebViewDataRequest(
                state.bot, state.button, data)), 30)
            check()
            return {'active': False}
        if action != 'prolong':
            raise ValueError('Unknown mini app action')
        if state.query is not None:
            try:
                active = await asyncio.wait_for(backend.client(functions.messages.ProlongWebViewRequest(
                    state.peer, state.bot, state.query)), 20)
            except errors.QueryIdInvalidError:
                active = False
            check()
            if not active:
                sessions.pop(session, None)
        state.updated = time.monotonic()
        return {'active': sessions.get(session) is state}
