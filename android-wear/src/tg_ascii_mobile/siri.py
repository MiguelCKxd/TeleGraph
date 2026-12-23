"""Account-scoped Telegram conversations for the in-app SiriKit delegate."""
import asyncio
import json
import time
import unicodedata
from types import SimpleNamespace

from tg_ascii.secret_chats import is_secret_peer

from .notification_reply import account_allows


def identifier(account, peer, message=None):
    parts = [account, int(peer)]
    if message is not None:
        parts.append(int(message))
    return json.dumps(parts, separators=(',', ':'))


def _transition(core):
    return (getattr(core, 'switching_account', False) or getattr(core, '_push_stopped', False)
            or getattr(getattr(core, 'siri_vocabulary', None), 'suspended', 0)
            or core.account in getattr(core, '_push_logging_out', ()))


def _identity(core):
    return getattr(getattr(core, 'accounts', None), 'identities', {}).get(core.account)


def _scope(core):
    return core.account, id(core.backend), _identity(core), id(getattr(core, 'accounts', None))


def _current(core, scope):
    return not core.locked and core.stage == 'ready' and not _transition(core) and _scope(core) == scope


def _preview(core, account):
    return (core.prefs is not None and account_allows(core, 'notifications', account)
            and account_allows(core, 'notify_preview', account) and core.lock_record() is None)


def _writable(chat):
    from .send_rules import rules
    return getattr(chat, 'member', None) is not False and rules(getattr(chat, 'entity', None))['can_send']


async def _dialogs(client, peers, targets, check):
    """Keep broad searches bounded. Only look up missing, explicitly selected chats."""
    remaining = set(targets)
    count = 0
    async for dialog in client.iter_dialogs(limit=100):
        count += 1
        if targets:
            if dialog.id not in remaining:
                continue
            remaining.remove(dialog.id)
        yield dialog
        if targets and not remaining:
            # Drain no more network pages, but keep the caller's final authority check.
            return
    if count < 100 or not remaining:
        return
    from telethon import functions, types, utils
    for peer in sorted(remaining):
        check()
        entity = await client.get_input_entity(peer)
        check()
        if utils.get_peer_id(entity) != peer:
            continue
        result = await client(functions.messages.GetPeerDialogsRequest([types.InputDialogPeer(entity)]))
        check()
        for row in result.dialogs:
            if utils.get_peer_id(row.peer) == peer:
                source = next((item for item in [*result.users, *result.chats] if utils.get_peer_id(item) == peer), None)
                yield SimpleNamespace(id=peer, name=peers[peer].name, entity=source,
                                      dialog=row, unread_count=row.unread_count)
                break


async def perform(core, request, protected_data_available):
    """Run on the core loop. Incoming message searches never mark anything read."""
    while core.stage == 'loading' and not core.locked and not _transition(core) and protected_data_available():
        ready = getattr(core, '_push_ready', None)
        if ready is None or ready.is_set():
            await asyncio.sleep(.1)
        else:
            await ready.wait()
    account, backend = core.account, core.backend
    scope = _scope(core)

    def check():
        if not _current(core, scope) or not protected_data_available():
            raise PermissionError('Open and unlock TeleGraph.')

    check()
    op = request['op']
    from_notification = 'notificationRoutes' in request
    if from_notification and (not request['notificationRoutes'] or not _preview(core, account)):
        return []
    # after_login publishes ready before the first dialog refresh. Join that
    # account's shared read only on a cold miss. Never resolve from another slot.
    if not core.chats and backend is not None and getattr(core, 'refresh_chats', None):
        await core.refresh_chats()
        check()
        if from_notification and not _preview(core, account):
            return []
    peers = {chat.id: chat for chat in core.chats if not is_secret_peer(chat.id)}

    def decode(value, length):
        if not isinstance(value, str):
            raise ValueError('The conversation is unavailable.')
        # Communication notifications donate "<Telegram user>:<peer>", while
        # our vocabulary and INMessage results use the JSON account slot.
        user = scope[2]
        if length == 2 and type(user) is int and user > 0 and value.startswith(f'{user}:'):
            peer = int(value.split(':', 1)[1])
            if peer in peers and value == f'{user}:{peer}':
                return [account, peer]
            raise ValueError('The conversation is unavailable.')
        parts = json.loads(value)
        if (not isinstance(parts, list) or len(parts) != length or parts[0] != account
                or type(parts[1]) is not int or parts[1] not in peers
                or (length == 3 and (type(parts[2]) is not int or not 0 < parts[2] <= 0x7fffffff))):
            raise ValueError('The conversation is unavailable.')
        return parts

    if op == 'resolve':
        def normalize(text):
            return unicodedata.normalize('NFC', text.strip().casefold())
        if request.get('id'):
            try:
                keys = [decode(request['id'], 2)[1]]
            except ValueError:
                return []
        else:
            name = normalize(request.get('name', ''))
            keys = (key for key, chat in peers.items() if name and chat.name and normalize(chat.name) == name)
        results = [{'id': identifier(account, key), 'name': peers[key].name}
                   for key in keys if _writable(peers[key])]
        check()
        return results

    if backend is None:
        raise ConnectionError('Connect to Telegram.')
    if op == 'send':
        _, peer = decode(request['conversation'], 2)
        if request.get('recipient') and decode(request['recipient'], 2)[1] != peer:
            raise ValueError('Conflicting recipients.')
        if not _writable(peers[peer]):
            raise PermissionError('The conversation is read-only.')
        content = request['text']
        if not isinstance(content, str) or not content.strip() or len(content) > 4096:
            raise ValueError('Invalid message.')
        # Use the bound client: Siri must report success only after Telegram accepts it.
        check()
        await backend.send(peer, content)
        return {}
    if op == 'read':
        maximum = {}
        for token in request['ids']:
            _, peer, msg = decode(token, 3)
            maximum[peer] = max(msg, maximum.get(peer, 0))
        if not maximum:
            raise ValueError('Select a message.')
        for peer, msg in maximum.items():
            check()
            await backend.mark_read(peer, msg)
        return {}
    if op != 'search':
        raise ValueError('Unsupported action.')
    requested = {decode(token, 2)[1] for token in request.get('conversations', [])}
    ids = {tuple(decode(token, 3)[1:]) for token in request.get('ids', [])}
    if from_notification:
        identity = scope[2]
        if type(identity) is not int or identity <= 0:
            return []
        selected = {(peer, msg) for route in request['notificationRoutes']
                    if isinstance(route, list) and len(route) == 3 and all(type(item) is int for item in route)
                    for user, peer, msg in [route] if user == identity and peer in peers and 0 < msg <= 0x7fffffff}
        ids = ids & selected if ids else selected
        if not ids:
            return []
    # SiriKit supplies searchTerms, not a Telegram-specific mention flag.
    # Filter only rows in the authorized conversation or notification set.
    # Do not broaden an arbitrary free-text query into a cross-chat search.
    from tg_ascii.i18n import tr
    terms = [term.casefold() for term in request.get('terms', [])]
    markers = {'mentions', 'menciones', tr('Mentions').casefold(), '@'}
    mentions = bool(requested or ids) and any(t in markers for t in terms)
    if mentions:
        terms = [term for term in terms if term not in markers]
    records = []
    targets = {peer for peer, _ in ids} if ids else requested
    if requested and ids:
        targets &= requested
        if not targets:
            return []
    async for dialog in _dialogs(backend.client, peers, targets, check):
        check()
        if dialog.id not in peers or (requested and dialog.id not in requested):
            continue
        if (request.get('unread') and not dialog.unread_count
                and not (mentions and getattr(dialog.dialog, 'unread_mentions_count', 0))):
            continue
        if from_notification:
            policy = await backend.notification_policy(dialog.id, platform='iOS')
            check()
            if not policy['enabled'] or not policy['preview'] or not _preview(core, account):
                continue
        options = {'ids': [msg for peer, msg in ids if peer == dialog.id]} if ids else {'limit': 20}
        async for raw in backend.client.iter_messages(dialog.id, **options):
            # Discard unusable rows before the synchronous UIKit hop. Recheck
            # device protection for each candidate and before any result leaves.
            if raw is None or raw.out or (ids and (dialog.id, raw.id) not in ids):
                continue
            check()
            # Apply the same protection to all Siri routes (including exact
            # notification IDs), not only the mentions shortcut. Check the
            # source and sender again before exposing a preview in the car.
            origins = (raw, getattr(dialog, 'entity', None), getattr(raw, 'chat', None), getattr(raw, 'sender', None),
                       getattr(peers[dialog.id], 'entity', None), peers[dialog.id])
            if (any(getattr(item, 'noforwards', False) or getattr(item, 'protected', False) for item in origins)
                    or getattr(raw, 'ttl_period', None) or getattr(raw, 'expires_at', None)
                    or getattr(getattr(raw, 'media', None), 'ttl_seconds', None)
                    or getattr(getattr(raw, 'media', None), 'spoiler', False)
                    or any(type(e).__name__ == 'MessageEntitySpoiler' for e in getattr(raw, 'entities', None) or ())):
                continue
            if mentions:
                if not getattr(raw, 'mentioned', False) or (request.get('unread') and not getattr(raw, 'media_unread', False)):
                    continue
            elif request.get('unread') and raw.id <= dialog.dialog.read_inbox_max_id:
                if ids:
                    continue
                break
            restrict = getattr(core, 'restriction', None)
            if restrict and restrict(raw, getattr(raw, 'chat', None), getattr(dialog, 'entity', None),
                                     getattr(peers[dialog.id], 'entity', None)) is not None:
                continue
            text = raw.raw_text
            if not text:
                from .shared_poll import shared_poll
                text = shared_poll(raw)
            if not text or any(term not in text.casefold() for term in terms):
                continue
            message = backend.message(raw)
            if getattr(raw, 'mentioned', False) and getattr(raw, 'media_unread', False):
                text = tr('Mention') + ' · ' + text
            records.append({'id': identifier(account, dialog.id, raw.id), 'chat': identifier(account, dialog.id),
                            'name': message.sender or dialog.name, 'text': text, 'date': raw.date.timestamp(),
                            'sender': identifier(account, raw.sender_id or dialog.id)})
            if len(records) == 20:
                check()
                return records if not from_notification or _preview(core, account) else []
    check()
    return records if not from_notification or _preview(core, account) else []


def install(app):
    from rubicon.objc import Block, ObjCClass, ObjCInstance, objc_id
    from toga_iOS.app import PythonAppDelegate  # register the native class before adding selectors

    def dispatch(pointer):
        native = ObjCInstance(pointer)
        deadline = time.monotonic() + 20
        try:
            request = json.loads(str(native.payloadJSON))
            core = app.core
            initial = _scope(core) if core.stage == 'ready' else None

            async def run():
                if initial is not None and not _current(core, initial):
                    raise PermissionError('Account changed.')
                def available():
                    return bool(native.canAccessProtectedData) and time.monotonic() < deadline

                async with asyncio.timeout(deadline - time.monotonic()):
                    result = await perform(core, request, available)
                    return json.dumps(result), _scope(core)

            future = asyncio.run_coroutine_threadsafe(run(), core.loop)
        except Exception:
            native.finishJSON_(None)
            return

        def completed(future):
            try:
                reply, scope = future.result()
            except Exception:
                reply = None

            def finish():
                # Even an already serialized reply can be stale by the time
                # UIKit drains the main queue. A completed send stays acknowledged.
                value = reply
                try:
                    if value and request['op'] in ('resolve', 'search'):
                        if (time.monotonic() >= deadline or app.core is not core or not _current(core, scope)
                                or ('notificationRoutes' in request and not _preview(core, scope[0]))):
                            value = None
                except Exception:
                    value = None
                native.finishJSON_(value)

            app.on_main_thread(finish)

        future.add_done_callback(completed)

    try:
        handler = ObjCClass('TGVoiceHandler')
    except NameError:
        # A source-only Briefcase update can precede rebuilding the native target.
        print('SiriKit requires rebuilding the iOS project.')
        return
    app._siri_dispatch = Block(dispatch, None, objc_id)
    handler.install_(app._siri_dispatch)
