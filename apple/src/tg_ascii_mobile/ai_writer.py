"""Account-bound access to Telegram's AI editor and tone library."""
import asyncio
from collections import OrderedDict
from hashlib import sha256
import json
import re
from urllib.parse import parse_qs, urlsplit

from telethon import TelegramClient, errors, events, functions, types, utils
from tg_ascii.advanced_messaging import limit
from tg_ascii.i18n import tr
from tg_ascii.message_tools import entity_spans, formatted_entities
from tg_ascii.peer_tools import is_secret_peer

from .ai_writer_rich import read_rich, rich_draft


_LANGUAGE = re.compile(r'[a-zA-Z]{2,3}(?:[-_][a-zA-Z0-9]{2,8})*')


def _fingerprint(text):
    return sha256(text.rstrip().encode()).digest()


def _slug(value):
    """Only Telegram's addstyle links, or a pasted bare slug. Never open a supplied URL."""
    value = value.strip()
    if value.startswith('t.me/'):
        value = 'https://' + value
    url = urlsplit(value)
    if url.scheme in ('http', 'https') and url.netloc.lower() in ('t.me', 'telegram.me'):
        prefix = '/addstyle/'
        value = url.path[len(prefix):].rstrip('/') if url.path.startswith(prefix) else ''
    elif url.scheme == 'tg' and url.netloc == 'addstyle' and not url.path:
        names = parse_qs(url.query).get('slug', [])
        value = names[0] if len(names) == 1 else ''
    if not re.fullmatch(r'[a-zA-Z0-9_-]+', value):
        raise ValueError(tr('Enter a tone link'))
    return value


def _limits(backend):
    config = getattr(backend, '_capability_config', None) or {}
    return {'examples': limit(config, 'aicompose_tone_examples_num', 3),
            'title_max': limit(config, 'aicompose_tone_title_length_max', 12),
            'prompt_max': limit(config, 'aicompose_tone_prompt_length_max', 1024)}


def _key(tone):
    if isinstance(tone, types.AiComposeToneDefault):
        return 'default:' + tone.tone
    return 'id:' + str(tone.id)


def _tone_json(tone, saved, authors):
    native = isinstance(tone, types.AiComposeToneDefault)
    creator = not native and bool(tone.creator)
    slug = '' if native else tone.slug
    author = None if native else tone.author_id
    return dict(key=_key(tone), title=tone.title, emoji_id=str(tone.emoji_id or ''), saved=saved,
                creator=creator, slug=slug, link='https://t.me/addstyle/' + slug if slug else '',
                prompt=(tone.prompt or '') if creator else '', display_author=bool(author),
                author=authors.get(author, ''))


def _style_cache(core):
    """Last known settings for a cold, offline launch. No text, prompt or access hash is stored here."""
    if not hasattr(core, '_writing_preferences'):
        cache = {}
        root = getattr(core, 'root', None)
        if root is not None:
            try:
                raw = json.loads((root / 'writing-styles.json').read_text('utf-8'))
                if isinstance(raw, dict):
                    cache = {k: v for k, v in raw.items() if isinstance(v, dict)}
            except (OSError, ValueError):
                pass
        core._writing_preferences = cache
    return core._writing_preferences


def _location(core, account, peer):
    identities = getattr(core.accounts, 'identities', None) or {}
    return sha256(json.dumps([account, identities.get(account), peer]).encode()).hexdigest()


def _remember(core, library, peer):
    cache = _style_cache(core)
    key = _location(core, library.account, peer)
    value = library.describe(peer) if peer in library.styles else None
    if cache.get(key) == value:
        return
    if value:
        cache[key] = value
    else:
        cache.pop(key, None)
    if getattr(core, 'root', None) is not None:
        from tg_ascii.preferences import write_json
        try:
            write_json(core.root / 'writing-styles.json', cache)
        except OSError as error:
            from tg_ascii.recovery import record_failure
            record_failure(core.root, 'writing-styles', error)


class _Library:
    """The access hashes and editable prompts stay with the Telegram connection that supplied them."""
    def __init__(self, account, client):
        self.account = account
        self.client = client
        self.saved = {}
        self.preview = OrderedDict()
        self.authors = {}
        self.hash = None
        self.lock = asyncio.Lock()
        self.styles = {}
        self.applied = {}
        self.reads = {}
        self.loading = {}
        self.watching = False

    def store_style(self, peer, style):
        self.reads.pop(peer, None)  # invalidate older GetPeerDialogs replies
        if (isinstance(style, types.InputAiComposeStyle)
                and not isinstance(style.tone, types.InputAiComposeToneSingleUse)
                and (style.tone or style.emojify or style.proofread or style.to_lang)):
            self.styles[peer] = style
        else:
            self.styles.pop(peer, None)
            self.applied.pop(peer, None)

    def describe(self, peer):
        style = self.styles.get(peer)
        tone = getattr(style, 'tone', None)
        key = ''
        if isinstance(tone, types.InputAiComposeToneDefault) and tone.tone:
            key = 'default:' + tone.tone
        elif isinstance(tone, types.InputAiComposeToneID):
            key = 'id:' + str(tone.id)
        elif isinstance(tone, types.InputAiComposeToneSlug):
            key = next((k for k, item in self.saved.items() if getattr(item, 'slug', '') == tone.slug),
                       'slug:' + tone.slug)
        return dict(enabled=style is not None, tone=key, language=getattr(style, 'to_lang', None) or '',
                    proofread=bool(style and style.proofread), emojify=bool(style and style.emojify))

    def selection(self, values):
        if any(type(values.get(name, False)) is not bool for name in ('proofread', 'emojify')):
            raise ValueError(tr('Always use in this chat'))
        key, language = values.get('tone', ''), values.get('language', '')
        proof, emoji = values.get('proofread'), values.get('emojify')
        if not isinstance(language, str) or language and not _LANGUAGE.fullmatch(language):
            raise ValueError(tr('Translation'))
        if (not isinstance(key, str) or key and key not in self.saved or values.get('prompt')
                or not (key or language or proof or emoji) or proof and (key or language or emoji)):
            raise ValueError(tr('Writing tones'))
        return types.InputAiComposeStyle(proofread=proof or None, emojify=emoji or None,
                                         tone=self.input(key) if key else None, to_lang=language or None)

    def remember(self, tone):
        key = _key(tone)
        self.preview[key] = tone
        self.preview.move_to_end(key)
        if len(self.preview) > 64:
            self.preview.popitem(last=False)

    def authors_from(self, response):
        for user in response.users:
            self.authors[user.id] = ' '.join(filter(None, (getattr(user, 'first_name', None),
                                                            getattr(user, 'last_name', None))))

    def input(self, key, *, writing=False):
        tone = self.saved.get(key) or self.preview.get(key)
        if isinstance(tone, types.AiComposeToneDefault):
            return types.InputAiComposeToneDefault(tone.tone)
        if not tone:
            raise ValueError(tr('Enter a tone link'))
        if writing and key not in self.saved and tone.slug:
            return types.InputAiComposeToneSlug(tone.slug)
        return types.InputAiComposeToneID(tone.id, tone.access_hash)


class _Session:
    def __init__(self, core, account):
        self.core = core
        self.backend = backend = core.backend
        if not account or not backend:
            raise ValueError('No active account')
        core.check_backend_context(account, backend)
        library = getattr(backend, '_ai_tones', None)
        if not library or library.account != account or library.client is not backend.client:
            library = backend._ai_tones = _Library(account, backend.client)
            library.client.add_event_handler(self.tones_changed, events.Raw(types.UpdateAiComposeTones))
        self.library = library

    async def tones_changed(self, update):
        """Refresh after an edit on another device. Recheck the account after any pending mutation."""
        async with self.library.lock:
            try:
                await self.refresh()
            except (OSError, errors.RPCError, ValueError):
                # If offline, locked or inactive, retry on the next explicit catalogue open.
                self.library.hash = None

    def check(self):
        self.core.check_backend_context(self.library.account, self.backend)
        if self.backend.client is not self.library.client or self.backend._ai_tones is not self.library:
            raise ValueError('The active account changed.')

    async def request(self, request, timeout=30):
        self.check()
        response = await asyncio.wait_for(self.library.client(request), timeout)
        self.check()
        return response

    async def refresh(self):
        lib = self.library
        response = await self.request(functions.aicompose.GetTonesRequest(hash=lib.hash or 0))
        if isinstance(response, types.aicompose.TonesNotModified):
            if lib.hash is None:
                raise ValueError(tr('Reintentar'))
            return
        if not isinstance(response, types.aicompose.Tones):
            raise ValueError(tr('Reintentar'))
        lib.authors_from(response)
        # A saved tone may have been deleted on another device. Don't revive it from a stale preview.
        for key in lib.saved:
            lib.preview.pop(key, None)
        lib.saved = {_key(item): item for item in response.tones}
        lib.hash = response.hash

    def watch_styles(self):
        if not self.library.watching:
            self.library.client.add_event_handler(self.style_changed, events.Raw(types.UpdateDraftMessage))
            self.library.watching = True

    async def style_changed(self, update):
        if (self.backend.client is self.library.client and self.backend._ai_tones is self.library
                and update.top_msg_id is None and update.saved_peer_id is None):
            # Forum and saved-message subdialogs have independent drafts.
            peer = utils.get_peer_id(update.peer)
            self.library.store_style(peer, getattr(update.draft, 'ai_style', None))
            _remember(self.core, self.library, peer)

    async def read_style(self, peer):
        self.watch_styles()
        lib = self.library
        token = lib.reads[peer] = object()
        try:
            entity = await asyncio.wait_for(lib.client.get_input_entity(peer), 10)
            reply = await self.request(functions.messages.GetPeerDialogsRequest([types.InputDialogPeer(entity)]), 12)
            dialog = next((d for d in reply.dialogs if isinstance(d, types.Dialog)
                           and utils.get_peer_id(d.peer) == peer), None)
            if lib.reads.get(peer) is token:
                lib.store_style(peer, getattr(getattr(dialog, 'draft', None), 'ai_style', None))
                _remember(self.core, lib, peer)
            return lib.describe(peer)
        finally:
            if lib.reads.get(peer) is token:
                lib.reads.pop(peer)

    async def preload_style(self, peer):
        try:
            await self.read_style(peer)
        except (OSError, errors.RPCError, ValueError):
            # Opening a chat remains usable offline. The editor retries an explicit read.
            pass
        finally:
            self.library.loading.pop(peer, None)

    async def chat_style(self, action, values):
        peer = values.get('peer')
        if type(peer) is not int or not peer or is_secret_peer(peer) or peer >= 2**63:
            raise ValueError(tr('Always use in this chat'))
        lib = self.library
        if action == 'chat_style':
            return await self.read_style(peer)
        if action == 'applied':
            # Only an accepted result (not a discarded preview) can bypass the next rewrite.
            text = values.get('text')
            if not isinstance(text, str) or not text.strip():
                raise ValueError(tr('Escribe un mensaje'))
            if _location(self.core, lib.account, peer) in _style_cache(self.core):
                lib.applied[peer] = _fingerprint(text)
            return {'ok': True}
        if type(values.get('enabled')) is not bool:
            raise ValueError(tr('Always use in this chat'))
        style = lib.selection(values) if values['enabled'] else None
        self.watch_styles()
        entity = await asyncio.wait_for(lib.client.get_input_entity(peer), 10)
        if await self.request(functions.aicompose.SetChatStyleRequest(entity, style)) is not True:
            raise ValueError(tr('Reintentar'))
        lib.store_style(peer, style)
        _remember(self.core, lib, peer)
        return lib.describe(peer)

    async def manage(self, action, key, values):
        lib, rpc = self.library, functions.aicompose
        if action == 'resolve':
            slug = _slug(key)
            response = await self.request(rpc.GetToneRequest(types.InputAiComposeToneSlug(slug)))
            item = next((t for t in response.tones if getattr(t, 'slug', '').lower() == slug.lower()), None)
            if not item:
                raise ValueError(tr('Enter a tone link'))
            lib.authors_from(response)
            lib.remember(item)
            return {'tone': _tone_json(item, _key(item) in lib.saved, lib.authors)}
        if action != 'create':
            tone = lib.input(key)
            current = lib.saved.get(key) or lib.preview[key]
            if action == 'example':
                number = values.get('num', 0)
                if type(number) is not int or not 0 <= number < _limits(self.backend)['examples']:
                    raise ValueError(tr('Example'))
                example = await self.request(rpc.GetToneExampleRequest(tone, number), 90)
                return {'before': _answer(example.from_), 'after': _answer(example.to)}
            if isinstance(current, types.AiComposeToneDefault):
                raise ValueError(tr('Writing tones'))
            if action in ('update', 'delete') and not current.creator:
                raise ValueError(tr('Writing tones'))
        if action in ('update', 'create'):
            limits = _limits(self.backend)
            title = _field(values.get('title'), limits['title_max'], 'Tone name')
            prompt = _field(values.get('prompt'), limits['prompt_max'], 'Instructions')
            emoji = str(values.get('emoji_id', ''))
            if not re.fullmatch(r'[0-9]{1,19}', emoji) or not 0 < int(emoji) < 2**63:
                raise ValueError(tr('Choose an emoji'))
            fields = dict(title=title, prompt=prompt, emoji_id=int(emoji), display_author=values.get('display_author') is True)
            request = rpc.CreateToneRequest(**fields) if action == 'create' else rpc.UpdateToneRequest(tone, **fields)
        elif action in ('save', 'remove'):
            request = rpc.SaveToneRequest(tone, unsave=action == 'remove')
        elif action == 'delete':
            request = rpc.DeleteToneRequest(tone)
        else:
            raise ValueError(tr('Writing tones'))
        # A lost response may follow a successful change. Never replay a mutation or trust the old hash.
        lib.hash = None
        result = await self.request(request)
        if action in ('create', 'update'):
            if not isinstance(result, types.AiComposeTone):
                raise ValueError(tr('Reintentar'))
            lib.remember(result)
            if action == 'create' or key in lib.saved:
                lib.saved[_key(result)] = result
            return {'tone': _tone_json(result, _key(result) in lib.saved, lib.authors)}
        if result is not True:
            raise ValueError(tr('Reintentar'))
        if action == 'save':
            lib.saved[key] = current
        else:
            lib.saved.pop(key, None)
            if action == 'remove':
                lib.remember(current)
            else:
                lib.preview.pop(key, None)
        return {'ok': True}


def _field(value, maximum, label):
    if not isinstance(value, str) or not value.strip() or len(value.strip()) > maximum:
        raise ValueError(tr(label))
    return value.strip()


def _answer(value, diff=None):
    """Return exact positions for the draft, plus UTF-16 ranges for the existing text renderers."""
    text = value.text
    if not text.strip():
        raise ValueError(tr('Reintentar'))
    spans, emoji = entity_spans(text, value.entities)
    # Reject an unsendable result before offering to overwrite a valid draft.
    formatted_entities(text, spans, emoji)
    offsets = [0]
    for ch in text:
        offsets.append(offsets[-1] + (2 if ord(ch) > 0xffff else 1))
    emoji.sort()
    body = dict(text=text, formats=[[offsets[a], offsets[b], kind, arg] for a, b, kind, arg in spans],
                draft_formats=[list(span) for span in spans], emojis=[[str(doc), alt] for _, _, doc, alt in emoji],
                custom=[[a, b, str(doc), alt] for a, b, doc, alt in emoji])
    if diff is not None:
        kinds = {types.MessageEntityDiffDelete: 'delete', types.MessageEntityDiffInsert: 'insert',
                 types.MessageEntityDiffReplace: 'replace'}
        body['diff'] = {'text': diff.text, 'changes': [
            [item.offset, item.offset + item.length, kinds[type(item)], getattr(item, 'old_text', '')]
            for item in diff.entities if type(item) in kinds]}
    return body


class _QueueWriter:
    """A queued message belongs to its sending account even when a different chat is visible."""

    def __init__(self, outbox, item, backend):
        self.outbox = outbox
        self.item = item
        self.backend = backend
        self.client = backend.client

    def check(self):
        if self.outbox.backend_for(self.item.account) is not self.backend or self.backend.client is not self.client:
            raise ConnectionError('The account reconnected.')
        if isinstance(self.client, TelegramClient) and not self.client.is_connected():
            raise ConnectionError('Offline')

    async def request(self, request, timeout=30):
        self.check()
        response = await asyncio.wait_for(self.client(request), timeout)
        self.check()
        return response

    async def tone(self, key):
        if not key:
            return None
        if key.startswith('default:'):
            return types.InputAiComposeToneDefault(key.removeprefix('default:'))
        if key.startswith('slug:'):
            return types.InputAiComposeToneSlug(_slug(key.removeprefix('slug:')))
        # A durable queue must not contain access hashes. Refresh the id from the original account if needed.
        lib = getattr(self.backend, '_ai_tones', None)
        if (isinstance(lib, _Library) and lib.account == self.item.account
                and lib.client is self.client and key in lib.saved):
            return lib.input(key)
        response = await self.request(functions.aicompose.GetTonesRequest(hash=0))
        for tone in getattr(response, 'tones', ()):
            if isinstance(tone, types.AiComposeTone) and _key(tone) == key:
                return types.InputAiComposeToneID(tone.id, tone.access_hash)
        raise ValueError(tr('Writing tones'))


async def prepare_delivery(outbox, item, backend):
    """Run before the actual Telegram send, outside its random-id and timeout scopes."""
    style = item.ai_style
    if item.paths or is_secret_peer(item.peer) or not isinstance(style, dict):
        raise ValueError(tr('Writing tones'))
    if style.get('applied') is True:
        # A previous checkpoint may have failed with a full disk. Do not send until it is durable.
        if getattr(item, '_rewrite_uncommitted', False):
            outbox.save(require_persistence=True)
            del item._rewrite_uncommitted
        return
    context = _QueueWriter(outbox, item, backend)
    tone = await context.tone(style.get('tone', ''))
    language = style.get('language', '')
    proofread, emojify = style.get('proofread') is True, style.get('emojify') is True
    if not (tone or language or proofread or emojify):
        raise ValueError(tr('Writing tones'))
    text = item.text
    result = await _compose(context, text, item.format_spans, item.custom_spans,
                            dict(tone=tone, translate_to_lang=language or None,
                                 proofread=proofread or None, emojify=emojify or None))
    context.check()
    if item.text != text or item.ai_style != style:
        raise ValueError(tr('Reintentar'))
    custom = [[a, b, int(doc), alt] for a, b, doc, alt in result['custom']]
    # Commit the whole transformation before making a send RPC. A delivery retry uses the same text and ids.
    item.text, item.format_spans, item.custom_spans = result['text'], result['draft_formats'], custom
    item.ai_style = {'applied': True}
    item._rewrite_uncommitted = True
    outbox.save(require_persistence=True)
    del item._rewrite_uncommitted
    outbox.changed(item.account, item.peer)


class AIWriter:
    def _prepare_chat_style(self, peer):
        """Warm the chat preference without blocking the history or requesting any AI generation."""
        if (not self.account or self.locked or is_secret_peer(peer) or getattr(self.backend, 'demo', False)
                or not isinstance(getattr(self.backend, 'client', None), TelegramClient)):
            return
        context = _Session(self, self.account)
        lib = context.library
        if peer not in lib.loading:
            lib.loading[peer] = self.loop.create_task(context.preload_style(peer))

    def _enqueue_text(self, item):
        """Snapshot the send-time preference. No Telegram call, including when offline."""
        lib = getattr(self.backend, '_ai_tones', None)
        if not isinstance(lib, _Library) or lib.account != item.account or self.backend.client is not lib.client:
            lib = None
        if not is_secret_peer(item.peer):
            cache = _style_cache(self)
            preference = cache and cache.get(_location(self, item.account, item.peer))
            if preference:
                if lib and lib.applied.get(item.peer) == _fingerprint(item.text):
                    item.ai_style = {'applied': True}
                else:
                    item.ai_style = dict(preference)
        self.outbox.add(item, require_persistence=True)
        if lib:
            lib.applied.pop(item.peer, None)

    async def api_ai_tones(self, account):
        """Refresh this account's built-in and saved writing tones using the previous Telegram hash."""
        context = _Session(self, account)
        lib = context.library
        async with lib.lock:
            await context.refresh()
            return dict(_limits(context.backend), tones=[_tone_json(t, True, lib.authors) for t in lib.saved.values()])

    async def api_ai_tone(self, account, action, tone='', values=None):
        """Preview, resolve, install or manage one writing tone."""
        context = _Session(self, account)
        async with context.library.lock:
            context.check()
            if action in ('chat_style', 'set_chat_style', 'applied'):
                return await context.chat_style(action, values or {})
            return await context.manage(action, tone, values or {})

    async def api_ai_write(self, account, text, tone='', proofread=False, emojify=False, language='', formats=(), custom=(), prompt=''):
        """Preview a rewrite. Never change the draft or send a message."""
        context = _Session(self, account)
        if not isinstance(text, str) or not text.strip():
            raise ValueError(tr('Escribe un mensaje'))
        if language and not _LANGUAGE.fullmatch(language):
            raise ValueError(tr('Translation'))
        if tone and prompt or not (tone or prompt or language or proofread is True or emojify is True):
            raise ValueError(tr('Writing tones'))
        selected = context.library.input(tone, writing=True) if tone else None
        if prompt:
            selected = types.InputAiComposeToneSingleUse(_field(prompt, _limits(context.backend)['prompt_max'], 'Instructions'))
        flags = dict(tone=selected, proofread=proofread is True or None, emojify=emojify is True or None,
                     translate_to_lang=language or None)
        spans, emoji = self.outgoing_format(text, formats, custom)
        if len(spans) != len(formats):
            raise ValueError(tr('Invalid text formatting.'))
        return await _compose(context, text, spans, emoji, flags)


async def _compose(context, text, spans, emoji, flags):
    if spans:
        boundaries = []
        draft = rich_draft(text, spans, emoji, boundaries=boundaries)
        request = functions.messages.ComposeRichMessageWithAIRequest(text=draft, **flags)
        response = await context.request(request, 90)
        return _answer(read_rich(response.result, boundaries=boundaries))
    draft = types.TextWithEntities(text, formatted_entities(text, (), emoji))
    response = await context.request(functions.messages.ComposeMessageWithAIRequest(text=draft, **flags), 90)
    return _answer(response.result_text, response.diff_text)
