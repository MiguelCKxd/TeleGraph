"""TG-ASCII on Apple Watch with its own Telegram connection (complex feature).

The watch runs Telethon itself, so it keeps working with the iPhone off. Its
session is its own. The login token can be approved by the companion app or
scanned from the watch in another signed-in Telegram app.

watchOS only allows URLSession networking, so MTProto goes over Telegram's
HTTP transport (POST http://<dc>:80/api) through URLSession (rubicon).

Swift calls start(folder) once and request(json) -> json from a background
queue (PythonBridge.c).
"""
import asyncio
import json
import os
import sys
import threading
import time

_loop = _client = _qr = _secret_mgr = None
_root = ''
# App Store build only: Telegram's ignore_restriction_reasons, once per session (store_restrictions.py).
_ignored_restrictions = None


def start(root):
    global _loop, _root
    if _loop is None:
        _root = root
        os.makedirs(root, exist_ok=True)
        loop = asyncio.new_event_loop()
        try:
            threading.Thread(target=loop.run_forever, name='tgwatch', daemon=True).start()
        except RuntimeError:
            loop.close()
            raise
        _loop = loop
    return 'ok'


def request(text):
    future = None
    try:
        body = json.loads(text)
        if 'peer' in body and not body.get('account'):
            raise PermissionError('The active account changed.')
        timeout = float(body.get('timeout', 60))
        if body.get('op') == 'login_wait':
            timeout += 15  # Allow the last Telegram request to complete.
        future = asyncio.run_coroutine_threadsafe(_handle(body), _loop)
        result = future.result(timeout=timeout)
    except Exception as exc:  # The watch shows the message.
        if future is not None and not future.done():
            future.cancel()
        result = {'error': _describe(exc)}
    return json.dumps(result, ensure_ascii=False, default=str)


def _describe(exc):
    text = str(exc) or type(exc).__name__
    return text if len(text) < 200 else text[:200]


# -- MTProto over URLSession -----------------------------------------------------------
PATH = os.environ.get('TGW_HTTP_PATH', 'apiw1')


def _url_session_connection():
    from telethon.network.connection.connection import Connection

    class ConnectionURLSession(Connection):
        """Telegram's HTTP transport, one POST per packet, sent with URLSession."""
        packet_codec = None

        def __init__(self, ip, port, dc_id, **kwargs):
            super().__init__(ip, 80, dc_id, **kwargs)  # HTTP transport: port 80
            self._pending = set()

        async def _connect(self, timeout=None, ssl=None):
            self._answers = asyncio.Queue()
            self._loop_ref = asyncio.get_running_loop()

            class Writer:
                def write(self, data): pass
                async def drain(self): pass
                def close(self): pass
                async def wait_closed(self): pass
            self._writer = Writer()

        def _send(self, data):
            from rubicon.objc import Block, ObjCClass, ObjCInstance, objc_id
            import ctypes
            # HTTPS to Telegram Web's HTTP endpoint (watchOS allows only URLSession,
            # and App Transport Security only TLS).
            name = {1: 'pluto', 2: 'venus', 3: 'aurora', 4: 'vesta', 5: 'flora'}.get(self._dc_id, 'venus')
            request = ObjCClass('NSMutableURLRequest').requestWithURL_(
                ObjCClass('NSURL').URLWithString_(f'https://{name}.web.telegram.org/{PATH}'))
            request.HTTPMethod = 'POST'
            request.HTTPBody = ObjCClass('NSData').dataWithBytes_length_(data, len(data))
            request.setValue_forHTTPHeaderField_('application/x-www-form-urlencoded', 'Content-Type')
            request.timeoutInterval = 30.0
            loop, answers = self._loop_ref, self._answers

            def done(body, response, error):
                if error:
                    result = ConnectionError(str(ObjCInstance(error).localizedDescription))
                elif body:
                    payload = ObjCInstance(body)
                    result = ctypes.string_at(payload.bytes, payload.length) if payload.length else b''
                else:
                    result = b''
                loop.call_soon_threadsafe(answers.put_nowait, result)
                self._pending.discard(block)
            block = Block(done, None, objc_id, objc_id, objc_id)
            self._pending.add(block)
            ObjCClass('NSURLSession').sharedSession.dataTaskWithRequest_completionHandler_(request, block).resume()

        async def _recv(self):
            while True:
                answer = await self._answers.get()
                if isinstance(answer, Exception):
                    raise IOError(str(answer))
                if answer:  # An empty body carries nothing.
                    return answer

    return ConnectionURLSession


def _websocket_connection():
    """Telegram Web's transport: obfuscated MTProto over wss://<dc>.web.telegram.org/apiws,
    with URLSessionWebSocketTask (allowed on watchOS, full duplex like TCP)."""
    import ctypes
    from rubicon.objc import Block, ObjCClass, ObjCInstance, objc_id
    from telethon.network.connection.tcpobfuscated import ConnectionTcpObfuscated
    NAMES = {1: 'pluto', 2: 'venus', 3: 'aurora', 4: 'vesta', 5: 'flora'}

    def nsdata(data):
        return ObjCClass('NSData').dataWithBytes_length_(bytes(data), len(data))

    def pybytes(data):
        return ctypes.string_at(data.bytes, data.length) if data is not None and data.length else b''

    class Writer:
        def __init__(self, task, loop):
            self.task, self.loop, self.buffer, self.blocks = task, loop, bytearray(), set()

        def write(self, data):
            self.buffer += data

        async def drain(self):
            if not self.buffer:
                return
            data, self.buffer = bytes(self.buffer), bytearray()
            future = self.loop.create_future()

            def sent(error):
                result = None if not error else ConnectionError(str(ObjCInstance(error).localizedDescription))
                self.loop.call_soon_threadsafe(lambda: future.done() or (future.set_exception(result) if result else future.set_result(True)))
                self.blocks.discard(block)
            block = Block(sent, None, objc_id)
            self.blocks.add(block)
            message = ObjCClass('NSURLSessionWebSocketMessage').alloc().initWithData_(nsdata(data))
            self.task.sendMessage_completionHandler_(message, block)
            await asyncio.wait_for(future, 30)

        def close(self):
            try:
                self.task.cancelWithCloseCode_reason_(1000, None)
            except Exception:
                pass

        async def wait_closed(self):
            pass

    class ConnectionWebSocket(ConnectionTcpObfuscated):
        async def _connect(self, timeout=None, ssl=None):
            loop = asyncio.get_running_loop()
            self._reader = asyncio.StreamReader()
            reader = self._reader
            url = ObjCClass('NSURL').URLWithString_(f'wss://{NAMES.get(self._dc_id, "venus")}.web.telegram.org/apiws')
            task = ObjCClass('NSURLSession').sharedSession.webSocketTaskWithURL_protocols_(
                url, ObjCClass('NSArray').arrayWithObject_('binary'))
            self._writer = Writer(task, loop)
            holder = {}

            def received(message, error):
                if error or not message:
                    loop.call_soon_threadsafe(reader.feed_eof)
                    return
                data = pybytes(ObjCInstance(message).data)
                if data:
                    loop.call_soon_threadsafe(reader.feed_data, data)
                task.receiveMessageWithCompletionHandler_(holder['block'])
            holder['block'] = Block(received, None, objc_id, objc_id)
            self._receive_block = holder['block']
            task.resume()
            task.receiveMessageWithCompletionHandler_(holder['block'])
            self._codec = self.packet_codec(self)
            self._init_conn()
            await self._writer.drain()

    return ConnectionWebSocket


_link_lock = None


async def _login_wait(client, timeout):
    global _link_lock
    if _link_lock is None:
        _link_lock = asyncio.Lock()
    async with _link_lock:
        if await client.is_user_authorized():
            return {'state': 'ready'}
        return await _login_wait_locked(client, timeout)


async def _login_wait_locked(client, timeout):
    """Wait until the phone accepts the login token. Over the HTTP transport the
    'token accepted' update can arrive late or never, so also ask Telegram
    every few seconds (exporting the token again returns success once accepted)."""
    from telethon import errors, functions, types
    from _app_credentials import API_ID, API_HASH
    deadline = time.monotonic() + timeout
    while True:
        try:
            await _qr.wait(timeout=3)
            return {'state': 'ready'}
        except errors.SessionPasswordNeededError:
            return {'state': 'password'}
        except asyncio.TimeoutError:
            pass
        try:
            result = await client(functions.auth.ExportLoginTokenRequest(API_ID, API_HASH, except_ids=[]))
            if isinstance(result, types.auth.LoginTokenMigrateTo):
                await client._switch_dc(result.dc_id)
                result = await client(functions.auth.ImportLoginTokenRequest(result.token))
            if isinstance(result, types.auth.LoginTokenSuccess):
                await client._on_login(result.authorization.user)
                return {'state': 'ready'}
        except errors.SessionPasswordNeededError:
            return {'state': 'password'}
        if time.monotonic() > deadline:
            return {'state': 'expired'}


_connect_lock = None


async def _ensure_client():
    """5.1: the watch sends its requests side by side; only one of them creates and connects the client."""
    global _connect_lock
    if _client is not None and _client.is_connected() and _secret_mgr is not None:
        return _client
    if _connect_lock is None:
        _connect_lock = asyncio.Lock()
    async with _connect_lock:
        return await _ensure_client_locked()


async def _ensure_client_locked():
    global _client, _secret_mgr
    if _client is None:
        from telethon import TelegramClient
        from _app_credentials import API_ID, API_HASH
        options = {}
        transport = os.environ.get('TGW_TRANSPORT', '')
        if transport == 'websocket':
            options['connection'] = _websocket_connection()
        elif transport == 'http':
            options['connection'] = _url_session_connection()
        from rubicon.objc import ObjCClass
        bundle = ObjCClass('NSBundle').mainBundle
        version = str(bundle.objectForInfoDictionaryKey_('CFBundleShortVersionString'))
        _client = TelegramClient(os.path.join(_root, 'watch'), API_ID, API_HASH, device_model='TG-ASCII Apple Watch',
                                 system_version='watchOS', app_version=version, **options)
    if not _client.is_connected():
        await asyncio.wait_for(_client.connect(), 40)
    if _secret_mgr is None:
        try:
            from tg_ascii.secret_chats import SecretChatManager
            _secret_mgr = SecretChatManager(_client, account='watch', root=_root)
        except Exception:
            _secret_mgr = False
    return _client


def _clock(date):
    if date is None:
        return ''
    return time.strftime('%H:%M', time.localtime(date.timestamp()))


def _restricted(*items):
    """App Store build: Telegram's text for content it restricts on iOS, else None."""
    try:
        from .store_restrictions import restriction
    except ImportError:  # Only the packaged watch app has it (tools/add_watch_target.py).
        return None
    text = restriction(*items, ignored=_ignored_restrictions or frozenset())
    if text is None:
        return None
    return text or ('No disponible' if os.environ.get('TGWATCH_LANGUAGE') == 'es' else 'Unavailable')


async def _load_restrictions(client):
    global _ignored_restrictions
    try:
        from .store_restrictions import active, ignored_reasons
    except ImportError:
        return
    if not active() or _ignored_restrictions is not None:
        return
    try:
        from telethon import functions
        _ignored_restrictions = ignored_reasons(await client(functions.help.GetAppConfigRequest(hash=0)))
    except Exception:
        pass


def _private(message):
    return bool(getattr(message, 'noforwards', False) or getattr(getattr(message, 'chat', None), 'noforwards', False)
                or getattr(message, 'ttl_period', None) or getattr(getattr(message, 'media', None), 'ttl_seconds', None))


def _text(message):
    if _private(message):
        return '🔒'
    hidden = _restricted(message, getattr(message, 'chat', None))
    if hidden is not None:
        return hidden
    text = message.message or ''
    if message.media is not None:
        kind = type(message.media).__name__.replace('MessageMedia', '')
        text = f'[{kind}] {text}'.strip()
    return text


def _message_features(message, peer, client):
    if _private(message):
        return {'protected': True}
    if _restricted(message, getattr(message, 'chat', None)) is not None:
        return {'ordinary_text': True}
    from .watch_messages import metadata
    return metadata(message, peer, client)


def _you():
    """The sender of your own messages when Telegram does not name it, in the watch's language."""
    return 'Tú' if os.environ.get('TGWATCH_LANGUAGE') == 'es' else 'You'


def _chat_preview(dialog):
    if getattr(dialog.entity, 'noforwards', False):
        return ''
    hidden = _restricted(dialog.entity)
    if hidden is not None:
        return hidden
    return _text(dialog.message) if dialog.message else ''


async def _handle(body):
    op = body.get('op')
    os.environ['TGWATCH_LANGUAGE'] = 'es' if body.get('interface_language') == 'es' else 'en'
    if op == 'news_close':
        from .watch_news import watch_news_request
        # Closing only releases local memory, even with no transport or login.
        return await watch_news_request(sys.modules[__name__], None, None, body)
    client = await _ensure_client()
    # ChatItem carries its original owner, including when restored from disk.
    # Check before touching the client and again after any suspension.
    if op in ('avatar', 'message_dates', 'move_pin', 'linked_discussion', 'voice', 'topics', 'messages',
              'translate', 'send', 'secret_info', 'secret_ttl', 'secret_start') and 'account' in body:
        uid = getattr(client, '_self_id', None) or getattr(await client.get_me(), 'id', None)

        def validate():
            if (not uid or client is not _client or body['account'] != f'watch:{uid}'
                    or getattr(client, '_self_id', uid) not in (None, uid)):
                raise PermissionError('The active account changed.')

        validate()
        result = await _dispatch(client, body, validate)
        validate()
        return result
    return await _dispatch(client, body, lambda: None)


async def _dispatch(client, body, validate):
    global _client, _qr, _secret_mgr, _ignored_restrictions
    from telethon import errors
    op = body.get('op')
    if op == 'status':
        authorized = await client.is_user_authorized()
        name = ''
        if authorized:
            me = await client.get_me()
            name = ' '.join(part for part in (me.first_name, me.last_name) if part)
        return {'authorized': authorized, 'name': name}
    if op == 'login_start':
        if await client.is_user_authorized():
            return {'url': '', 'authorized': True}
        _qr = await client.qr_login()
        result = {'url': _qr.url}
        if body.get('matrix'):
            from qrcode import QRCode

            code = QRCode(border=4)
            code.add_data(_qr.url)
            result['matrix'] = code.get_matrix()
        return result
    if op == 'login_wait':
        return await _login_wait(client, float(body.get('timeout', body.get('wait', 60))))
    if op == 'password':
        await client.sign_in(password=str(body.get('password', '')))
        return {'state': 'ready'}
    if op == 'logout':
        if not await client.log_out():
            return {'ok': False}
        if _secret_mgr:
            _secret_mgr.purge_all()
        _client = _qr = _secret_mgr = _ignored_restrictions = None
        sys.modules[__name__]._watch_news = None
        return {'ok': True}
    if op in ('news', 'news_source', 'news_ad', 'news_options'):
        from .watch_news import watch_news_request
        me = getattr(client, '_self_id', None)
        if not me:
            user = await client.get_me()
            me = getattr(user, 'id', None)
        owner = f'watch:{me}'
        if not me or body.get('account', owner) != owner:
            raise PermissionError('The active account changed.')
        if op == 'news_options':
            from .watch_news import news_options
            def check_news():
                if client is not _client:
                    raise PermissionError('The active account changed.')
            return await news_options(client, owner, body, check_news)
        result = await watch_news_request(sys.modules[__name__], client, owner, body)
        if client is not _client:
            raise PermissionError('The active account changed.')
        return result
    if op in ('stories', 'story_preview', 'story_seen', 'story_react', 'story_reply'):
        # 3.5 (11): the same story requests the phone answers (watch_stories ships next to this file).
        from .watch_stories import watch_stories_request
        me = getattr(client, '_self_id', None)
        if not me:
            me = getattr(await client.get_me(), 'id', None)
        if not me or body.get('account', f'watch:{me}') != f'watch:{me}':
            raise PermissionError('The active account changed.')
        result = await watch_stories_request(client, body, account=f'watch:{me}')
        if client is not _client:
            raise PermissionError('The active account changed.')
        return result
    if op == 'avatar':
        import base64
        data = await client.download_profile_photo(int(body['peer']), bytes, download_big=False)
        return {'image': base64.b64encode(data).decode('ascii')} if data and len(data) <= 40000 else {}
    if op == 'contact_facts':
        from tg_ascii.contact_facts import contact_facts
        me = await client.get_me(input_peer=True)
        if not me or body.get('account') != f'watch:{me.user_id}':
            raise PermissionError('The active account changed.')
        result = await contact_facts(client, int(body['peer']), _secret_mgr)
        if client is not _client:
            raise PermissionError('The active account changed.')
        return result
    if op in ('message_thumbnail', 'message_edit', 'greeting', 'send_greeting', 'bot_link'):
        from .watch_messages import perform, greeting, bot_link
        uid = getattr(client, '_self_id', None) or getattr(await client.get_me(), 'id', None)
        def valid():
            if not uid or client is not _client or body.get('account') != f'watch:{uid}':
                raise PermissionError('The active account changed.')
        def restricted(item):
            return _restricted(item, getattr(item, 'chat', None)) is not None
        if op == 'bot_link':
            return await bot_link(client, body.get('peer'), valid, restricted)
        if op in ('greeting', 'send_greeting'):
            return await greeting(client, body, valid, restricted, preview=body.get('thumbnail', True) is True)
        return await perform(client, body, valid, restricted)
    if op == 'message_dates':
        from telethon import functions
        target = await client.get_input_entity(int(body['peer']))
        ident = int(body['id'])
        if body.get('group'):
            result = await client(functions.messages.GetMessageReadParticipantsRequest(target, ident))
            return {'readers': sorted(({'id': r.user_id, 'date': r.date.timestamp()} for r in result
                                       if getattr(r, 'date', None)), key=lambda r: r['date'])}
        result = await client(functions.messages.GetOutboxReadDateRequest(target, ident))
        return {'timestamp': result.date.timestamp()}
    if op == 'move_pin':
        from .pin_order import move_pinned
        await move_pinned(client, int(body['peer']), int(body['direction']))
        return {'ok': True}
    if op in ('chats', 'linked_discussion', 'topic_draft', 'poll_votes', 'mentions', 'telegram_panel'):
        uid = getattr(client, '_self_id', None)
        if not uid:
            uid = getattr(await client.get_me(), 'id', None)
        if not uid or client is not _client:
            raise PermissionError('The active account changed.')
        owner = f'watch:{uid}'
    if op in ('topic_draft', 'poll_votes', 'mentions', 'telegram_panel'):
        from .watch_cloud import request

        def valid():
            if (client is not _client or body.get('account') != owner
                    or getattr(client, '_self_id', uid) not in (None, uid)):
                raise PermissionError('The active account changed.')

        valid()
        await _load_restrictions(client)
        result = await request(client, body, valid, lambda item: _restricted(item, getattr(item, 'chat', None)) is not None)
        if op == 'topic_draft' and hasattr(client, '_tgwatch_forums') and ('text' in result or result.get('protected')):
            client._tgwatch_forums.note_draft(body['peer'], body['topic_id'], bool(result.get('text') or result.get('protected')))
        return result
    if op == 'chats':
        await _load_restrictions(client)
        dialogs = await client.get_dialogs(limit=40, folder=0)
        if client is not _client or getattr(client, '_self_id', uid) not in (None, uid):
            raise PermissionError('The active account changed.')
        items = []
        if _secret_mgr:
            for sc in _secret_mgr.list_chats():
                hist = _secret_mgr.history(sc.id)
                items.append({'id': sc.id, 'name': sc.name, 'unread': sc.unread,
                              'preview': hist[-1].text if hist else '', 'kind': 'secret', 'account': owner})
        for dialog in dialogs:
            kind = 'channel' if dialog.is_channel and not dialog.is_group else ('group' if dialog.is_group else 'user')
            bot = {}
            if getattr(dialog.entity, 'bot', False):
                kind = 'bot'
                if _restricted(dialog.entity) is None:
                    from .watch_messages import bot_summary
                    bot = bot_summary(dialog.entity)
            raw = getattr(dialog, 'dialog', None)
            items.append({**bot, 'pinned': bool(dialog.pinned), 'id': dialog.id, 'name': dialog.name or '', 'unread': dialog.unread_count or 0,
                          'unread_mark': bool(getattr(raw, 'unread_mark', False)),
                          'mentions': getattr(raw, 'unread_mentions_count', 0) or 0,
                          'reactions': getattr(raw, 'unread_reactions_count', 0) or 0,
                          'poll_votes': getattr(raw, 'unread_poll_votes_count', 0) or 0,
                          'protected': bool(getattr(dialog.entity, 'noforwards', False)),
                          'forum_as_messages': bool(getattr(raw, 'view_forum_as_messages', False)),
                          'preview': _chat_preview(dialog)[:180], 'kind': kind, 'is_self': dialog.id == uid,
                          'can_send_as': bool(dialog.is_channel),
                          'account': owner, 'forum': bool(getattr(dialog.entity, 'forum', False)), 'has_link': bool(getattr(dialog.entity, 'has_link', False))})
        return sorted(items, key=lambda chat: not chat.get('pinned', False))
    if op == 'linked_discussion':
        from .forum_client import WatchForums
        link = await WatchForums.for_client(client).linked_discussion(int(body['peer']))
        return {'chat': None if not link else {'id': link['peer'], 'name': link['title'], 'kind': link['kind'],
                                               'account': owner, 'forum': link['forum'], 'unread': 0, 'preview': ''}}
    if op == 'voice':
        return await _send_voice(client, body)
    if op in ('topics', 'messages', 'send'):
        if op == 'send':
            text = str(body.get('text', ''))
            if not text.strip() or len(text) > 4096:
                raise ValueError('Invalid message.')
        before = body.get('before')
        if before is not None and (op != 'messages' or type(before) is not int or before <= 0):
            raise ValueError('Invalid message.')
        peer = int(body['peer'])
        topic = body.get('topic_id')
        if op == 'topics' or topic is not None:
            from .forum_client import WatchForums
        if op == 'topics':
            return await WatchForums.for_client(client).forum_topics(peer, cursor=body.get('cursor'), limit=30)
        if topic is not None:
            if type(topic) is not int or not 0 < topic <= 0x7fffffff:
                raise ValueError('Invalid topic.')
            forums = WatchForums.for_client(client)
            if op == 'send':
                await forums.send_text(peer, topic, text)
                return {'ok': True}
            page = await forums.forum_history(peer, topic, before=before or 0, limit=25)
            validate()
            if page and before is None:
                await forums.forum_mark_read(peer, topic, page[-1].id)
            cursor = before or 0
            while len(page) == 25 and all(m.raw.action for m in page):
                oldest = min(m.id for m in page)
                if oldest <= 0 or cursor and oldest >= cursor:
                    raise ConnectionError('Invalid history cursor')
                cursor = oldest
                validate()
                page = await forums.forum_history(peer, topic, before=cursor, limit=25)
                validate()
            return [dict(id=m.id, sender=forums.names.get(m.raw.sender_id) or (_you() if m.outgoing else ''),
                         sender_id=m.raw.sender_id, text=_text(m.raw), time=_clock(m.raw.date), out=m.outgoing,
                         date=m.raw.date.timestamp(), edited_at=m.raw.edit_date.timestamp() if m.raw.edit_date and not m.raw.edit_hide else None,
                         read=m.read, translatable=bool((m.raw.message or '').strip()),
                         **_message_features(m.raw, peer, client)) for m in page if not m.raw.action]
        if -2_000_000_000_000 <= peer <= -1_000_000_000_000 and getattr(await client.get_entity(peer), 'forum', False):
            raise ValueError('Selecciona un tema. / Choose a topic.')
    if op == 'messages':
        if _secret_mgr and peer < -2_000_000_000_000:
            await _secret_mgr.mark_read(peer)
            return [{'id': m.id, 'sender': m.sender, 'text': m.text, 'time': m.time,
                     'out': bool(m.outgoing), 'translatable': False} for m in _secret_mgr.history(peer)[-25:]]
        from telethon import functions, types, utils
        if before is not None and peer < -2_000_000_000_000:
            return []
        messages = await client.get_messages(peer, limit=25, offset_id=before or 0)
        validate()
        latest = max((m.id for m in messages), default=0)
        cursor = before or 0
        while len(messages) == 25 and all(m.action is not None for m in messages):
            oldest = min(m.id for m in messages)
            if oldest <= 0 or cursor and oldest >= cursor:
                raise ConnectionError('Invalid history cursor')
            cursor = oldest
            messages = await client.get_messages(peer, limit=25, offset_id=cursor)
            validate()
        read_max = None
        try:
            info = await client(functions.messages.GetPeerDialogsRequest([
                types.InputDialogPeer(await client.get_input_entity(peer))]))
            if info.dialogs:
                read_max = info.dialogs[0].read_outbox_max_id
        except (OSError, errors.RPCError):
            pass
        validate()
        try:
            if before is None and latest:
                await client.send_read_acknowledge(peer, max_id=latest)
        except Exception:
            pass
        result = []
        for message in reversed(messages):
            if message.action is not None:
                continue
            who = await message.get_sender()
            if who is None and not message.out and (message.is_group or message.is_channel):
                who = await message.get_chat()
            sender_id = utils.get_peer_id(who) if who else message.sender_id
            result.append({'id': message.id, 'sender': utils.get_display_name(who) if who else (_you() if message.out else ''),
                           'sender_id': sender_id, 'color': getattr(getattr(who, 'color', None), 'color', None),
                           'text': _text(message), 'time': _clock(message.date), 'out': bool(message.out),
                           'date': message.date.timestamp(), 'edited_at': message.edit_date.timestamp() if message.edit_date and not message.edit_hide else None,
                           'read': read_max is not None and message.id <= read_max if message.out else None,
                           'translatable': bool((message.message or '').strip()), **_message_features(message, peer, client)})
        return result
    if op == 'translate':
        from .message_translation import translate_rows, watch_language
        language = watch_language(body.get('language') or 'en')
        peer_id = int(body['peer'])
        ids = body.get('ids')
        if (peer_id < -2_000_000_000_000 or not isinstance(ids, list)
                or not 1 <= len(ids) <= 25 or any(type(ident) is not int or ident <= 0 for ident in ids)):
            raise ValueError('Invalid translation request.')
        if body.get('chat') is True and not getattr(await client.get_me(), 'premium', False):
            raise ValueError('Automatic chat translation requires Telegram Premium.')
        peer = await client.get_input_entity(peer_id)
        result = await asyncio.wait_for(translate_rows(client, peer, ids, language), 40)
        return {str(ident): row.text for ident, row in result.items() if row.text}
    if op == 'send':
        peer = int(body['peer'])
        validate()
        if _secret_mgr and peer < -2_000_000_000_000:
            await _secret_mgr.send_text(peer, text)
            return {'ok': True}
        await client.send_message(peer, text, parse_mode=None)
        return {'ok': True}
    if op == 'secret_info' and _secret_mgr:
        return _secret_mgr.session_info(int(body['peer'])) or {'error': 'not_found'}
    if op == 'secret_ttl' and _secret_mgr:
        await _secret_mgr.set_ttl(int(body['peer']), int(body.get('seconds', 0)))
        return _secret_mgr.session_info(int(body['peer'])) or {'error': 'not_found'}
    if op == 'secret_start' and _secret_mgr:
        sc = await _secret_mgr.start_secret_chat(int(body['peer']))
        return {'id': sc.id, 'name': sc.name, 'unread': 0, 'preview': '', 'kind': 'secret'}
    return {'error': 'op'}


async def _send_voice(client, body):
    """3.6: a voice message recorded on the watch, sent by its own connection. The recording is
    Opus in CAF (as the iPhone records), turned into Ogg without re-encoding; an AAC recording
    (a watch without the Opus encoder) goes as an audio file."""
    from pathlib import Path
    from .opus_mux import caf_to_ogg
    source = Path(str(body['path']))
    target = source.with_suffix('.ogg')
    try:
        if not source.name.startswith('voice-') or source.suffix not in ('.caf', '.m4a') or not source.is_file():
            raise ValueError('Invalid recording.')
        peer = int(body['peer'])
        if peer < -2_000_000_000_000:
            raise ValueError('Secret chats cannot receive voice messages from the watch yet.')
        topic = body.get('topic_id')
        if topic is not None and (type(topic) is not int or not 0 < topic <= 0x7fffffff):
            raise ValueError('Invalid topic.')
        if source.suffix == '.caf':
            seconds = caf_to_ogg(source, target)
            if seconds < 0.5:
                raise ValueError('The recording is too short.')
            await client.send_file(peer, str(target), voice_note=True, reply_to=topic)
        else:
            await client.send_file(peer, str(source), reply_to=topic)
        return {'ok': True}
    finally:
        for path in (source, target):
            try:
                path.unlink()
            except OSError:
                pass
