"""4.2 point 10: Telegram's QR code of a person (their contact card) or of your own account (Settings › Account).

The code opens the person in Telegram (t.me/username, or their number or id when they have no username). Your
own code can be dressed as Telegram's: a colour, an emoji repeated over it or one of your collectible gifts; that
choice is kept per account in this device. The finished picture is made by each interface and saved to the
gallery or shared through the same system calls as a downloaded photo. «Add with QR code» reads a code with the
camera and finds the person it belongs to.
"""
import asyncio
import json
import re


TIMEOUT = 30
# Where the look of each account's own QR code is kept, in the app's folder.
STYLES_FILE = 'qr_styles.json'
# Telegram's QR colours: each a gradient from the top colour to the bottom one (the first is its default).
COLORS = (
    ('#3a3a3c', '#1c1c1e'), ('#5a5a5e', '#2c2c2e'), ('#4d5b66', '#262d33'), ('#4c5a8c', '#262d46'),
    ('#8da0b4', '#4f5f70'), ('#9aa5ae', '#5e676e'),
    ('#d86f8f', '#8f3d58'), ('#d65555', '#8f2b2b'), ('#e5534b', '#9c2a24'), ('#de7043', '#97401e'),
    ('#ef7f4c', '#a54b22'), ('#d9894c', '#8f5222'),
    ('#e39a5b', '#9a5a26'), ('#dca048', '#8f6118'), ('#e3b04c', '#9a7218'), ('#d9a02c', '#8a6410'),
    ('#b39b4c', '#6e5d22'), ('#c79a3c', '#7d5d14'),
    ('#8fbf5c', '#4f7a2a'), ('#6fbf6a', '#357a32'), ('#4fb38a', '#22704f'), ('#3fa9a0', '#1d6b64'),
    ('#46a5c9', '#1f6683'), ('#4a8fd9', '#215b99'),
    ('#5b7be3', '#2c45a0'), ('#7b6be3', '#4434a0'), ('#9a62d9', '#5f2f99'), ('#b85cc9', '#78298a'),
    ('#d65ca8', '#93296c'), ('#c9578a', '#88264f'),
)
KINDS = ('color', 'emoji', 'gift')
# A t.me path that is not a person (invite links, sticker sets, folders...).
RESERVED_PATHS = {'joinchat', 'addlist', 'addstickers', 'addemoji', 'share', 'proxy', 'socks', 'login', 'c', 's',
                  'iv', 'setlanguage', 'addtheme', 'boost', 'invoice', 'm', 'contact', 'giftcode', 'nft'}
TME_LINK = re.compile(r'^(?:https?://)?(?:www\.)?(?:t|telegram)\.me/(\+?[A-Za-z0-9_]{1,64})/?(?:\?.*)?$', re.I)
TG_RESOLVE = re.compile(r'^tg://resolve\?(?:[^#]*&)?(domain|phone)=([A-Za-z0-9_+]+)', re.I)
TG_USER = re.compile(r'^tg://user\?id=(\d+)', re.I)
MAX_EMOJI_LENGTH = 16
# Emoji or gifts repeated over the background of one code.
MAX_PATTERN = 6


def qr_code_matrix(link):
    """The code as rows of dark (True) and light modules, without a quiet zone, readable with a logo in the middle."""
    import qrcode
    from qrcode.constants import ERROR_CORRECT_Q
    code = qrcode.QRCode(border=0, error_correction=ERROR_CORRECT_Q)
    code.add_data(link)
    code.make(fit=True)
    return [[bool(cell) for cell in row] for row in code.get_matrix()]


def qr_target(text):
    """What a scanned code points at, to look the person up: '@name', '+phone', a user id, or None."""
    text = (text or '').strip()
    if match := TME_LINK.match(text):
        value = match.group(1)
        if value.startswith('+'):
            return value if value[1:].isdigit() else None
        return None if value.lower() in RESERVED_PATHS else '@' + value
    if match := TG_RESOLVE.match(text):
        kind, value = match.group(1).lower(), match.group(2)
        if kind == 'phone':
            digits = value.lstrip('+')
            return '+' + digits if digits.isdigit() else None
        return '@' + value
    if match := TG_USER.match(text):
        return int(match.group(1))
    return None


def clean_emoji(item):
    """One emoji of the pattern: its text and, for a custom one, its document id."""
    if not isinstance(item, dict):
        raise ValueError('Unknown QR emoji.')
    emoji = str(item.get('emoji') or '')
    document = str(item.get('emoji_id') or '')
    if not emoji or len(emoji) > MAX_EMOJI_LENGTH or (document and not document.isdigit()):
        raise ValueError('Unknown QR emoji.')
    return {'emoji': emoji, 'emoji_id': document or None}


def clean_gift(gift):
    """One collectible gift of the pattern, with only what drawing it needs."""
    if not isinstance(gift, dict) or not str(gift.get('id') or '').isdigit():
        raise ValueError('Unknown QR gift.')
    colors = [value for value in gift.get('colors') or [] if isinstance(value, str) and re.fullmatch(r'#[0-9a-fA-F]{6}', value)]
    keep = {'id': str(gift['id']), 'title': str(gift.get('title') or '')[:64], 'colors': colors[:4]}
    for key in ('emoji', 'background_emoji_id'):
        value = str(gift.get(key) or '')
        keep[key] = value if value.isdigit() else None
    return keep


def unique(items, key):
    """The first MAX_PATTERN items, each once."""
    seen, kept = set(), []
    for item in items:
        if key(item) not in seen:
            seen.add(key(item))
            kept.append(item)
    return kept[:MAX_PATTERN]


def clean_style(style):
    """The look sent by an interface, kept only with known values; None for Telegram's default.

    An emoji look holds several emoji (``emojis``) over a colour; a gift look several gifts (``gifts``), the first
    one giving the colours. The single ``emoji`` / ``gift`` of the first 4.2 builds is still read."""
    if not isinstance(style, dict) or style.get('kind') not in KINDS:
        return None
    kind = style['kind']
    if kind in ('color', 'emoji'):
        # An emoji is drawn over a colour, as in Telegram (the first colour when none was chosen).
        color = style.get('color', 0 if kind == 'emoji' else None)
        if not isinstance(color, int) or isinstance(color, bool) or not 0 <= color < len(COLORS):
            raise ValueError('Unknown QR colour.')
        if kind == 'color':
            return {'kind': kind, 'color': color}
        items = style.get('emojis') if 'emojis' in style else [style]
        if not isinstance(items, list) or not items:
            raise ValueError('Unknown QR emoji.')
        emojis = unique([clean_emoji(item) for item in items], lambda item: item['emoji_id'] or item['emoji'])
        return {'kind': kind, 'emojis': emojis, 'color': color}
    items = style.get('gifts') if 'gifts' in style else [style.get('gift')]
    if not isinstance(items, list) or not items:
        raise ValueError('Unknown QR gift.')
    return {'kind': kind, 'gifts': unique([clean_gift(gift) for gift in items], lambda gift: gift['id'])}


class QrCards:
    def qr_styles_path(self):
        return self.root / STYLES_FILE

    def read_qr_styles(self):
        """Every account's QR look; an unreadable file counts as none chosen."""
        try:
            value = json.loads(self.qr_styles_path().read_text(encoding='utf-8'))
        except FileNotFoundError:
            return {}
        except (OSError, ValueError) as exc:
            print('qr styles:', type(exc).__name__)
            return {}
        return value if isinstance(value, dict) else {}

    def write_qr_styles(self, styles):
        path = self.qr_styles_path()
        partial = path.with_suffix('.tmp')
        try:
            partial.write_text(json.dumps(styles, ensure_ascii=False), encoding='utf-8')
            partial.replace(path)
        except OSError:
            partial.unlink(missing_ok=True)
            raise

    async def api_qr_code(self, peer=None, account=None):
        """The code of a person (peer) or of this account (no peer): its link, the label under it, its modules and,
        for your own, the look you chose and the colours to choose from."""
        from .core import share_link
        self.check_active_account(account)
        owner, backend = self.account, self.backend
        data = await asyncio.wait_for(backend.profile('me' if peer is None else int(peer)), TIMEOUT)
        self.check_backend_context(owner, backend)
        usernames = [name for name in data.get('usernames') or [] if name]
        link = share_link(data, usernames)
        if not link:
            raise ValueError('There is no link to this chat.')
        mine = peer is None or bool(data.get('is_self'))
        result = {'link': link, 'label': '@' + usernames[0].upper() if usernames else self.text(data.get('name', '')),
                  'name': self.text(data.get('name', '')), 'matrix': qr_code_matrix(link), 'mine': mine}
        if mine:
            result['style'] = (await asyncio.to_thread(self.read_qr_styles)).get(owner)
            result['colors'] = [list(pair) for pair in COLORS]
        return result

    async def api_set_qr_style(self, style=None, account=None):
        """Keep the look of this account's own code (None: Telegram's default)."""
        self.check_active_account(account)
        owner = self.account
        value = clean_style(style)
        styles = await asyncio.to_thread(self.read_qr_styles)
        if value is None:
            styles.pop(owner, None)
        else:
            styles[owner] = value
        await asyncio.to_thread(self.write_qr_styles, styles)
        return value

    async def api_qr_gifts(self, account=None):
        """Your collectible gifts that can dress the code (Telegram's «Gifts» tab)."""
        return await self.api_style_gifts(account)

    async def api_qr_export(self, key, action, account=None):
        """The finished picture of a code (staged by the interface), saved to the gallery or shared."""
        if action not in ('save_gallery', 'share'):
            raise ValueError('Unknown QR action.')
        self.check_active_account(account)
        path = self.staged(key)
        keep = False

        def release():
            path.unlink(missing_ok=True)
        try:
            result = await self.open_file_with_system(path, action, release=release if self.system == 'iOS' else None)
            # iOS lets go of the file when its share sheet ends; Android's chooser reads it later.
            keep = result['opened'] and (self.system == 'iOS' or action == 'share')
            return result
        finally:
            if not keep:
                release()

    async def api_qr_person(self, text, account=None):
        """A scanned code: the person it opens ({'chat'}), or {'link'} when it is another link."""
        self.check_active_account(account)
        target = qr_target(text)
        if target is None:
            return {'link': str(text or '').strip()}
        owner, backend = self.account, self.backend
        chat = await asyncio.wait_for(backend.resolve_chat(target), TIMEOUT)
        self.check_backend_context(owner, backend)
        return {'chat': self.chat_json(chat)}
